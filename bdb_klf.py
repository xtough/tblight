"""Offline Brutscher DB Format 2 connector; no backend or migration dependencies."""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import shutil
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import catalog_pkg
from tblight import is_packaged, os_user_data_dir

ROOT = Path(__file__).resolve().parent
KLF_URL = "http://db-sandsteinklettern.gipfelbuch.de/daten/klefue.klf"
USER_AGENT = "tourenbuch-light (+https://github.com/xtough/tblight)"
SOURCE = "Brutscher DB (klefue.klf)"
ATTRIBUTION = "Data & summit geolocations: sandsteinklettern.de (Jörg Brutscher)"
SECTIONS = ("GEBIET", "TEILGEBIET", "GIPFEL", "WEGE")
CLIMBING_TYPES = {
    "G": "Gipfel", "M": "Massiv", "B": "Block", "S": "Steinbruch",
    "A": "alpiner Gipfel", "H": "Höhle", "N": "nicht anerkannter Gipfel",
}


class BdbError(ValueError):
    """Invalid source, missing scope, or unsafe cache replacement."""


def cache_path(cache_dir: Path | str | None = None, klf: Path | str | None = None) -> Path:
    if klf is not None:
        return Path(klf)
    directory = cache_dir or os.getenv("TB_BDB_CACHE_DIR")
    if directory is None:
        directory = (os_user_data_dir() if is_packaged() else ROOT) / "bdb_cache"
    return Path(directory) / "klefue.klf"


def inspect_dump(path: Path) -> dict[str, int]:
    """Count public TSV rows without reading the comments or user sections."""
    counts = dict.fromkeys(SECTIONS, 0)
    seen: set[str] = set()
    section = None
    header = False
    with path.open(encoding="cp1252", errors="replace") as stream:
        for line in stream:
            text = line.rstrip("\r\n")
            if not text:
                continue
            if text.startswith("$"):
                name = text[1:].rstrip(":")
                if name.casefold() in {"kommentare", "benutzer"}:
                    break
                section = name if name in SECTIONS else None
                header = True
                continue
            if section is not None:
                if header:
                    expected = {"GEBIET": "GEBIETID", "TEILGEBIET": "GEBIETID",
                                "GIPFEL": "SEKTORID", "WEGE": "GIPFELID"}[section]
                    if text.split("\t")[0] != expected:
                        raise BdbError(f"Invalid {section} header in {path}.")
                    seen.add(section)
                    header = False
                else:
                    counts[section] += 1
    if seen != set(SECTIONS) or counts["GEBIET"] == 0:
        raise BdbError(f"Structurally invalid Format 2 dump: {path}; expected all four public sections.")
    return counts


def _atomic_json(path: Path, data: dict[str, Any]) -> None:
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        Path(name).replace(path)
    finally:
        Path(name).unlink(missing_ok=True)


def fetch_klf(
    cache_dir: Path | str | None = None, *, klf: Path | str | None = None,
    allow_partial: bool = False, timeout: float = 60.0,
) -> dict[str, Any]:
    """One conditional GET, streamed to a validated temporary file before promotion."""
    target = cache_path(cache_dir, klf)
    target.parent.mkdir(parents=True, exist_ok=True)
    sidecar = Path(f"{target}.meta.json")
    metadata: dict[str, Any] = {}
    if sidecar.is_file() and target.is_file():
        try:
            metadata = json.loads(sidecar.read_text(encoding="utf-8"))
            if not isinstance(metadata, dict):
                metadata = {}
        except (ValueError, OSError):
            pass
    headers = {"User-Agent": USER_AGENT}
    for key, header in (("etag", "If-None-Match"), ("last_modified", "If-Modified-Since")):
        if metadata.get(key):
            headers[header] = metadata[key]
    old_counts = inspect_dump(target) if target.is_file() else None
    request = urllib.request.Request(KLF_URL, headers=headers)
    try:
        response = urllib.request.urlopen(request, timeout=timeout)
    except urllib.error.HTTPError as exc:
        if exc.code == 304 and old_counts:
            return {"path": str(target), "unchanged": True, "counts": old_counts}
        raise BdbError(f"HTTP {exc.code} fetching {KLF_URL}; existing cache preserved.") from exc
    except OSError as exc:
        raise BdbError(f"Cannot fetch {KLF_URL}: {exc}; use the existing cache offline.") from exc
    fd, name = tempfile.mkstemp(dir=target.parent, prefix=".klefue.", suffix=".tmp")
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as output, response:
            if response.status == 304 and old_counts:
                return {"path": str(target), "unchanged": True, "counts": old_counts}
            if response.status != 200:
                raise BdbError(f"Unexpected HTTP {response.status}; cache preserved.")
            shutil.copyfileobj(response, output, length=1024 * 1024)
        counts = inspect_dump(temporary)
        if old_counts and old_counts["GEBIET"] > 1 and counts["GEBIET"] <= 1 and not allow_partial:
            raise BdbError("Partial single-region dump refused; multi-region cache preserved. Use --allow-partial to replace it explicitly.")
        metadata = {
            "etag": response.headers.get("ETag"),
            "last_modified": response.headers.get("Last-Modified"),
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "size_bytes": temporary.stat().st_size, "region_count": counts["GEBIET"],
        }
        temporary.replace(target)
        _atomic_json(sidecar, metadata)
        return {"path": str(target), "unchanged": False, "counts": counts}
    finally:
        temporary.unlink(missing_ok=True)
