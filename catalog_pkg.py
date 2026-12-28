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
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Optional

from backup_db import (
    APP_IDENTIFIER,
    MAX_MANIFEST_BYTES,
    STREAM_CHUNK_SIZE,
    _is_safe_zip_member,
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
