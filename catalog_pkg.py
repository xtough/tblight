"""
Tourenbuch light — Versioned JSON Catalog Package Format, Export & Additive Merge Engine.

Provides a PK-independent, human-readable hierarchical JSON package format
(.tblight.json and .tblight.zip with manifest.json + SHA-256 checksums),
strict allowlist validation, sanitized CLI export (public/share profiles),
and a transactional additive import/merge engine (add-only, fill-missing,
update-metadata) with automatic rolling .previous pre-import snapshots.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import sqlite3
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

