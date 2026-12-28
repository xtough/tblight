"""
Tourenbuch light — Versioned JSON Catalog Package Format, Export & Additive Merge Engine.

Provides a PK-independent, human-readable hierarchical JSON package format
(.tblight.json and .tblight.zip with manifest.json + SHA-256 checksums),
strict allowlist validation, sanitized CLI export (public/share profiles),
and a transactional additive import/merge engine (add-only, fill-missing,
update-metadata) with automatic rolling .previous pre-import snapshots.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sqlite3
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Optional

from backup_db import (
    APP_IDENTIFIER,
    MAX_MANIFEST_BYTES,
    STREAM_CHUNK_SIZE,
    _is_safe_zip_member,
    _open_readonly,
    _replace_with_retry,
    _utc_now_iso,
    atomic_sqlite_snapshot,
    default_db_path,
    inspect_schema_integrity,
    max_backup_bytes,
    previous_backup_path,
)

CATALOG_FORMAT_VERSION = 1
CATALOG_MANIFEST_NAME = "manifest.json"
CATALOG_PAYLOAD_NAME = "catalog.tblight.json"
VALID_PROFILES = ("public", "share")
VALID_IMPORT_MODES = ("add-only", "fill-missing", "update-metadata")

# Explicit per-entity allowlists (fail-closed validation)
_TOP_LEVEL_KEYS = frozenset(
    {
        "format_version",
        "app",
        "profile",
        "created_at",
        "source",
        "attribution",
        "scope",
        "countries",
    }
)
_SCOPE_KEYS = frozenset({"regions", "areas", "summits", "counts"})
_SCOPE_COUNT_KEYS = frozenset(
    {"countries", "regions", "areas", "summit_groups", "summits", "routes", "msl"}
)
_MANIFEST_KEYS = frozenset(
    {
        "format_version",
        "app",
        "profile",
        "created_at",
        "source",
        "attribution",
        "scope",
        "payload_file",
        "sha256",
        "size_bytes",
        "payload_files",
    }
)

_COUNTRY_KEYS = frozenset({"nkz", "name", "regions"})

_REGION_PUBLIC_KEYS = frozenset({"name", "name2", "areas"})
_REGION_SHARE_ONLY_KEYS = frozenset({"notes"})

_AREA_PUBLIC_KEYS = frozenset(
    {"name", "name2", "scale", "rock_type", "quality", "summit_groups", "summits"}
)
_AREA_SHARE_ONLY_KEYS = frozenset({"notes"})

_GROUP_PUBLIC_KEYS = frozenset({"name", "quality", "child_friendly"})
_GROUP_SHARE_ONLY_KEYS = frozenset({"notes"})

_SUMMIT_PUBLIC_KEYS = frozenset(
    {
        "name",
        "name2",
        "group",
        "type",
        "status",
        "quality",
        "child_friendly",
        "height",
        "closure_from",
        "closure_to",
        "gps_lat",
        "gps_lon",
        "routes",
    }
)
_SUMMIT_SHARE_ONLY_KEYS = frozenset({"notes"})

_ROUTE_PUBLIC_KEYS = frozenset(
    {
        "name",
        "name2",
        "number",
        "type",
        "status",
        "grade",
        "grade_ou",
        "grade_rp",
        "grade_jump",
        "grade_original",
        "grade_text",
        "quality",
        "protection",
        "aspect",
        "variant_of",
        "key_bdb",
        "key_tt",
        "first_ascent_year",
        "attributes",
        "msl",
    }
)
_ROUTE_SHARE_ONLY_KEYS = frozenset(
    {"first_ascent_text", "description", "crux", "tip", "notes"}
)

_ATTRIBUTE_KEYS = frozenset(
    {
        "requirements",
        "character",
        "suitability",
        "info",
        "exposure",
        "inclination",
        "protection_types",
    }
)

_MSL_PUBLIC_KEYS = frozenset(
    {
        "pitches",
        "length_m",
        "approach_time",
        "climbing_time",
        "descent_time",
        "rating",
        "grade_uiaa",
        "grade_uiaa_obligatory",
        "aid_grade",
    }
)
_MSL_SHARE_ONLY_KEYS = frozenset(
    {"protection_notes", "descent_notes", "approach_notes", "start_notes"}
)


class CatalogValidationError(ValueError):
    """Raised when a catalog package fails schema, allowlist, checksum, or archive validation."""


class CatalogSizeError(CatalogValidationError):
    """Raised when a catalog upload or extracted payload exceeds configured size limits."""


class CatalogSchemaError(RuntimeError):
    """Raised when the target SQLite database is missing or lacks required PK/FK constraints."""


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _check_allowed_keys(
    obj: Any,
    allowed: frozenset[str],
    path: str,
    *,
    share_only: frozenset[str] = frozenset(),
    profile: str = "public",
) -> None:
    if not isinstance(obj, dict):
        raise CatalogValidationError(f"{path}: expected a JSON object.")
    effective_allowed = allowed | share_only if profile == "share" else allowed
    extra = sorted(set(obj.keys()) - effective_allowed)
    if extra:
        if profile == "public":
            disallowed_share = [k for k in extra if k in share_only]
            if disallowed_share:
                raise CatalogValidationError(
                    f"{path}: field(s) {disallowed_share} are not allowed in 'public' profile packages."
                )
        raise CatalogValidationError(
            f"{path}: unexpected or disallowed field(s): {extra}."
        )


def _require_non_empty_str(obj: dict[str, Any], key: str, path: str) -> str:
    value = obj.get(key)
    if not isinstance(value, str) or not value.strip():
        raise CatalogValidationError(f"{path}.{key}: must be a non-empty string.")
    return value


def _check_optional_str(obj: dict[str, Any], key: str, path: str) -> None:
    if key in obj and obj[key] is not None and not isinstance(obj[key], str):
        raise CatalogValidationError(f"{path}.{key}: must be a string or null.")


def _check_optional_int(obj: dict[str, Any], key: str, path: str) -> None:
    if key in obj and obj[key] is not None and not _is_int(obj[key]):
        raise CatalogValidationError(f"{path}.{key}: must be an integer or null.")


def _check_coordinate(
    obj: dict[str, Any], key: str, path: str, *, min_val: float, max_val: float
) -> None:
    if key not in obj or obj[key] is None:
        return
    value = obj[key]
    if not _is_number(value) or not math.isfinite(float(value)):
        raise CatalogValidationError(f"{path}.{key}: must be a finite number or null.")
    num = float(value)
    if num < min_val or num > max_val:
        raise CatalogValidationError(
            f"{path}.{key}: value {num} is out of valid range [{min_val}, {max_val}]."
        )


def _validate_msl(msl: Any, path: str, profile: str) -> None:
    if msl is None:
        return
    _check_allowed_keys(
        msl,
        _MSL_PUBLIC_KEYS,
        path,
        share_only=_MSL_SHARE_ONLY_KEYS,
        profile=profile,
    )
    for int_key in (
        "pitches",
        "length_m",
        "grade_uiaa",
        "grade_uiaa_obligatory",
        "aid_grade",
    ):
        _check_optional_int(msl, int_key, path)
    if msl.get("aid_grade") is not None and msl["aid_grade"] < 0:
        raise CatalogValidationError(f"{path}.aid_grade: must be >= 0.")
    for str_key in (
        "approach_time",
        "climbing_time",
        "descent_time",
        "rating",
        "protection_notes",
        "descent_notes",
        "approach_notes",
        "start_notes",
    ):
        _check_optional_str(msl, str_key, path)


def _validate_attributes(attrs: Any, path: str) -> None:
    if attrs is None:
        return
    _check_allowed_keys(attrs, _ATTRIBUTE_KEYS, path)
    for key, values in attrs.items():
        if values is None:
            continue
        if not isinstance(values, list):
            raise CatalogValidationError(f"{path}.{key}: must be a list of strings.")
        for idx, item in enumerate(values):
            if not isinstance(item, str) or not item.strip():
                raise CatalogValidationError(
                    f"{path}.{key}[{idx}]: must be a non-empty string."
                )


def _validate_route(route: Any, path: str, profile: str) -> None:
    _check_allowed_keys(
        route,
        _ROUTE_PUBLIC_KEYS,
        path,
        share_only=_ROUTE_SHARE_ONLY_KEYS,
        profile=profile,
    )
    _require_non_empty_str(route, "name", path)
    for str_key in (
        "name2",
        "type",
        "status",
        "grade_original",
        "grade_text",
        "aspect",
        "variant_of",
        "first_ascent_text",
        "description",
        "crux",
        "tip",
        "notes",
    ):
        _check_optional_str(route, str_key, path)
    for int_key in (
        "number",
        "grade",
        "grade_ou",
        "grade_rp",
        "grade_jump",
        "quality",
        "protection",
        "key_bdb",
        "key_tt",
        "first_ascent_year",
    ):
        _check_optional_int(route, int_key, path)
    if "attributes" in route:
        _validate_attributes(route["attributes"], f"{path}.attributes")
    if "msl" in route:
        _validate_msl(route["msl"], f"{path}.msl", profile)


def _validate_summit(summit: Any, path: str, profile: str) -> int:
    _check_allowed_keys(
        summit,
        _SUMMIT_PUBLIC_KEYS,
        path,
        share_only=_SUMMIT_SHARE_ONLY_KEYS,
        profile=profile,
    )
    _require_non_empty_str(summit, "name", path)
    for str_key in ("name2", "group", "type", "status", "notes"):
        _check_optional_str(summit, str_key, path)
    for int_key in (
        "quality",
        "child_friendly",
        "height",
        "closure_from",
        "closure_to",
    ):
        _check_optional_int(summit, int_key, path)
    _check_coordinate(summit, "gps_lat", path, min_val=-90.0, max_val=90.0)
    _check_coordinate(summit, "gps_lon", path, min_val=-180.0, max_val=180.0)
    routes = summit.get("routes", [])
    if not isinstance(routes, list):
        raise CatalogValidationError(f"{path}.routes: must be a list.")
    for idx, route in enumerate(routes):
        _validate_route(route, f"{path}.routes[{idx}]", profile)
    return len(routes)


def _validate_group(group: Any, path: str, profile: str) -> None:
    _check_allowed_keys(
        group,
        _GROUP_PUBLIC_KEYS,
        path,
        share_only=_GROUP_SHARE_ONLY_KEYS,
        profile=profile,
    )
    _require_non_empty_str(group, "name", path)
    _check_optional_int(group, "quality", path)
    _check_optional_int(group, "child_friendly", path)
    _check_optional_str(group, "notes", path)


def _validate_area(area: Any, path: str, profile: str) -> dict[str, int]:
    _check_allowed_keys(
        area,
        _AREA_PUBLIC_KEYS,
        path,
        share_only=_AREA_SHARE_ONLY_KEYS,
        profile=profile,
    )
    _require_non_empty_str(area, "name", path)
    for str_key in ("name2", "scale", "rock_type", "notes"):
        _check_optional_str(area, str_key, path)
    _check_optional_int(area, "quality", path)

    groups = area.get("summit_groups", [])
    if not isinstance(groups, list):
        raise CatalogValidationError(f"{path}.summit_groups: must be a list.")
    for idx, group in enumerate(groups):
        _validate_group(group, f"{path}.summit_groups[{idx}]", profile)

    summits = area.get("summits", [])
    if not isinstance(summits, list):
        raise CatalogValidationError(f"{path}.summits: must be a list.")
    route_count = 0
    msl_count = 0
    for idx, summit in enumerate(summits):
        route_count += _validate_summit(summit, f"{path}.summits[{idx}]", profile)
        for route in summit.get("routes", []):
            if route.get("msl") is not None:
                msl_count += 1
    return {
        "summit_groups": len(groups),
        "summits": len(summits),
        "routes": route_count,
        "msl": msl_count,
    }


def _validate_region(region: Any, path: str, profile: str) -> dict[str, int]:
    _check_allowed_keys(
        region,
        _REGION_PUBLIC_KEYS,
        path,
        share_only=_REGION_SHARE_ONLY_KEYS,
        profile=profile,
    )
    _require_non_empty_str(region, "name", path)
    _check_optional_str(region, "name2", path)
    _check_optional_str(region, "notes", path)

    areas = region.get("areas", [])
    if not isinstance(areas, list):
        raise CatalogValidationError(f"{path}.areas: must be a list.")
    totals = {
        "areas": len(areas),
        "summit_groups": 0,
        "summits": 0,
        "routes": 0,
        "msl": 0,
    }
    for idx, area in enumerate(areas):
        sub = _validate_area(area, f"{path}.areas[{idx}]", profile)
        for key in ("summit_groups", "summits", "routes", "msl"):
            totals[key] += sub[key]
    return totals


def _validate_scope(scope: Any) -> None:
    if scope is None:
        return
    _check_allowed_keys(scope, _SCOPE_KEYS, "scope")
    for list_key in ("regions", "areas", "summits"):
        if list_key in scope and scope[list_key] is not None:
            if not isinstance(scope[list_key], list) or not all(
                isinstance(x, str) for x in scope[list_key]
            ):
                raise CatalogValidationError(
                    f"scope.{list_key}: must be a list of strings."
                )
    if "counts" in scope and scope["counts"] is not None:
        _check_allowed_keys(scope["counts"], _SCOPE_COUNT_KEYS, "scope.counts")
        for key in scope["counts"]:
            _check_optional_int(scope["counts"], key, "scope.counts")


def validate_package_data(
    data: Any, *, expected_profile: Optional[str] = None
) -> dict[str, Any]:
    """Validate an in-memory v1 catalog package dict and return computed metadata/counts."""
    if not isinstance(data, dict):
        raise CatalogValidationError("Catalog package root must be a JSON object.")
    _check_allowed_keys(data, _TOP_LEVEL_KEYS, "$")

    version = data.get("format_version")
    if not _is_int(version) or version != CATALOG_FORMAT_VERSION:
        raise CatalogValidationError(
            f"Unsupported catalog format_version: {version!r} (expected {CATALOG_FORMAT_VERSION})."
        )

    app_id = data.get("app")
    if app_id is not None and app_id != APP_IDENTIFIER:
        raise CatalogValidationError(
            f"Unsupported package app identifier: {app_id!r} (expected {APP_IDENTIFIER!r})."
        )

    profile = data.get("profile", "public")
    if profile not in VALID_PROFILES:
        raise CatalogValidationError(
            f"Unsupported catalog profile: {profile!r} (expected one of {VALID_PROFILES})."
        )
    if expected_profile is not None:
        if expected_profile not in VALID_PROFILES:
            raise CatalogValidationError(
                f"Invalid expected_profile: {expected_profile!r}."
            )
        effective_profile = expected_profile
    else:
        effective_profile = profile

    for str_key in ("created_at", "source", "attribution"):
        _check_optional_str(data, str_key, "$")
    if "scope" in data:
        _validate_scope(data["scope"])

    countries = data.get("countries")
    if not isinstance(countries, list):
        raise CatalogValidationError("$.countries: must be a list.")

    counts = {
        "countries": len(countries),
        "regions": 0,
        "areas": 0,
        "summit_groups": 0,
        "summits": 0,
        "routes": 0,
        "msl": 0,
    }
    for c_idx, country in enumerate(countries):
        c_path = f"$.countries[{c_idx}]"
        _check_allowed_keys(country, _COUNTRY_KEYS, c_path)
        _require_non_empty_str(country, "nkz", c_path)
        _require_non_empty_str(country, "name", c_path)
        regions = country.get("regions", [])
        if not isinstance(regions, list):
            raise CatalogValidationError(f"{c_path}.regions: must be a list.")
        counts["regions"] += len(regions)
        for r_idx, region in enumerate(regions):
            sub = _validate_region(
                region, f"{c_path}.regions[{r_idx}]", effective_profile
            )
            for key in ("areas", "summit_groups", "summits", "routes", "msl"):
                counts[key] += sub[key]

    return {
        "format_version": version,
        "app": app_id or APP_IDENTIFIER,
        "profile": profile,
        "created_at": data.get("created_at"),
        "source": data.get("source"),
        "attribution": data.get("attribution"),
        "counts": counts,
    }


def _read_bounded_stream(stream: Any, max_bytes: int, label: str) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = stream.read(STREAM_CHUNK_SIZE)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise CatalogSizeError(
                f"{label} exceeds maximum allowed size of {max_bytes} bytes."
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _decode_json_bytes(raw: bytes, label: str) -> Any:
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CatalogValidationError(f"Invalid UTF-8 JSON in {label}: {exc}") from exc


def _merge_payload_countries(payloads: list[dict[str, Any]]) -> dict[str, Any]:
    """Combine one or more validated payload documents from a multi-file ZIP archive."""
    if len(payloads) == 1:
        return payloads[0]
    base = dict(payloads[0])
    combined_countries: list[dict[str, Any]] = []
    for doc in payloads:
        combined_countries.extend(doc.get("countries", []))
    base["countries"] = combined_countries
    return base


def load_package(
    input_path: Path | str,
    *,
    max_bytes: Optional[int] = None,
    expected_profile: Optional[str] = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Load and strictly validate a .tblight.json or .tblight.zip catalog package.

    Returns (package_data, metadata) where metadata includes format, counts, and header fields.
    """
    src = Path(input_path)
    if not src.is_file():
        raise FileNotFoundError(f"Catalog package file not found: {src}")

    limit = max_bytes if max_bytes is not None else max_backup_bytes()
    file_size = src.stat().st_size
    if file_size == 0:
        raise CatalogValidationError("Catalog package file is empty.")
    if file_size > limit:
        raise CatalogSizeError(
            f"Catalog package exceeds maximum allowed size of {limit} bytes."
        )

    with src.open("rb") as fh:
        magic = fh.read(4)

    if magic.startswith(b"PK\x03\x04") or zipfile.is_zipfile(src):
        data, manifest = _load_zip_package(src, limit)
        meta = validate_package_data(data, expected_profile=expected_profile)
        if manifest.get("profile") is not None and manifest["profile"] != meta["profile"]:
            raise CatalogValidationError(
                f"manifest.json profile {manifest['profile']!r} does not match payload profile {meta['profile']!r}."
            )
        meta["input_format"] = "zip"
        return data, meta

    raw = src.read_bytes()
    data = _decode_json_bytes(raw, src.name)
    meta = validate_package_data(data, expected_profile=expected_profile)
    meta["input_format"] = "json"
    return data, meta


def _load_zip_package(src: Path, max_bytes: int) -> tuple[dict[str, Any], dict[str, Any]]:
    try:
        with zipfile.ZipFile(src, "r") as zf:
            file_infos: list[zipfile.ZipInfo] = []
            for info in zf.infolist():
                if not _is_safe_zip_member(info.filename):
                    raise CatalogValidationError(
                        f"Unsafe path in ZIP archive: {info.filename!r}"
                    )
                if not info.is_dir():
                    file_infos.append(info)

            by_name = {info.filename: info for info in file_infos}
            manifest_info = by_name.get(CATALOG_MANIFEST_NAME)
            if manifest_info is None:
                raise CatalogValidationError(
                    f"Catalog ZIP archive is missing required {CATALOG_MANIFEST_NAME}."
                )

            with zf.open(manifest_info, "r") as m_stream:
                raw_manifest = _read_bounded_stream(
                    m_stream, min(MAX_MANIFEST_BYTES, max_bytes), CATALOG_MANIFEST_NAME
                )
            manifest = _decode_json_bytes(raw_manifest, CATALOG_MANIFEST_NAME)
            _check_allowed_keys(manifest, _MANIFEST_KEYS, CATALOG_MANIFEST_NAME)

            version = manifest.get("format_version")
            if not _is_int(version) or version != CATALOG_FORMAT_VERSION:
                raise CatalogValidationError(
                    f"Unsupported catalog manifest format_version: {version!r} (expected {CATALOG_FORMAT_VERSION})."
                )
            if manifest.get("app") != APP_IDENTIFIER:
                raise CatalogValidationError(
                    f"Unsupported catalog manifest app: {manifest.get('app')!r} (expected {APP_IDENTIFIER!r})."
                )

            entries: list[tuple[str, str]] = []
            if "payload_files" in manifest and manifest["payload_files"] is not None:
                pfiles = manifest["payload_files"]
                if not isinstance(pfiles, list) or not pfiles:
                    raise CatalogValidationError(
                        "manifest.json payload_files must be a non-empty list."
                    )
                for idx, entry in enumerate(pfiles):
                    if not isinstance(entry, dict):
                        raise CatalogValidationError(
                            f"manifest.json payload_files[{idx}] must be an object."
                        )
                    fname = entry.get("file")
                    sha = entry.get("sha256")
                    if not isinstance(fname, str) or not fname.strip():
                        raise CatalogValidationError(
                            f"manifest.json payload_files[{idx}].file must be a non-empty string."
                        )
                    if not isinstance(sha, str) or len(sha.strip()) != 64:
                        raise CatalogValidationError(
                            f"manifest.json payload_files[{idx}].sha256 must be a 64-char hex SHA-256."
                        )
                    entries.append((fname, sha.strip().lower()))
            else:
                fname = manifest.get("payload_file")
                sha = manifest.get("sha256")
                if not isinstance(fname, str) or not fname.strip():
                    raise CatalogValidationError(
                        "manifest.json must declare a valid 'payload_file' or 'payload_files'."
                    )
                if not isinstance(sha, str) or len(sha.strip()) != 64:
                    raise CatalogValidationError(
                        "manifest.json must declare a valid 64-char hex 'sha256'."
                    )
                entries.append((fname, sha.strip().lower()))

            expected_names = {CATALOG_MANIFEST_NAME} | {fname for fname, _ in entries}
            extra_members = sorted(set(by_name.keys()) - expected_names)
            if extra_members:
                raise CatalogValidationError(
                    f"Catalog ZIP archive contains unexpected file(s): {extra_members}."
                )

            payload_docs: list[dict[str, Any]] = []
            remaining_bytes = max_bytes - len(raw_manifest)
            for fname, expected_sha in entries:
                if fname not in by_name:
                    raise CatalogValidationError(
                        f"manifest.json references missing payload file {fname!r}."
                    )
                with zf.open(by_name[fname], "r") as p_stream:
                    raw_payload = _read_bounded_stream(
                        p_stream, max(0, remaining_bytes), f"Extracted payload {fname!r}"
                    )
                remaining_bytes -= len(raw_payload)
                actual_sha = hashlib.sha256(raw_payload).hexdigest().lower()
                if actual_sha != expected_sha:
                    raise CatalogValidationError(
                        f"SHA-256 checksum mismatch for {fname!r} in catalog archive."
                    )
                doc = _decode_json_bytes(raw_payload, fname)
                if not isinstance(doc, dict):
                    raise CatalogValidationError(
                        f"Payload file {fname!r} must contain a JSON object."
                    )
                payload_docs.append(doc)

            return _merge_payload_countries(payload_docs), manifest
    except zipfile.BadZipFile as exc:
        raise CatalogValidationError(f"Corrupted ZIP archive: {exc}") from exc


def serialize_package_json(data: dict[str, Any]) -> bytes:
    """Serialize a catalog package deterministically as UTF-8 JSON bytes."""
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def write_package(
    data: dict[str, Any],
    output_path: Path | str,
    *,
    fmt: Optional[str] = None,
    force: bool = False,
) -> dict[str, Any]:
    """Validate and atomically write a catalog package as .tblight.json or .tblight.zip."""
    meta = validate_package_data(data)
    dst = Path(output_path)
    if fmt is None:
        resolved_fmt = "zip" if dst.name.lower().endswith(".zip") else "json"
    else:
        resolved_fmt = fmt
    if resolved_fmt not in ("json", "zip"):
        raise ValueError(
            f"Unsupported package format {resolved_fmt!r}. Expected 'json' or 'zip'."
        )

    if dst.exists() and not force:
        raise FileExistsError(
            f"Catalog output already exists: {dst}. Pass --force to overwrite."
        )

    dst.parent.mkdir(parents=True, exist_ok=True)
    payload_bytes = serialize_package_json(data)
    payload_sha = hashlib.sha256(payload_bytes).hexdigest()

    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{dst.name}.",
        suffix=".tmp",
        dir=str(dst.parent),
    )
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        if resolved_fmt == "json":
            tmp_path.write_bytes(payload_bytes)
            _replace_with_retry(tmp_path, dst)
            return {
                "output_path": str(dst),
                "format": "json",
                "size_bytes": dst.stat().st_size,
                "sha256": payload_sha,
                "profile": meta["profile"],
                "counts": meta["counts"],
            }

        manifest = {
            "format_version": CATALOG_FORMAT_VERSION,
            "app": APP_IDENTIFIER,
            "profile": meta["profile"],
            "created_at": data.get("created_at"),
            "source": data.get("source"),
            "attribution": data.get("attribution"),
            "scope": data.get("scope"),
            "payload_file": CATALOG_PAYLOAD_NAME,
            "sha256": payload_sha,
            "size_bytes": len(payload_bytes),
        }
        manifest_bytes = (
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
        ).encode("utf-8")

        with zipfile.ZipFile(
            tmp_path, mode="w", compression=zipfile.ZIP_DEFLATED
        ) as zf:
            # Fixed ZIP timestamp for deterministic archive output.
            payload_info = zipfile.ZipInfo(
                filename=CATALOG_PAYLOAD_NAME, date_time=(2026, 1, 1, 0, 0, 0)
            )
            payload_info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(payload_info, payload_bytes)

            manifest_info = zipfile.ZipInfo(
                filename=CATALOG_MANIFEST_NAME, date_time=(2026, 1, 1, 0, 0, 0)
            )
            manifest_info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(manifest_info, manifest_bytes)

        _replace_with_retry(tmp_path, dst)
        return {
            "output_path": str(dst),
            "format": "zip",
            "size_bytes": dst.stat().st_size,
            "sha256": payload_sha,
            "profile": meta["profile"],
            "counts": meta["counts"],
            "manifest": manifest,
        }
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


_ATTRIBUTE_TABLE_SPECS: tuple[tuple[str, str, str, str, str], ...] = (
    ("requirements", "VA", "A", "A", "ANFORDERUNG"),
    ("character", "VC", "C", "C", "CHARAKTER"),
    ("suitability", "VE", "E", "E", "EIGNUNG"),
    ("info", "VI", "I", "INFO", "INFO"),
    ("exposure", "VL", "L", "LAGE", "LAGE"),
    ("inclination", "VN", "N", "N", "NEIGUNG"),
    ("protection_types", "VS", "S", "S", "SIART"),
)


def _norm(value: str) -> str:
    return value.strip().casefold()


def _clean_opt_str(value: Any) -> Optional[str]:
    if value is None:
        return None
    text = str(value)
    return text if text != "" else None


def _table_exists(con: sqlite3.Connection, table: str) -> bool:
    row = con.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
    ).fetchone()
    return row is not None


def _load_id_to_label(
    con: sqlite3.Connection, table: str, id_col: str, label_col: str
) -> dict[int, str]:
    if not _table_exists(con, table):
        return {}
    result: dict[int, str] = {}
    for row in con.execute(f'SELECT "{id_col}", "{label_col}" FROM "{table}"').fetchall():
        if row[0] is not None and row[1] is not None and str(row[1]).strip():
            result[int(row[0])] = str(row[1])
    return result


def _load_scale_labels(con: sqlite3.Connection) -> dict[int, str]:
    if not _table_exists(con, "SKALEN"):
        return {}
    result: dict[int, str] = {}
    for row in con.execute('SELECT "ID", "SKALA", "AKZ" FROM "SKALEN"').fetchall():
        label = row[1] if (row[1] is not None and str(row[1]).strip()) else row[2]
        if row[0] is not None and label is not None and str(label).strip():
            result[int(row[0])] = str(label)
    return result


def _select_export_slice(
    con: sqlite3.Connection,
    *,
    regions: Optional[list[str]] = None,
    areas: Optional[list[str]] = None,
    summits: Optional[list[str]] = None,
) -> tuple[list[sqlite3.Row], list[sqlite3.Row], list[sqlite3.Row]]:
    """Resolve non-private (regions, areas, summits) rows matching optional CLI selectors."""
    region_rows = con.execute(
        """
        SELECT ID, REGION, NAME2, LAND_ID, NOTIZ, POSNR
        FROM REGIONEN
        ORDER BY (POSNR IS NULL), POSNR ASC, ID ASC
        """
    ).fetchall()

    if regions:
        wanted_regions = {_norm(r) for r in regions}
        matched_regions = [r for r in region_rows if _norm(r["REGION"]) in wanted_regions]
        found_names = {_norm(r["REGION"]) for r in matched_regions}
        missing = [r for r in regions if _norm(r) not in found_names]
        if missing:
            raise CatalogValidationError(f"Region(s) not found in database: {missing}")
        region_rows = matched_regions

    region_ids = {r["ID"] for r in region_rows}
    area_rows = [
        row
        for row in con.execute(
            """
            SELECT ID, REGION_ID, GEBIET, NAME2, SKALA, GESTEIN, NOTIZ, POSNR, Q
            FROM GEBIETE
            ORDER BY (POSNR IS NULL), POSNR ASC, ID ASC
            """
        ).fetchall()
        if row["REGION_ID"] in region_ids
    ]

    if areas:
        wanted_areas = {_norm(a) for a in areas}
        matched_areas = [a for a in area_rows if _norm(a["GEBIET"]) in wanted_areas]
        found_names = {_norm(a["GEBIET"]) for a in matched_areas}
        missing = [a for a in areas if _norm(a) not in found_names]
        if missing:
            raise CatalogValidationError(f"Area(s) not found in database: {missing}")
        area_rows = matched_areas
        kept_region_ids = {a["REGION_ID"] for a in area_rows}
        region_rows = [r for r in region_rows if r["ID"] in kept_region_ids]

    area_ids = {a["ID"] for a in area_rows}
    summit_rows = [
        row
        for row in con.execute(
            """
            SELECT ID, GEBIET_ID, GIPFEL, NAME2, QG, SPERRDATAB, SPERRDATBIS,
                   KINDF, NOTIZ, POSNR, TYP, STATUS, GRUPPE_ID, H, PRIVAT, GPS_B, GPS_L
            FROM GIPFEL
            WHERE COALESCE(PRIVAT, 'F') != 'T'
            ORDER BY (POSNR IS NULL), POSNR ASC, ID ASC
            """
        ).fetchall()
        if row["GEBIET_ID"] in area_ids
    ]

    if summits:
        wanted_summits = {_norm(s) for s in summits}
        matched_summits = [
            s for s in summit_rows if _norm(s["GIPFEL"]) in wanted_summits
        ]
        found_names = {_norm(s["GIPFEL"]) for s in matched_summits}
        missing = [s for s in summits if _norm(s) not in found_names]
        if missing:
            raise CatalogValidationError(
                f"Non-private summit(s) not found in database: {missing}"
            )
        summit_rows = matched_summits
        kept_area_ids = {s["GEBIET_ID"] for s in summit_rows}
        area_rows = [a for a in area_rows if a["ID"] in kept_area_ids]
        kept_region_ids = {a["REGION_ID"] for a in area_rows}
        region_rows = [r for r in region_rows if r["ID"] in kept_region_ids]

    return region_rows, area_rows, summit_rows


def export_catalog(
    db_path: Path | str,
    output_path: Path | str,
    *,
    regions: Optional[list[str]] = None,
    areas: Optional[list[str]] = None,
    summits: Optional[list[str]] = None,
    profile: str = "public",
    fmt: Optional[str] = None,
    force: bool = False,
    source: Optional[str] = None,
    attribution: Optional[str] = None,
    include_timestamp: bool = True,
) -> dict[str, Any]:
    """Export a sanitized, allowlist-validated catalog slice to .tblight.json or .tblight.zip."""
    if profile not in VALID_PROFILES:
        raise CatalogValidationError(
            f"Unsupported export profile: {profile!r} (expected one of {VALID_PROFILES})."
        )

    src = Path(db_path)
    if not src.is_file():
        raise FileNotFoundError(f"Database file not found: {src}")

    warnings: list[str] = []
    con = _open_readonly(src)
    con.row_factory = sqlite3.Row
    try:
        region_rows, area_rows, summit_rows = _select_export_slice(
            con, regions=regions, areas=areas, summits=summits
        )

        scales = _load_scale_labels(con)
        rock_types = _load_id_to_label(con, "GESTEINE", "ID", "GESTEIN")
        gipfel_types = _load_id_to_label(con, "GIPFELTYPEN", "ID", "TYP")
        weg_types = _load_id_to_label(con, "WEGETYPEN", "ID", "WEGTYP")
        statuses = _load_id_to_label(con, "STATUS", "ID", "STATUS")
        aspects = _load_id_to_label(con, "AUSRICHTUNG", "ID", "HR")

        # Load country rows referenced by selected regions
        land_by_id: dict[int, sqlite3.Row] = {
            row["ID"]: row
            for row in con.execute(
                'SELECT ID, NKZ, LAND FROM LAND ORDER BY LAND ASC, ID ASC'
            ).fetchall()
        }
        for reg in region_rows:
            if reg["LAND_ID"] is None or reg["LAND_ID"] not in land_by_id:
                raise CatalogValidationError(
                    f"Region {reg['REGION']!r} (ID={reg['ID']}) has no valid LAND_ID; assign a country before exporting."
                )

        area_ids = {a["ID"] for a in area_rows}
        summit_ids = {s["ID"] for s in summit_rows}

        # Load summit groups per area (if --summit filter is active, keep only groups used by exported summits)
        used_group_ids = {
            s["GRUPPE_ID"] for s in summit_rows if s["GRUPPE_ID"] is not None
        }
        groups_by_area: dict[int, list[sqlite3.Row]] = {}
        group_name_by_id: dict[int, str] = {}
        for grp in con.execute(
            """
            SELECT ID, GEBIET_ID, GRUPPE, NOTIZ, QGR, KINDFGR
            FROM GIPFELGRUPPEN
            ORDER BY GRUPPE ASC, ID ASC
            """
        ).fetchall():
            if grp["GEBIET_ID"] not in area_ids:
                continue
            if summits and grp["ID"] not in used_group_ids:
                continue
            groups_by_area.setdefault(grp["GEBIET_ID"], []).append(grp)
            group_name_by_id[grp["ID"]] = grp["GRUPPE"]

        # Load non-private routes for exported summits
        routes_by_summit: dict[int, list[sqlite3.Row]] = {}
        exported_route_ids: set[int] = set()
        for weg in con.execute(
            """
            SELECT ID, GIPFEL_ID, WEG, NAME2, QW, SI, GRDX, GRDXOU, GRDXRP, GRDSP,
                   GRDO, NOTIZ, CRUX, TIPP, BESCHREIBUNG, TYP, STATUS, EB_TEXT, EBEG,
                   POSNR, NR, AUSRICHTUNG, GRAD, PRIVAT, KEY_TT, KEY_BDB, VAR_ZU
            FROM WEGE
            WHERE COALESCE(PRIVAT, 'F') != 'T'
            ORDER BY (POSNR IS NULL), POSNR ASC, ID ASC
            """
        ).fetchall():
            if weg["GIPFEL_ID"] not in summit_ids:
                continue
            routes_by_summit.setdefault(weg["GIPFEL_ID"], []).append(weg)
            exported_route_ids.add(weg["ID"])

        # Load route attributes (VA..VS) for exported routes
        attrs_by_route: dict[int, dict[str, list[str]]] = {}
        for attr_key, join_table, fk_col, ref_table, ref_label_col in _ATTRIBUTE_TABLE_SPECS:
            if not (_table_exists(con, join_table) and _table_exists(con, ref_table)):
                continue
            rows = con.execute(
                f"""
                SELECT j.WEG_ID, r."{ref_label_col}" AS label
                FROM "{join_table}" j
                JOIN "{ref_table}" r ON r.ID = j."{fk_col}"
                WHERE r."{ref_label_col}" IS NOT NULL AND TRIM(r."{ref_label_col}") != ''
                ORDER BY (j.POSNR IS NULL), j.POSNR ASC, j.ID ASC
                """
            ).fetchall()
            for row in rows:
                wid = row["WEG_ID"]
                if wid not in exported_route_ids:
                    continue
                bucket = attrs_by_route.setdefault(wid, {})
                values = bucket.setdefault(attr_key, [])
                label = str(row["label"])
                if label not in values:
                    values.append(label)

        # Load MSL rows for exported routes
        msl_by_route: dict[int, list[sqlite3.Row]] = {}
        if _table_exists(con, "MSL"):
            for msl in con.execute(
                """
                SELECT ID, WEG_ID, NSL, L, TZ, TK, TA, EINSTUFUNG,
                       GRDXUIAA, GRDXAUIAA, GRDAUIAA,
                       SICHERUNG, ABSTIEG, ZUSTIEG, EINSTIEG
                FROM MSL
                ORDER BY ID ASC
                """
            ).fetchall():
                if msl["WEG_ID"] in exported_route_ids:
                    msl_by_route.setdefault(msl["WEG_ID"], []).append(msl)

        # Assemble nested hierarchy
        areas_by_region: dict[int, list[sqlite3.Row]] = {}
        for area in area_rows:
            areas_by_region.setdefault(area["REGION_ID"], []).append(area)

        summits_by_area: dict[int, list[sqlite3.Row]] = {}
        for summit in summit_rows:
            summits_by_area.setdefault(summit["GEBIET_ID"], []).append(summit)

        regions_by_land: dict[int, list[sqlite3.Row]] = {}
        for reg in region_rows:
            regions_by_land.setdefault(reg["LAND_ID"], []).append(reg)

        countries_out: list[dict[str, Any]] = []
        for land_id, land_row in land_by_id.items():
            land_regions = regions_by_land.get(land_id)
            if not land_regions:
                continue
            regions_out: list[dict[str, Any]] = []
            for reg in land_regions:
                areas_out: list[dict[str, Any]] = []
                for area in areas_by_region.get(reg["ID"], []):
                    groups_out: list[dict[str, Any]] = []
                    for grp in groups_by_area.get(area["ID"], []):
                        grp_obj: dict[str, Any] = {
                            "name": grp["GRUPPE"],
                            "quality": grp["QGR"],
                            "child_friendly": grp["KINDFGR"],
                        }
                        if profile == "share":
                            grp_obj["notes"] = _clean_opt_str(grp["NOTIZ"])
                        groups_out.append(grp_obj)

                    summits_out: list[dict[str, Any]] = []
                    for summit in summits_by_area.get(area["ID"], []):
                        s_routes = routes_by_summit.get(summit["ID"], [])
                        route_names_by_id = {w["ID"]: w["WEG"] for w in s_routes}

                        routes_out: list[dict[str, Any]] = []
                        for weg in s_routes:
                            variant_of: Optional[str] = None
                            if weg["VAR_ZU"] is not None:
                                target_name = route_names_by_id.get(weg["VAR_ZU"])
                                if target_name is not None:
                                    variant_of = target_name
                                else:
                                    warnings.append(
                                        f"Route {weg['WEG']!r} on summit {summit['GIPFEL']!r}: "
                                        f"cleared dangling/excluded VAR_ZU reference (ID={weg['VAR_ZU']})."
                                    )

                            msl_rows = msl_by_route.get(weg["ID"], [])
                            msl_obj: Optional[dict[str, Any]] = None
                            if len(msl_rows) == 1:
                                m = msl_rows[0]
                                msl_obj = {
                                    "pitches": m["NSL"],
                                    "length_m": m["L"],
                                    "approach_time": _clean_opt_str(m["TZ"]),
                                    "climbing_time": _clean_opt_str(m["TK"]),
                                    "descent_time": _clean_opt_str(m["TA"]),
                                    "rating": _clean_opt_str(m["EINSTUFUNG"]),
                                    "grade_uiaa": m["GRDXUIAA"],
                                    "grade_uiaa_obligatory": m["GRDXAUIAA"],
                                    "aid_grade": m["GRDAUIAA"],
                                }
                                if profile == "share":
                                    msl_obj["protection_notes"] = _clean_opt_str(m["SICHERUNG"])
                                    msl_obj["descent_notes"] = _clean_opt_str(m["ABSTIEG"])
                                    msl_obj["approach_notes"] = _clean_opt_str(m["ZUSTIEG"])
                                    msl_obj["start_notes"] = _clean_opt_str(m["EINSTIEG"])
                            elif len(msl_rows) > 1:
                                warnings.append(
                                    f"Route {weg['WEG']!r} on summit {summit['GIPFEL']!r} has "
                                    f"{len(msl_rows)} MSL rows; omitted ambiguous MSL payload."
                                )

                            route_obj: dict[str, Any] = {
                                "name": weg["WEG"],
                                "name2": _clean_opt_str(weg["NAME2"]),
                                "number": weg["NR"],
                                "type": weg_types.get(weg["TYP"]) if weg["TYP"] is not None else None,
                                "status": statuses.get(weg["STATUS"]) if weg["STATUS"] is not None else None,
                                "grade": weg["GRDX"],
                                "grade_ou": weg["GRDXOU"],
                                "grade_rp": weg["GRDXRP"],
                                "grade_jump": weg["GRDSP"],
                                "grade_original": _clean_opt_str(weg["GRDO"]),
                                "grade_text": _clean_opt_str(weg["GRAD"]),
                                "quality": weg["QW"],
                                "protection": weg["SI"],
                                "aspect": aspects.get(weg["AUSRICHTUNG"]) if weg["AUSRICHTUNG"] is not None else None,
                                "variant_of": variant_of,
                                "key_bdb": weg["KEY_BDB"],
                                "key_tt": weg["KEY_TT"],
                                "first_ascent_year": weg["EBEG"],
                                "attributes": attrs_by_route.get(weg["ID"], {}),
                                "msl": msl_obj,
                            }
                            if profile == "share":
                                route_obj["first_ascent_text"] = _clean_opt_str(weg["EB_TEXT"])
                                route_obj["description"] = _clean_opt_str(weg["BESCHREIBUNG"])
                                route_obj["crux"] = _clean_opt_str(weg["CRUX"])
                                route_obj["tip"] = _clean_opt_str(weg["TIPP"])
                                route_obj["notes"] = _clean_opt_str(weg["NOTIZ"])
                            routes_out.append(route_obj)

                        summit_obj: dict[str, Any] = {
                            "name": summit["GIPFEL"],
                            "name2": _clean_opt_str(summit["NAME2"]),
                            "group": group_name_by_id.get(summit["GRUPPE_ID"]) if summit["GRUPPE_ID"] is not None else None,
                            "type": gipfel_types.get(summit["TYP"]) if summit["TYP"] is not None else None,
                            "status": statuses.get(summit["STATUS"]) if summit["STATUS"] is not None else None,
                            "quality": summit["QG"],
                            "child_friendly": summit["KINDF"],
                            "height": summit["H"],
                            "closure_from": summit["SPERRDATAB"],
                            "closure_to": summit["SPERRDATBIS"],
                            "gps_lat": summit["GPS_B"],
                            "gps_lon": summit["GPS_L"],
                            "routes": routes_out,
                        }
                        if profile == "share":
                            summit_obj["notes"] = _clean_opt_str(summit["NOTIZ"])
                        summits_out.append(summit_obj)

                    area_obj: dict[str, Any] = {
                        "name": area["GEBIET"],
                        "name2": _clean_opt_str(area["NAME2"]),
                        "scale": scales.get(area["SKALA"]) if area["SKALA"] is not None else None,
                        "rock_type": rock_types.get(area["GESTEIN"]) if area["GESTEIN"] is not None else None,
                        "quality": area["Q"],
                        "summit_groups": groups_out,
                        "summits": summits_out,
                    }
                    if profile == "share":
                        area_obj["notes"] = _clean_opt_str(area["NOTIZ"])
                    areas_out.append(area_obj)

                reg_obj: dict[str, Any] = {
                    "name": reg["REGION"],
                    "name2": _clean_opt_str(reg["NAME2"]),
                    "areas": areas_out,
                }
                if profile == "share":
                    reg_obj["notes"] = _clean_opt_str(reg["NOTIZ"])
                regions_out.append(reg_obj)

            countries_out.append(
                {
                    "nkz": land_row["NKZ"],
                    "name": land_row["LAND"],
                    "regions": regions_out,
                }
            )
    finally:
        con.close()

    package_data: dict[str, Any] = {
        "format_version": CATALOG_FORMAT_VERSION,
        "app": APP_IDENTIFIER,
        "profile": profile,
        "created_at": _utc_now_iso() if include_timestamp else None,
        "source": source,
        "attribution": attribution,
        "scope": {
            "regions": [r["REGION"] for r in region_rows],
            "areas": [a["GEBIET"] for a in area_rows],
            "summits": [s["GIPFEL"] for s in summit_rows] if summits else [],
            "counts": None,
        },
        "countries": countries_out,
    }
    meta = validate_package_data(package_data, expected_profile=profile)
    package_data["scope"]["counts"] = meta["counts"]

    result = write_package(package_data, output_path, fmt=fmt, force=force)
    result["warnings"] = warnings
    return result


# ---------------------------------------------------------------------------
# Additive Import & Merge Engine (Read-Only Preview + Transactional Apply)
# ---------------------------------------------------------------------------

_ENTITY_BUCKETS = (
    "countries",
    "regions",
    "areas",
    "summit_groups",
    "summits",
    "routes",
    "msl",
)


def _empty_entity_counts() -> dict[str, dict[str, int]]:
    return {
        name: {"added": 0, "updated": 0, "skipped": 0} for name in _ENTITY_BUCKETS
    }


def _ensure_writable_target_db(db_path: Path) -> None:
    if not db_path.is_file():
        raise CatalogSchemaError(f"Database file not found: {db_path}")
    ok, missing = inspect_schema_integrity(db_path)
    if not ok:
        details = "; ".join(missing)
        raise CatalogSchemaError(
            f"Database lacks required Tourenbuch schema integrity constraints ({details})."
        )


class _ReferenceMaps:
    """Loaded canonical fixed vocabularies and mutable open lookup maps."""

    def __init__(self, con: sqlite3.Connection) -> None:
        self.grade_ids: set[int] = {
            int(r[0]) for r in con.execute('SELECT "GRDX" FROM "GRADE"').fetchall()
        }
        self.grade_uiaa_ids: set[int] = (
            {
                int(r[0])
                for r in con.execute('SELECT "GRDXUIAA" FROM "GRADEUIAA"').fetchall()
            }
            if _table_exists(con, "GRADEUIAA")
            else set()
        )
        self.grdsprung_ids: set[int] = (
            {int(r[0]) for r in con.execute('SELECT "ID" FROM "GRDSPRUNG"').fetchall()}
            if _table_exists(con, "GRDSPRUNG")
            else set()
        )
        self.q_ids: set[int] = (
            {int(r[0]) for r in con.execute('SELECT "ID" FROM "Q"').fetchall()}
            if _table_exists(con, "Q")
            else set()
        )
        self.si_ids: set[int] = (
            {int(r[0]) for r in con.execute('SELECT "ID" FROM "SI"').fetchall()}
            if _table_exists(con, "SI")
            else set()
        )
        self.gipfel_types: dict[str, int] = self._load_label_to_id(
            con, "GIPFELTYPEN", "ID", "TYP"
        )
        self.weg_types: dict[str, int] = self._load_label_to_id(
            con, "WEGETYPEN", "ID", "WEGTYP"
        )
        self.statuses: dict[str, int] = self._load_label_to_id(
            con, "STATUS", "ID", "STATUS"
        )
        self.aspects: dict[str, int] = self._load_label_to_id(
            con, "AUSRICHTUNG", "ID", "HR"
        )
        self.attr_maps: dict[str, dict[str, int]] = {}
        for attr_key, _jt, _fk, ref_table, ref_label_col in _ATTRIBUTE_TABLE_SPECS:
            self.attr_maps[attr_key] = self._load_label_to_id(
                con, ref_table, "ID", ref_label_col
            )

        # Open lookups (can auto-insert missing entries on import)
        self.land_by_nkz: dict[str, int] = {}
        self.land_by_name: dict[str, int] = {}
        for r in con.execute('SELECT "ID", "NKZ", "LAND" FROM "LAND" ORDER BY ID ASC').fetchall():
            if r[1] and str(r[1]).strip():
                self.land_by_nkz.setdefault(_norm(str(r[1])), int(r[0]))
            if r[2] and str(r[2]).strip():
                self.land_by_name.setdefault(_norm(str(r[2])), int(r[0]))

        self.scale_by_label: dict[str, int] = {}
        if _table_exists(con, "SKALEN"):
            for r in con.execute(
                'SELECT "ID", "SKALA", "AKZ" FROM "SKALEN" ORDER BY ID ASC'
            ).fetchall():
                if r[1] and str(r[1]).strip():
                    self.scale_by_label.setdefault(_norm(str(r[1])), int(r[0]))
                if r[2] and str(r[2]).strip():
                    self.scale_by_label.setdefault(_norm(str(r[2])), int(r[0]))

        self.rock_by_name: dict[str, int] = {}
        if _table_exists(con, "GESTEINE"):
            for r in con.execute(
                'SELECT "ID", "GESTEIN" FROM "GESTEINE" ORDER BY ID ASC'
            ).fetchall():
                if r[1] and str(r[1]).strip():
                    self.rock_by_name.setdefault(_norm(str(r[1])), int(r[0]))

    @staticmethod
    def _load_label_to_id(
        con: sqlite3.Connection, table: str, id_col: str, label_col: str
    ) -> dict[str, int]:
        if not _table_exists(con, table):
            return {}
        out: dict[str, int] = {}
        for r in con.execute(
            f'SELECT "{id_col}", "{label_col}" FROM "{table}" ORDER BY "{id_col}" ASC'
        ).fetchall():
            if r[0] is not None and r[1] is not None and str(r[1]).strip():
                out.setdefault(_norm(str(r[1])), int(r[0]))
        return out

    def validate_package_lookups(self, data: dict[str, Any]) -> None:
        """Validate all fixed built-in vocabulary references before any write."""
        for c_idx, country in enumerate(data.get("countries", [])):
            for r_idx, region in enumerate(country.get("regions", [])):
                for a_idx, area in enumerate(region.get("areas", [])):
                    a_path = f"countries[{c_idx}].regions[{r_idx}].areas[{a_idx}]"
                    self._check_int_in(area.get("quality"), self.q_ids, f"{a_path}.quality", "Q")
                    for g_idx, grp in enumerate(area.get("summit_groups", [])):
                        g_path = f"{a_path}.summit_groups[{g_idx}]"
                        self._check_int_in(grp.get("quality"), self.q_ids, f"{g_path}.quality", "Q")
                        self._check_int_in(grp.get("child_friendly"), self.q_ids, f"{g_path}.child_friendly", "Q")
                    for s_idx, summit in enumerate(area.get("summits", [])):
                        s_path = f"{a_path}.summits[{s_idx}]"
                        self._check_label_in(summit.get("type"), self.gipfel_types, f"{s_path}.type", "GIPFELTYPEN")
                        self._check_label_in(summit.get("status"), self.statuses, f"{s_path}.status", "STATUS")
                        self._check_int_in(summit.get("quality"), self.q_ids, f"{s_path}.quality", "Q")
                        self._check_int_in(summit.get("child_friendly"), self.q_ids, f"{s_path}.child_friendly", "Q")
                        for w_idx, route in enumerate(summit.get("routes", [])):
                            w_path = f"{s_path}.routes[{w_idx}]"
                            self._check_label_in(route.get("type"), self.weg_types, f"{w_path}.type", "WEGETYPEN")
                            self._check_label_in(route.get("status"), self.statuses, f"{w_path}.status", "STATUS")
                            self._check_label_in(route.get("aspect"), self.aspects, f"{w_path}.aspect", "AUSRICHTUNG")
                            for gkey in ("grade", "grade_ou", "grade_rp"):
                                self._check_int_in(route.get(gkey), self.grade_ids, f"{w_path}.{gkey}", "GRADE")
                            self._check_int_in(route.get("grade_jump"), self.grdsprung_ids, f"{w_path}.grade_jump", "GRDSPRUNG")
                            self._check_int_in(route.get("quality"), self.q_ids, f"{w_path}.quality", "Q")
                            self._check_int_in(route.get("protection"), self.si_ids, f"{w_path}.protection", "SI")
                            attrs = route.get("attributes") or {}
                            for attr_key, labels in attrs.items():
                                if not labels:
                                    continue
                                ref_map = self.attr_maps.get(attr_key, {})
                                for idx, lbl in enumerate(labels):
                                    self._check_label_in(
                                        lbl,
                                        ref_map,
                                        f"{w_path}.attributes.{attr_key}[{idx}]",
                                        attr_key,
                                    )
                            msl = route.get("msl")
                            if msl is not None:
                                m_path = f"{w_path}.msl"
                                self._check_int_in(
                                    msl.get("grade_uiaa"),
                                    self.grade_uiaa_ids,
                                    f"{m_path}.grade_uiaa",
                                    "GRADEUIAA",
                                )
                                self._check_int_in(
                                    msl.get("grade_uiaa_obligatory"),
                                    self.grade_uiaa_ids,
                                    f"{m_path}.grade_uiaa_obligatory",
                                    "GRADEUIAA",
                                )

    @staticmethod
    def _check_int_in(
        value: Optional[int], valid_set: set[int], path: str, table_name: str
    ) -> None:
        if value is not None and value not in valid_set:
            raise CatalogValidationError(
                f"{path}: invalid {table_name} reference value {value!r}."
            )

    @staticmethod
    def _check_label_in(
        value: Optional[str], valid_map: dict[str, int], path: str, table_name: str
    ) -> None:
        if value is not None and _norm(value) not in valid_map:
            raise CatalogValidationError(
                f"{path}: unknown {table_name} value {value!r}."
            )


class _CatalogMerger:
    """Shared merge executor supporting pure read-only dry-run and real SQLite writes."""

    def __init__(
        self,
        con: sqlite3.Connection,
        mode: str,
        *,
        dry_run: bool,
    ) -> None:
        self.con = con
        self.mode = mode
        self.dry_run = dry_run
        self.refs = _ReferenceMaps(con)
        self.counts = _empty_entity_counts()
        self.new_lookups = {"countries": 0, "scales": 0, "rock_types": 0}
        self.warnings: list[str] = []
        self._virtual_seq = -1
        self._next_posnr_cache: dict[tuple[str, Any], int] = {}
        # Track rows inserted during this run (for intra-package reuse & preview)
        self._inserted_regions: dict[tuple[int, str], int] = {}
        self._inserted_areas: dict[tuple[int, str], int] = {}
        self._inserted_groups: dict[tuple[int, str], int] = {}
        self._inserted_summits: dict[tuple[int, str], int] = {}

    def _alloc_virtual_id(self) -> int:
        vid = self._virtual_seq
        self._virtual_seq -= 1
        return vid

    def _next_posnr(self, table: str, scope_key: Any, where_sql: str, params: tuple[Any, ...]) -> int:
        cache_key = (table, scope_key)
        if cache_key not in self._next_posnr_cache:
            if any(isinstance(p, int) and p < 0 for p in params):
                self._next_posnr_cache[cache_key] = 1
            else:
                row = self.con.execute(
                    f'SELECT COUNT(*), MAX(POSNR) FROM "{table}" WHERE {where_sql}',
                    params,
                ).fetchone()
                cnt = int(row[0] or 0)
                max_pos = int(row[1]) if row[1] is not None else 0
                self._next_posnr_cache[cache_key] = 1 if cnt == 0 else max(max_pos, cnt) + 1
        val = self._next_posnr_cache[cache_key]
        self._next_posnr_cache[cache_key] = val + 1
        return val

    def _resolve_or_create_land(self, nkz: str, name: str) -> int:
        key_nkz = _norm(nkz)
        key_name = _norm(name)
        existing = self.refs.land_by_nkz.get(key_nkz)
        if existing is None:
            existing = self.refs.land_by_name.get(key_name)
        if existing is not None:
            self.counts["countries"]["skipped"] += 1
            return existing

        if self.dry_run:
            land_id = self._alloc_virtual_id()
        else:
            cur = self.con.execute(
                'INSERT INTO "LAND" ("NKZ", "LAND", "TYPISCH") VALUES (?, ?, ?)',
                (nkz.strip(), name.strip(), "F"),
            )
            land_id = int(cur.lastrowid)
        self.refs.land_by_nkz[key_nkz] = land_id
        self.refs.land_by_name[key_name] = land_id
        self.counts["countries"]["added"] += 1
        self.new_lookups["countries"] += 1
        return land_id

    def _resolve_or_create_scale(self, scale: Optional[str]) -> Optional[int]:
        if scale is None or not scale.strip():
            return None
        key = _norm(scale)
        existing = self.refs.scale_by_label.get(key)
        if existing is not None:
            return existing
        if self.dry_run:
            sid = self._alloc_virtual_id()
        else:
            cur = self.con.execute(
                'INSERT INTO "SKALEN" ("SKALA", "AKZ") VALUES (?, NULL)',
                (scale.strip(),),
            )
            sid = int(cur.lastrowid)
        self.refs.scale_by_label[key] = sid
        self.new_lookups["scales"] += 1
        return sid

    def _resolve_or_create_rock(self, rock_type: Optional[str]) -> Optional[int]:
        if rock_type is None or not rock_type.strip():
            return None
        key = _norm(rock_type)
        existing = self.refs.rock_by_name.get(key)
        if existing is not None:
            return existing
        if self.dry_run:
            rid = self._alloc_virtual_id()
        else:
            cur = self.con.execute(
                'INSERT INTO "GESTEINE" ("GESTEIN") VALUES (?)',
                (rock_type.strip(),),
            )
            rid = int(cur.lastrowid)
        self.refs.rock_by_name[key] = rid
        self.new_lookups["rock_types"] += 1
        return rid

    @staticmethod
    def _is_empty(val: Any) -> bool:
        return val is None or (isinstance(val, str) and val == "")

    def _compute_updates(
        self,
        existing: sqlite3.Row,
        incoming: dict[str, Any],
    ) -> dict[str, Any]:
        """Compute column updates for a matched row under the active conflict mode.

        Local non-empty NOTIZ is NEVER overwritten in any mode.
        Omitted / null fields in incoming never erase existing local values.
        """
        if self.mode == "add-only":
            return {}
        updates: dict[str, Any] = {}
        for col, new_val in incoming.items():
            if new_val is None:
                continue
            cur_val = existing[col]
            if col == "NOTIZ":
                # Never overwrite existing local NOTIZ in any mode
                if self._is_empty(cur_val) and not self._is_empty(new_val):
                    updates[col] = new_val
                continue
            if self.mode == "fill-missing":
                if self._is_empty(cur_val) and not self._is_empty(new_val):
                    updates[col] = new_val
            elif self.mode == "update-metadata":
                if cur_val != new_val:
                    updates[col] = new_val
        return updates

    def _apply_updates(self, table: str, row_id: int, updates: dict[str, Any]) -> None:
        if self.dry_run or not updates:
            return
        set_sql = ", ".join(f'"{col}" = ?' for col in updates)
        params = list(updates.values()) + [row_id]
        self.con.execute(f'UPDATE "{table}" SET {set_sql} WHERE "ID" = ?', params)

    def _pick_match(
        self, rows: list[sqlite3.Row], entity_label: str, name: str
    ) -> Optional[sqlite3.Row]:
        if not rows:
            return None
        if len(rows) > 1:
            self.warnings.append(
                f"Ambiguous match for {entity_label} {name!r} ({len(rows)} existing rows); "
                f"selected ID={rows[0]['ID']}."
            )
        return rows[0]

    def run(self, data: dict[str, Any]) -> dict[str, Any]:
        self.refs.validate_package_lookups(data)

        for country in data.get("countries", []):
            land_id = self._resolve_or_create_land(country["nkz"], country["name"])
            for region in country.get("regions", []):
                self._merge_region(land_id, region)

        return {
            "entities": self.counts,
            "new_lookups": self.new_lookups,
            "warnings": self.warnings,
        }

    def _merge_region(self, land_id: int, region: dict[str, Any]) -> None:
        name = region["name"].strip()
        norm_name = _norm(name)
        existing: Optional[sqlite3.Row] = None
        if land_id > 0:
            rows = [
                r
                for r in self.con.execute(
                    """
                    SELECT ID, REGION, NAME2, NOTIZ, POSNR
                    FROM REGIONEN
                    WHERE LAND_ID = ?
                    ORDER BY (POSNR IS NULL), POSNR ASC, ID ASC
                    """,
                    (land_id,),
                ).fetchall()
                if _norm(r["REGION"]) == norm_name
            ]
            existing = self._pick_match(rows, "region", name)

        if existing is not None:
            region_id = int(existing["ID"])
            incoming: dict[str, Any] = {"NAME2": region.get("name2")}
            if "notes" in region:
                incoming["NOTIZ"] = region.get("notes")
            updates = self._compute_updates(existing, incoming)
            if updates:
                self._apply_updates("REGIONEN", region_id, updates)
                self.counts["regions"]["updated"] += 1
            else:
                self.counts["regions"]["skipped"] += 1
        elif (land_id, norm_name) in self._inserted_regions:
            region_id = self._inserted_regions[(land_id, norm_name)]
            self.counts["regions"]["skipped"] += 1
        else:
            posnr = self._next_posnr("REGIONEN", land_id, "LAND_ID = ?", (land_id,))
            if self.dry_run:
                region_id = self._alloc_virtual_id()
            else:
                cur = self.con.execute(
                    """
                    INSERT INTO REGIONEN (REGION, NAME2, LAND_ID, NOTIZ, POSNR, B)
                    VALUES (?, ?, ?, ?, ?, 'F')
                    """,
                    (name, region.get("name2"), land_id, region.get("notes"), posnr),
                )
                region_id = int(cur.lastrowid)
            self._inserted_regions[(land_id, norm_name)] = region_id
            self.counts["regions"]["added"] += 1

        for area in region.get("areas", []):
            self._merge_area(region_id, area)

    def _merge_area(self, region_id: int, area: dict[str, Any]) -> None:
        name = area["name"].strip()
        norm_name = _norm(name)
        scale_id = self._resolve_or_create_scale(area.get("scale"))
        rock_id = self._resolve_or_create_rock(area.get("rock_type"))

        existing: Optional[sqlite3.Row] = None
        if region_id > 0:
            rows = [
                r
                for r in self.con.execute(
                    """
                    SELECT ID, GEBIET, NAME2, SKALA, GESTEIN, NOTIZ, POSNR, Q
                    FROM GEBIETE
                    WHERE REGION_ID = ?
                    ORDER BY (POSNR IS NULL), POSNR ASC, ID ASC
                    """,
                    (region_id,),
                ).fetchall()
                if _norm(r["GEBIET"]) == norm_name
            ]
            existing = self._pick_match(rows, "area", name)

        if existing is not None:
            area_id = int(existing["ID"])
            incoming: dict[str, Any] = {
                "NAME2": area.get("name2"),
                "SKALA": scale_id,
                "GESTEIN": rock_id,
                "Q": area.get("quality"),
            }
            if "notes" in area:
                incoming["NOTIZ"] = area.get("notes")
            updates = self._compute_updates(existing, incoming)
            if updates:
                self._apply_updates("GEBIETE", area_id, updates)
                self.counts["areas"]["updated"] += 1
            else:
                self.counts["areas"]["skipped"] += 1
        elif (region_id, norm_name) in self._inserted_areas:
            area_id = self._inserted_areas[(region_id, norm_name)]
            self.counts["areas"]["skipped"] += 1
        else:
            posnr = self._next_posnr("GEBIETE", region_id, "REGION_ID = ?", (region_id,))
            if self.dry_run:
                area_id = self._alloc_virtual_id()
            else:
                cur = self.con.execute(
                    """
                    INSERT INTO GEBIETE (
                        REGION_ID, GEBIET, NAME2, SKALA, GESTEIN, NOTIZ, X, B, POSNR, Q
                    ) VALUES (?, ?, ?, ?, ?, ?, 'F', 'F', ?, ?)
                    """,
                    (
                        region_id,
                        name,
                        area.get("name2"),
                        scale_id,
                        rock_id,
                        area.get("notes"),
                        posnr,
                        area.get("quality"),
                    ),
                )
                area_id = int(cur.lastrowid)
            self._inserted_areas[(region_id, norm_name)] = area_id
            self.counts["areas"]["added"] += 1

        group_ids_by_norm: dict[str, int] = {}
        if area_id > 0:
            for grp in self.con.execute(
                'SELECT ID, GRUPPE FROM GIPFELGRUPPEN WHERE GEBIET_ID = ? ORDER BY GRUPPE ASC, ID ASC',
                (area_id,),
            ).fetchall():
                group_ids_by_norm.setdefault(_norm(grp["GRUPPE"]), int(grp["ID"]))

        for grp in area.get("summit_groups", []):
            gid = self._merge_group(area_id, grp)
            group_ids_by_norm[_norm(grp["name"])] = gid

        for summit in area.get("summits", []):
            grp_name = summit.get("group")
            grp_id: Optional[int] = None
            if grp_name:
                grp_key = _norm(grp_name)
                if grp_key in group_ids_by_norm:
                    grp_id = group_ids_by_norm[grp_key]
                else:
                    # Summit references a group not listed explicitly in summit_groups
                    grp_id = self._merge_group(area_id, {"name": grp_name})
                    group_ids_by_norm[grp_key] = grp_id
            self._merge_summit(area_id, grp_id, summit)

    def _merge_group(self, area_id: int, grp: dict[str, Any]) -> int:
        name = grp["name"].strip()
        norm_name = _norm(name)
        existing: Optional[sqlite3.Row] = None
        if area_id > 0:
            rows = [
                r
                for r in self.con.execute(
                    """
                    SELECT ID, GRUPPE, NOTIZ, QGR, KINDFGR
                    FROM GIPFELGRUPPEN
                    WHERE GEBIET_ID = ?
                    ORDER BY GRUPPE ASC, ID ASC
                    """,
                    (area_id,),
                ).fetchall()
                if _norm(r["GRUPPE"]) == norm_name
            ]
            existing = self._pick_match(rows, "summit_group", name)

        if existing is not None:
            grp_id = int(existing["ID"])
            incoming: dict[str, Any] = {
                "QGR": grp.get("quality"),
                "KINDFGR": grp.get("child_friendly"),
            }
            if "notes" in grp:
                incoming["NOTIZ"] = grp.get("notes")
            updates = self._compute_updates(existing, incoming)
            if updates:
                self._apply_updates("GIPFELGRUPPEN", grp_id, updates)
                self.counts["summit_groups"]["updated"] += 1
            else:
                self.counts["summit_groups"]["skipped"] += 1
            return grp_id

        if (area_id, norm_name) in self._inserted_groups:
            return self._inserted_groups[(area_id, norm_name)]

        if self.dry_run:
            grp_id = self._alloc_virtual_id()
        else:
            cur = self.con.execute(
                """
                INSERT INTO GIPFELGRUPPEN (GEBIET_ID, GRUPPE, NOTIZ, B, QGR, KINDFGR)
                VALUES (?, ?, ?, 'F', ?, ?)
                """,
                (
                    area_id,
                    name,
                    grp.get("notes"),
                    grp.get("quality"),
                    grp.get("child_friendly"),
                ),
            )
            grp_id = int(cur.lastrowid)
        self._inserted_groups[(area_id, norm_name)] = grp_id
        self.counts["summit_groups"]["added"] += 1
        return grp_id

    def _merge_summit(
        self, area_id: int, group_id: Optional[int], summit: dict[str, Any]
    ) -> None:
        name = summit["name"].strip()
        norm_name = _norm(name)
        typ_id = (
            self.refs.gipfel_types[_norm(summit["type"])]
            if summit.get("type") is not None
            else None
        )
        status_id = (
            self.refs.statuses[_norm(summit["status"])]
            if summit.get("status") is not None
            else None
        )

        existing: Optional[sqlite3.Row] = None
        if area_id > 0:
            rows = [
                r
                for r in self.con.execute(
                    """
                    SELECT ID, GIPFEL, NAME2, QG, SPERRDATAB, SPERRDATBIS,
                           KINDF, NOTIZ, POSNR, TYP, STATUS, GRUPPE_ID, H, GPS_B, GPS_L
                    FROM GIPFEL
                    WHERE GEBIET_ID = ?
                    ORDER BY (POSNR IS NULL), POSNR ASC, ID ASC
                    """,
                    (area_id,),
                ).fetchall()
                if _norm(r["GIPFEL"]) == norm_name
            ]
            existing = self._pick_match(rows, "summit", name)

        if existing is not None:
            summit_id = int(existing["ID"])
            incoming: dict[str, Any] = {
                "NAME2": summit.get("name2"),
                "GRUPPE_ID": group_id,
                "TYP": typ_id,
                "STATUS": status_id,
                "QG": summit.get("quality"),
                "KINDF": summit.get("child_friendly"),
                "H": summit.get("height"),
                "SPERRDATAB": summit.get("closure_from"),
                "SPERRDATBIS": summit.get("closure_to"),
                "GPS_B": summit.get("gps_lat"),
                "GPS_L": summit.get("gps_lon"),
            }
            if "notes" in summit:
                incoming["NOTIZ"] = summit.get("notes")
            updates = self._compute_updates(existing, incoming)
            if updates:
                self._apply_updates("GIPFEL", summit_id, updates)
                self.counts["summits"]["updated"] += 1
            else:
                self.counts["summits"]["skipped"] += 1
        elif (area_id, norm_name) in self._inserted_summits:
            summit_id = self._inserted_summits[(area_id, norm_name)]
            self.counts["summits"]["skipped"] += 1
        else:
            if group_id is None:
                posnr = self._next_posnr(
                    "GIPFEL",
                    (area_id, None),
                    "GEBIET_ID = ? AND GRUPPE_ID IS NULL",
                    (area_id,),
                )
            else:
                posnr = self._next_posnr(
                    "GIPFEL",
                    (area_id, group_id),
                    "GEBIET_ID = ? AND GRUPPE_ID = ?",
                    (area_id, group_id),
                )
            if self.dry_run:
                summit_id = self._alloc_virtual_id()
            else:
                cur = self.con.execute(
                    """
                    INSERT INTO GIPFEL (
                        GEBIET_ID, GIPFEL, NAME2, QG, SPERRDATAB, SPERRDATBIS,
                        KINDF, B, X, NOTIZ, POSNR, TYP, STATUS, GRUPPE_ID,
                        H, PRIVAT, GPS_B, GPS_L
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 'F', 'F', ?, ?, ?, ?, ?, ?, 'F', ?, ?)
                    """,
                    (
                        area_id,
                        name,
                        summit.get("name2"),
                        summit.get("quality"),
                        summit.get("closure_from"),
                        summit.get("closure_to"),
                        summit.get("child_friendly"),
                        summit.get("notes"),
                        posnr,
                        typ_id,
                        status_id,
                        group_id,
                        summit.get("height"),
                        summit.get("gps_lat"),
                        summit.get("gps_lon"),
                    ),
                )
                summit_id = int(cur.lastrowid)
            self._inserted_summits[(area_id, norm_name)] = summit_id
            self.counts["summits"]["added"] += 1

        self._merge_summit_routes(summit_id, name, summit.get("routes", []))

    def _merge_summit_routes(
        self, summit_id: int, summit_name: str, routes: list[dict[str, Any]]
    ) -> None:
        existing_routes: list[sqlite3.Row] = []
        if summit_id > 0:
            existing_routes = self.con.execute(
                """
                SELECT ID, WEG, NAME2, QW, SI, GRDX, GRDXOU, GRDXRP, GRDSP, GRDO,
                       NOTIZ, CRUX, TIPP, BESCHREIBUNG, TYP, STATUS, EB_TEXT, EBEG,
                       POSNR, NR, AUSRICHTUNG, GRAD, KEY_TT, KEY_BDB, VAR_ZU
                FROM WEGE
                WHERE GIPFEL_ID = ?
                ORDER BY (POSNR IS NULL), POSNR ASC, ID ASC
                """,
                (summit_id,),
            ).fetchall()

        route_id_by_norm_name: dict[str, int] = {}
        for er in existing_routes:
            route_id_by_norm_name.setdefault(_norm(er["WEG"]), int(er["ID"]))

        # Pass 1: insert or update routes (without VAR_ZU yet)
        pass2_variants: list[tuple[int, Optional[sqlite3.Row], bool, str, bool]] = []
        for route in routes:
            rname = route["name"].strip()
            norm_rname = _norm(rname)
            typ_id = (
                self.refs.weg_types[_norm(route["type"])]
                if route.get("type") is not None
                else None
            )
            status_id = (
                self.refs.statuses[_norm(route["status"])]
                if route.get("status") is not None
                else None
            )
            aspect_id = (
                self.refs.aspects[_norm(route["aspect"])]
                if route.get("aspect") is not None
                else None
            )

            matched: Optional[sqlite3.Row] = None
            if existing_routes:
                key_bdb = route.get("key_bdb")
                key_tt = route.get("key_tt")
                if key_bdb is not None:
                    by_bdb = [r for r in existing_routes if r["KEY_BDB"] == key_bdb]
                    if len(by_bdb) > 1:
                        narrowed = [r for r in by_bdb if _norm(r["WEG"]) == norm_rname]
                        if narrowed:
                            by_bdb = narrowed
                    matched = self._pick_match(by_bdb, f"route on {summit_name!r}", rname)
                if matched is None and key_tt is not None:
                    by_tt = [r for r in existing_routes if r["KEY_TT"] == key_tt]
                    if len(by_tt) > 1:
                        narrowed = [r for r in by_tt if _norm(r["WEG"]) == norm_rname]
                        if narrowed:
                            by_tt = narrowed
                    matched = self._pick_match(by_tt, f"route on {summit_name!r}", rname)
                if matched is None:
                    by_name = [r for r in existing_routes if _norm(r["WEG"]) == norm_rname]
                    matched = self._pick_match(by_name, f"route on {summit_name!r}", rname)

            was_updated = False
            if matched is not None:
                weg_id = int(matched["ID"])
                incoming: dict[str, Any] = {
                    "NAME2": route.get("name2"),
                    "NR": route.get("number"),
                    "TYP": typ_id,
                    "STATUS": status_id,
                    "GRDX": route.get("grade"),
                    "GRDXOU": route.get("grade_ou"),
                    "GRDXRP": route.get("grade_rp"),
                    "GRDSP": route.get("grade_jump"),
                    "GRDO": route.get("grade_original"),
                    "GRAD": route.get("grade_text"),
                    "QW": route.get("quality"),
                    "SI": route.get("protection"),
                    "AUSRICHTUNG": aspect_id,
                    "KEY_BDB": route.get("key_bdb"),
                    "KEY_TT": route.get("key_tt"),
                    "EBEG": route.get("first_ascent_year"),
                }
                for json_key, db_col in (
                    ("first_ascent_text", "EB_TEXT"),
                    ("description", "BESCHREIBUNG"),
                    ("crux", "CRUX"),
                    ("tip", "TIPP"),
                    ("notes", "NOTIZ"),
                ):
                    if json_key in route:
                        incoming[db_col] = route.get(json_key)

                updates = self._compute_updates(matched, incoming)
                if updates:
                    self._apply_updates("WEGE", weg_id, updates)
                    was_updated = True

                attrs_changed = self._merge_route_attributes(
                    weg_id, route.get("attributes"), is_new=False
                )
                if attrs_changed:
                    was_updated = True

                if route.get("msl") is not None:
                    self._merge_route_msl(weg_id, rname, summit_name, route["msl"], is_new=False)

                route_id_by_norm_name.setdefault(norm_rname, weg_id)
                if route.get("variant_of"):
                    pass2_variants.append((weg_id, matched, False, route["variant_of"], was_updated))
                else:
                    if was_updated:
                        self.counts["routes"]["updated"] += 1
                    else:
                        self.counts["routes"]["skipped"] += 1
            else:
                posnr = self._next_posnr("WEGE", summit_id, "GIPFEL_ID = ?", (summit_id,))
                if self.dry_run:
                    weg_id = self._alloc_virtual_id()
                else:
                    cur = self.con.execute(
                        """
                        INSERT INTO WEGE (
                            GIPFEL_ID, WEG, NAME2, QW, SI, B, GRDX, GRDXOU, GRDXRP,
                            GRDSP, GRDO, NOTIZ, CRUX, TIPP, BESCHREIBUNG, TYP, STATUS,
                            X, EB_TEXT, EBEG, POSNR, NR, AUSRICHTUNG, GRAD, PRIVAT,
                            KEY_TT, KEY_BDB, VAR_ZU
                        ) VALUES (
                            ?, ?, ?, ?, ?, 'F', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                            'F', ?, ?, ?, ?, ?, ?, 'F', ?, ?, NULL
                        )
                        """,
                        (
                            summit_id,
                            rname,
                            route.get("name2"),
                            route.get("quality"),
                            route.get("protection"),
                            route.get("grade"),
                            route.get("grade_ou"),
                            route.get("grade_rp"),
                            route.get("grade_jump"),
                            route.get("grade_original"),
                            route.get("notes"),
                            route.get("crux"),
                            route.get("tip"),
                            route.get("description"),
                            typ_id,
                            status_id,
                            route.get("first_ascent_text"),
                            route.get("first_ascent_year"),
                            posnr,
                            route.get("number"),
                            aspect_id,
                            route.get("grade_text"),
                            route.get("key_tt"),
                            route.get("key_bdb"),
                        ),
                    )
                    weg_id = int(cur.lastrowid)
                self.counts["routes"]["added"] += 1
                self._merge_route_attributes(weg_id, route.get("attributes"), is_new=True)
                if route.get("msl") is not None:
                    self._merge_route_msl(weg_id, rname, summit_name, route["msl"], is_new=True)
                route_id_by_norm_name.setdefault(norm_rname, weg_id)
                if route.get("variant_of"):
                    pass2_variants.append((weg_id, None, True, route["variant_of"], False))

        # Pass 2: resolve WEGE.VAR_ZU within the summit
        for weg_id, matched_row, is_new, var_name, already_updated in pass2_variants:
            target_id = route_id_by_norm_name.get(_norm(var_name))
            if target_id is None or target_id == weg_id:
                self.warnings.append(
                    f"Unresolved variant_of {var_name!r} on summit {summit_name!r}; left VAR_ZU unchanged."
                )
                if not is_new:
                    if already_updated:
                        self.counts["routes"]["updated"] += 1
                    else:
                        self.counts["routes"]["skipped"] += 1
                continue

            if is_new:
                if not self.dry_run:
                    self.con.execute(
                        'UPDATE WEGE SET VAR_ZU = ? WHERE ID = ?', (target_id, weg_id)
                    )
            else:
                assert matched_row is not None
                var_updates = self._compute_updates(matched_row, {"VAR_ZU": target_id})
                if var_updates:
                    self._apply_updates("WEGE", weg_id, var_updates)
                    self.counts["routes"]["updated"] += 1
                elif already_updated:
                    self.counts["routes"]["updated"] += 1
                else:
                    self.counts["routes"]["skipped"] += 1

    def _merge_route_attributes(
        self,
        weg_id: int,
        attrs: Optional[dict[str, Any]],
        *,
        is_new: bool,
    ) -> bool:
        if not attrs:
            return False
        if not is_new and self.mode == "add-only":
            return False

        changed = False
        for attr_key, join_table, fk_col, _ref_table, _ref_label_col in _ATTRIBUTE_TABLE_SPECS:
            if attr_key not in attrs or attrs[attr_key] is None:
                continue
            ref_map = self.refs.attr_maps[attr_key]
            desired_ids: list[int] = []
            for lbl in attrs[attr_key]:
                rid = ref_map[_norm(lbl)]
                if rid not in desired_ids:
                    desired_ids.append(rid)

            if is_new:
                if not self.dry_run:
                    for pos, rid in enumerate(desired_ids, start=1):
                        self.con.execute(
                            f'INSERT INTO "{join_table}" ("WEG_ID", "{fk_col}", "POSNR") VALUES (?, ?, ?)',
                            (weg_id, rid, pos),
                        )
                continue

            existing_ids = [
                int(r[0])
                for r in self.con.execute(
                    f'SELECT "{fk_col}" FROM "{join_table}" WHERE "WEG_ID" = ? ORDER BY (POSNR IS NULL), POSNR ASC, ID ASC',
                    (weg_id,),
                ).fetchall()
            ]
            if self.mode == "fill-missing":
                to_add = [rid for rid in desired_ids if rid not in existing_ids]
                if to_add:
                    changed = True
                    if not self.dry_run:
                        base_pos = len(existing_ids)
                        for offset, rid in enumerate(to_add, start=1):
                            self.con.execute(
                                f'INSERT INTO "{join_table}" ("WEG_ID", "{fk_col}", "POSNR") VALUES (?, ?, ?)',
                                (weg_id, rid, base_pos + offset),
                            )
            elif self.mode == "update-metadata":
                if existing_ids != desired_ids:
                    changed = True
                    if not self.dry_run:
                        self.con.execute(
                            f'DELETE FROM "{join_table}" WHERE "WEG_ID" = ?', (weg_id,)
                        )
                        for pos, rid in enumerate(desired_ids, start=1):
                            self.con.execute(
                                f'INSERT INTO "{join_table}" ("WEG_ID", "{fk_col}", "POSNR") VALUES (?, ?, ?)',
                                (weg_id, rid, pos),
                            )
        return changed

    def _merge_route_msl(
        self,
        weg_id: int,
        route_name: str,
        summit_name: str,
        msl: dict[str, Any],
        *,
        is_new: bool,
    ) -> None:
        if not is_new and self.mode == "add-only":
            self.counts["msl"]["skipped"] += 1
            return

        existing_rows: list[sqlite3.Row] = []
        if not is_new and weg_id > 0:
            existing_rows = self.con.execute(
                """
                SELECT ID, NSL, L, TZ, TK, TA, EINSTUFUNG,
                       GRDXUIAA, GRDXAUIAA, GRDAUIAA,
                       SICHERUNG, ABSTIEG, ZUSTIEG, EINSTIEG
                FROM MSL
                WHERE WEG_ID = ?
                ORDER BY ID ASC
                """,
                (weg_id,),
            ).fetchall()

        if len(existing_rows) > 1:
            self.warnings.append(
                f"Route {route_name!r} on summit {summit_name!r} has {len(existing_rows)} existing MSL rows; "
                "skipped MSL update to preserve manual conflict resolution."
            )
            self.counts["msl"]["skipped"] += 1
            return

        if len(existing_rows) == 0:
            if not self.dry_run:
                self.con.execute(
                    """
                    INSERT INTO MSL (
                        WEG_ID, NSL, L, TZ, TK, TA, EINSTUFUNG,
                        GRDXUIAA, GRDXAUIAA, GRDAUIAA,
                        SICHERUNG, ABSTIEG, ZUSTIEG, EINSTIEG
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        weg_id,
                        msl.get("pitches"),
                        msl.get("length_m"),
                        msl.get("approach_time"),
                        msl.get("climbing_time"),
                        msl.get("descent_time"),
                        msl.get("rating"),
                        msl.get("grade_uiaa"),
                        msl.get("grade_uiaa_obligatory"),
                        msl.get("aid_grade"),
                        msl.get("protection_notes"),
                        msl.get("descent_notes"),
                        msl.get("approach_notes"),
                        msl.get("start_notes"),
                    ),
                )
            self.counts["msl"]["added"] += 1
            return

        existing = existing_rows[0]
        incoming: dict[str, Any] = {
            "NSL": msl.get("pitches"),
            "L": msl.get("length_m"),
            "TZ": msl.get("approach_time"),
            "TK": msl.get("climbing_time"),
            "TA": msl.get("descent_time"),
            "EINSTUFUNG": msl.get("rating"),
            "GRDXUIAA": msl.get("grade_uiaa"),
            "GRDXAUIAA": msl.get("grade_uiaa_obligatory"),
            "GRDAUIAA": msl.get("aid_grade"),
        }
        for json_key, db_col in (
            ("protection_notes", "SICHERUNG"),
            ("descent_notes", "ABSTIEG"),
            ("approach_notes", "ZUSTIEG"),
            ("start_notes", "EINSTIEG"),
        ):
            if json_key in msl:
                incoming[db_col] = msl.get(json_key)

        updates = self._compute_updates(existing, incoming)
        if updates:
            self._apply_updates("MSL", int(existing["ID"]), updates)
            self.counts["msl"]["updated"] += 1
        else:
            self.counts["msl"]["skipped"] += 1


def preview_catalog_import(
    input_path: Path | str,
    db_path: Path | str,
    *,
    mode: str = "fill-missing",
    max_bytes: Optional[int] = None,
) -> dict[str, Any]:
    """Run a side-effect-free read-only dry-run preview of importing a catalog package."""
    if mode not in VALID_IMPORT_MODES:
        raise CatalogValidationError(
            f"Unsupported import mode: {mode!r} (expected one of {VALID_IMPORT_MODES})."
        )
    target = Path(db_path)
    _ensure_writable_target_db(target)
    data, meta = load_package(input_path, max_bytes=max_bytes)

    con = _open_readonly(target)
    con.row_factory = sqlite3.Row
    try:
        merger = _CatalogMerger(con, mode, dry_run=True)
        summary = merger.run(data)
    finally:
        con.close()

    return {
        "mode": mode,
        "package": {
            "format_version": meta["format_version"],
            "profile": meta["profile"],
            "input_format": meta["input_format"],
            "created_at": meta["created_at"],
            "source": meta["source"],
            "attribution": meta["attribution"],
            "counts": meta["counts"],
        },
        "entities": summary["entities"],
        "new_lookups": summary["new_lookups"],
        "warnings": summary["warnings"],
    }


def import_catalog(
    input_path: Path | str,
    db_path: Path | str,
    *,
    mode: str = "fill-missing",
    create_backup: bool = True,
    max_bytes: Optional[int] = None,
) -> dict[str, Any]:
    """Validate and transactionally merge a catalog package into db_path."""
    if mode not in VALID_IMPORT_MODES:
        raise CatalogValidationError(
            f"Unsupported import mode: {mode!r} (expected one of {VALID_IMPORT_MODES})."
        )
    target = Path(db_path)
    _ensure_writable_target_db(target)
    data, meta = load_package(input_path, max_bytes=max_bytes)

    # Validate fixed lookups before creating .previous or opening a write transaction.
    ro_con = _open_readonly(target)
    try:
        _ReferenceMaps(ro_con).validate_package_lookups(data)
    finally:
        ro_con.close()

    prev_path = previous_backup_path(target)
    previous_created = False
    if create_backup and target.is_file():
        atomic_sqlite_snapshot(target, prev_path)
        previous_created = True

    con = sqlite3.connect(target, isolation_level=None)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA busy_timeout = 5000")
        con.execute("PRAGMA foreign_keys = ON")
        con.execute("BEGIN IMMEDIATE")
        try:
            merger = _CatalogMerger(con, mode, dry_run=False)
            summary = merger.run(data)
            fk_violations = con.execute("PRAGMA foreign_key_check").fetchall()
            if fk_violations:
                raise CatalogValidationError(
                    f"Import produced foreign-key violations: {[tuple(r) for r in fk_violations[:5]]}"
                )
            con.execute("COMMIT")
        except Exception:
            if con.in_transaction:
                con.execute("ROLLBACK")
            raise
        con.execute("ANALYZE")
    finally:
        con.close()

    return {
        "imported": True,
        "mode": mode,
        "package": {
            "format_version": meta["format_version"],
            "profile": meta["profile"],
            "input_format": meta["input_format"],
            "created_at": meta["created_at"],
            "source": meta["source"],
            "attribution": meta["attribution"],
            "counts": meta["counts"],
        },
        "entities": summary["entities"],
        "new_lookups": summary["new_lookups"],
        "warnings": summary["warnings"],
        "previous_backup_created": previous_created,
        "previous_backup_filename": prev_path.name if previous_created else None,
    }


# ---------------------------------------------------------------------------
# Standalone CLI (export / validate / import)
# ---------------------------------------------------------------------------


def _format_summary_lines(title: str, result: dict[str, Any]) -> str:
    lines = [
        f"{title} (mode={result['mode']}, profile={result['package']['profile']})",
    ]
    for bucket in _ENTITY_BUCKETS:
        c = result["entities"][bucket]
        if c["added"] or c["updated"] or c["skipped"]:
            lines.append(
                f"  {bucket:14s}: +{c['added']} added, ~{c['updated']} updated, ={c['skipped']} skipped"
            )
    nl = result["new_lookups"]
    if any(nl.values()):
        lines.append(
            f"  new lookups   : countries=+{nl['countries']}, scales=+{nl['scales']}, rock_types=+{nl['rock_types']}"
        )
    if result.get("previous_backup_created"):
        lines.append(f"  previous DB   : {result['previous_backup_filename']}")
    for w in result.get("warnings", []):
        lines.append(f"  WARNING: {w}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="catalog_pkg.py",
        description=(
            "Tourenbuch light — Export, validate, and additively import versioned JSON "
            "catalog packages (.tblight.json / .tblight.zip)."
        ),
        epilog=(
            "Environment variables:\n"
            "  TB_DB_PATH           Default SQLite database path (default: ./TB6.sqlite)\n"
            "  TB_MAX_BACKUP_BYTES  Max package upload/extraction size in bytes (default: 268435456)"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # export
    p_export = subparsers.add_parser(
        "export",
        help="Export a sanitized catalog slice from SQLite into .tblight.json or .tblight.zip.",
        description=(
            "Export selected Region, Area (Gebiet), or Summit (Gipfel) slices into a "
            "PK-independent versioned JSON catalog package. Never exports personal tables, "
            "PRIVAT = 'T' rows (or their descendants), or internal GUIDs."
        ),
    )
    p_export.add_argument(
        "--db",
        type=Path,
        default=None,
        help="Source SQLite database path (defaults to TB_DB_PATH or ./TB6.sqlite).",
    )
    p_export.add_argument(
        "--output",
        "-o",
        type=Path,
        required=True,
        help="Destination .tblight.json or .tblight.zip file.",
    )
    p_export.add_argument(
        "--region",
        action="append",
        default=None,
        help="Region name to include (repeatable).",
    )
    p_export.add_argument(
        "--area",
        action="append",
        default=None,
        help="Area (Gebiet) name to include (repeatable).",
    )
    p_export.add_argument(
        "--summit",
        action="append",
        default=None,
        help="Summit (Gipfel) name to include (repeatable).",
    )
    p_export.add_argument(
        "--profile",
        choices=VALID_PROFILES,
        default="public",
        help="Sanitization profile: 'public' (default, factual only) or 'share' (includes non-private notes).",
    )
    p_export.add_argument(
        "--format",
        choices=("json", "zip"),
        default=None,
        help="Explicit output format (defaults to 'zip' for .zip filenames, else 'json').",
    )
    p_export.add_argument("--source", default=None, help="Optional source description.")
    p_export.add_argument("--attribution", default=None, help="Optional attribution/license text.")
    p_export.add_argument(
        "--no-timestamp",
        action="store_true",
        help="Omit created_at timestamp for deterministic output.",
    )
    p_export.add_argument(
        "--force",
        action="store_true",
        help="Overwrite output file if it already exists.",
    )

    # validate
    p_validate = subparsers.add_parser(
        "validate",
        help="Validate a .tblight.json or .tblight.zip catalog package against strict allowlists.",
        description="Verify package structure, SHA-256 checksums, field allowlists, and GPS coordinate ranges.",
    )
    p_validate.add_argument(
        "--input",
        "-i",
        type=Path,
        required=True,
        help="Path to .tblight.json or .tblight.zip package.",
    )
    p_validate.add_argument(
        "--profile",
        choices=VALID_PROFILES,
        default=None,
        help="Optionally enforce a specific sanitization profile (e.g. 'public').",
    )

    # import
    p_import = subparsers.add_parser(
        "import",
        help="Preview or additively merge a catalog package into a SQLite database.",
        description=(
            "Merge a .tblight.json or .tblight.zip catalog package into an existing "
            "TB6.sqlite without replacing personal ascents or overwriting local notes."
        ),
    )
    p_import.add_argument(
        "--db",
        type=Path,
        default=None,
        help="Target SQLite database path (defaults to TB_DB_PATH or ./TB6.sqlite).",
    )
    p_import.add_argument(
        "--input",
        "-i",
        type=Path,
        required=True,
        help="Path to .tblight.json or .tblight.zip package.",
    )
    p_import.add_argument(
        "--mode",
        choices=VALID_IMPORT_MODES,
        default="fill-missing",
        help="Conflict policy: 'add-only', 'fill-missing' (default), or 'update-metadata'.",
    )
    p_import.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview counts and warnings without modifying the database.",
    )
    p_import.add_argument(
        "--no-backup",
        action="store_true",
        help="Skip creating the rolling <db>.previous snapshot before applying.",
    )
    p_import.add_argument(
        "--yes",
        "-y",
        action="store_true",
        help="Confirm non-interactive import without prompting.",
    )

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "export":
            db_path = args.db if args.db is not None else default_db_path()
            info = export_catalog(
                db_path,
                args.output,
                regions=args.region,
                areas=args.area,
                summits=args.summit,
                profile=args.profile,
                fmt=args.format,
                force=args.force,
                source=args.source,
                attribution=args.attribution,
                include_timestamp=not args.no_timestamp,
            )
            print(
                f"Exported {info['format']} catalog ({info['profile']}) to {info['output_path']} "
                f"({info['counts']['regions']} regions, {info['counts']['areas']} areas, "
                f"{info['counts']['summits']} summits, {info['counts']['routes']} routes)"
            )
            for w in info.get("warnings", []):
                print(f"WARNING: {w}", file=sys.stderr)
            return 0

        if args.command == "validate":
            _data, meta = load_package(args.input, expected_profile=args.profile)
            c = meta["counts"]
            print(
                f"Valid catalog package ({meta['input_format']}, v{meta['format_version']}, "
                f"profile={meta['profile']}): {c['regions']} regions, {c['areas']} areas, "
                f"{c['summits']} summits, {c['routes']} routes, {c['msl']} msl"
            )
            return 0

        if args.command == "import":
            db_path = args.db if args.db is not None else default_db_path()
            if args.dry_run:
                preview = preview_catalog_import(args.input, db_path, mode=args.mode)
                print(_format_summary_lines("Dry-run catalog import preview", preview))
                return 0

            if not args.yes:
                if not sys.stdin.isatty():
                    print(
                        "Error: Non-interactive import requires --yes (or use --dry-run to preview).",
                        file=sys.stderr,
                    )
                    return 2
                preview = preview_catalog_import(args.input, db_path, mode=args.mode)
                print(_format_summary_lines("Catalog import preview", preview))
                reply = input(f"Apply catalog import to {db_path}? [y/N]: ").strip().lower()
                if reply not in ("y", "yes"):
                    print("Aborted.")
                    return 1

            result = import_catalog(
                args.input,
                db_path,
                mode=args.mode,
                create_backup=not args.no_backup,
            )
            print(_format_summary_lines("Catalog import applied", result))
            return 0

        return 2
    except (
        FileNotFoundError,
        FileExistsError,
        CatalogValidationError,
        CatalogSchemaError,
        ValueError,
    ) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())


