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
from dataclasses import dataclass, field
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


def decode_bdb_text(value: str) -> str:
    text = html.unescape(value).translate(str.maketrans({
        "\u008a": "Š", "\u008e": "Ž", "\u009a": "š", "\u009e": "ž",
    }))
    for escaped, decoded in ((r"\u008a", "Š"), (r"\u008e", "Ž"),
                             (r"\u009a", "š"), (r"\u009e", "ž")):
        text = text.replace(escaped, decoded)
    return text.replace("_", " ").strip()


@dataclass
class KlfData:
    regions: dict[int, dict[str, str]] = field(default_factory=dict)
    sectors: dict[int, dict[str, str]] = field(default_factory=dict)
    summits: dict[int, dict[str, str]] = field(default_factory=dict)
    routes: dict[int, list[dict[str, str]]] = field(default_factory=dict)
    warnings: list[dict[str, Any]] = field(default_factory=list)
    filtered_non_climbing: int = 0


def parse_klf(path: Path | str) -> KlfData:
    """Single pass over the public sections; never deserialize comments/users."""
    source = Path(path)
    if not source.is_file():
        raise BdbError(f"Local KLF not found: {source}. Run `tblight bdb fetch` or pass --klf <path>.")
    result = KlfData()
    section = None
    columns: list[str] | None = None
    seen: set[str] = set()
    keys = {"GEBIET": "GEBIETID", "TEILGEBIET": "SEKTORID", "GIPFEL": "GIPFELID", "WEGE": "WEGID"}
    required = {
        "GEBIET": {"GEBIETID", "GEBIET", "LAND"},
        "TEILGEBIET": {"GEBIETID", "SEKTORID", "SEKTORNAME_D", "SEKTORNAME_CZ"},
        "GIPFEL": {"SEKTORID", "GIPFELID", "GIPFELNAME_D", "GIPFELNAME_CZ", "TYP", "STATUS"},
        "WEGE": {"GIPFELID", "WEGID", "WEGNAME_D", "WEGNAME_CZ"},
    }
    with source.open(encoding="cp1252", errors="replace") as stream:
        for lineno, line in enumerate(stream, 1):
            text = line.rstrip("\r\n")
            if not text:
                continue
            if text.startswith("$"):
                name = text[1:].rstrip(":")
                if name.casefold() in {"kommentare", "benutzer"}:
                    break
                section = name if name in SECTIONS else None
                columns = None
                continue
            if section is None:
                continue
            values = text.split("\t")
            if columns is None:
                columns = values
                if len(set(columns)) != len(columns) or not required[section] <= set(columns):
                    raise BdbError(f"Invalid {section} header at line {lineno}.")
                seen.add(section)
                continue
            warning = {"section": section, "line": lineno}
            if len(values) != len(columns):
                result.warnings.append({**warning, "reason": "column_count"})
                continue
            row = {key: decode_bdb_text(value) for key, value in zip(columns, values)}
            try:
                identifier = int(row[keys[section]])
                if identifier <= 0:
                    raise ValueError
                parent_key = {"TEILGEBIET": "GEBIETID", "GIPFEL": "SEKTORID", "WEGE": "GIPFELID"}.get(section)
                if parent_key and int(row[parent_key]) <= 0:
                    raise ValueError
            except ValueError:
                result.warnings.append({**warning, "reason": "invalid_id"})
                continue
            if section == "GIPFEL":
                if row["STATUS"] not in {"", "Z", "T", "X", "E"}:
                    result.warnings.append({**warning, "reason": "invalid_status"})
                    continue
                if row["TYP"] not in CLIMBING_TYPES:
                    result.filtered_non_climbing += 1
                    continue
            name_keys = {"GEBIET": ("GEBIET",), "TEILGEBIET": ("SEKTORNAME_D", "SEKTORNAME_CZ"),
                         "GIPFEL": ("GIPFELNAME_D", "GIPFELNAME_CZ"), "WEGE": ("WEGNAME_D", "WEGNAME_CZ")}[section]
            if not any(row[key] for key in name_keys):
                result.warnings.append({**warning, "reason": "missing_name"})
                continue
            if section == "WEGE":
                result.routes.setdefault(int(row["GIPFELID"]), []).append(row)
            else:
                table = {"GEBIET": result.regions, "TEILGEBIET": result.sectors, "GIPFEL": result.summits}[section]
                if identifier in table:
                    result.warnings.append({**warning, "reason": "duplicate_id"})
                    continue
                table[identifier] = row
    if seen != set(SECTIONS) or not result.regions:
        raise BdbError("Structurally invalid Format 2 dump; expected all four public sections and named regions.")
    # Ignore descendants of filtered or malformed objects, including their route prose.
    result.sectors = {k: v for k, v in result.sectors.items() if int(v["GEBIETID"]) in result.regions}
    result.summits = {k: v for k, v in result.summits.items() if int(v["SEKTORID"]) in result.sectors}
    result.routes = {k: v for k, v in result.routes.items() if k in result.summits}
    return result
