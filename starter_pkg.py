"""
Tourenbuch light — Maintainer Starter Catalog Package Builder & Coordinate Enrichment CLI.

Standalone, zero-extra-dependency maintainer tool (decoupled from app.py and Firebird
migration) that:
  1. Politely fetches and caches sector-level summit geolocations from Brutscher DB
     (http://db-sandsteinklettern.gipfelbuch.de/) using jsongebiet/jsonteilgebiet/jsongipfel.
  2. Exports a strict `public`-profile catalog slice via catalog_pkg.py, deterministically
     matches and validates WGS84 summit coordinates, emits per-area coverage/review reports,
     builds a deterministic .tblight.zip + .sha256 archive, and optionally writes a minimal
     summit-only .tblight.json coordinate overlay for local backfill.
  3. Verifies a built .tblight.zip end-to-end (SHA-256, public allowlist, coordinate
     plausibility, and clean import into a fresh init_db.py canonical SQLite database).
"""

from __future__ import annotations

import argparse
import html
import json
import math
import os
import re
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

ROOT = Path(__file__).parent
DEFAULT_CACHE_DIR = ROOT / "starter_build" / "cache" / "bdb"
DEFAULT_OUT_DIR = ROOT / "starter_build" / "out"

BDB_BASE_URL = "http://db-sandsteinklettern.gipfelbuch.de/"
DEFAULT_APP_ID = os.getenv("TB_BDB_APP_ID", "tblight")
DEFAULT_USER_AGENT = (
    "tourenbuch-light-starter-builder (+https://github.com/xtough/tblight)"
)
DEFAULT_DELAY_SECONDS = 1.0
DEFAULT_TIMEOUT_SECONDS = 30.0
CLIMBING_OBJECT_TYPES = frozenset({"G", "M", "B", "S", "A", "H", "N"})
EXISTING_COORD_DISCREPANCY_METERS = 200.0
PERSONAL_TABLES = (
    "BEGEHUNGEN",
    "SEILSCHAFT",
    "PERSONEN",
    "NUTZER",
    "TAGESNOTIZ",
    "VTAG",
)


@dataclass(frozen=True)
class BoundingBox:
    min_lat: float
    max_lat: float
    min_lon: float
    max_lon: float

    def contains(self, lat: float, lon: float) -> bool:
        return (
            self.min_lat <= lat <= self.max_lat
            and self.min_lon <= lon <= self.max_lon
        )


@dataclass(frozen=True)
class RegionConfig:
    region_name: str
    slug: str
    aliases: tuple[str, ...]
    bdb_country: str
    bdb_region_name: str
    bdb_region_id: int
    area_aliases: dict[str, str]
    bbox: BoundingBox
    default_source: str
    default_attribution: str


ELBSANDSTEIN_CONFIG = RegionConfig(
    region_name="Sächsische Schweiz",
    slug="saechsische-schweiz",
    aliases=("sächsische schweiz", "saechsische schweiz", "saechsische-schweiz", "elbsandstein"),
    bdb_country="Deutschland",
    bdb_region_name="Sächsische Schweiz",
    bdb_region_id=19,
    area_aliases={
        "steine": "Gebiet der Steine",
    },
    bbox=BoundingBox(min_lat=50.75, max_lat=51.10, min_lon=13.85, max_lon=14.50),
    default_source="Curated Tourenbuch light starter catalog (Elbsandstein)",
    default_attribution="Summit geolocations: sandsteinklettern.de (Jörg Brutscher)",
)

REGION_CONFIGS: tuple[RegionConfig, ...] = (ELBSANDSTEIN_CONFIG,)


def get_region_config(region: str) -> RegionConfig:
    """Resolve a supported starter region configuration by name, slug, or alias."""
    key = region.strip().casefold()
    for cfg in REGION_CONFIGS:
        if key == cfg.region_name.casefold() or key == cfg.slug.casefold() or key in cfg.aliases:
            return cfg
    supported = ", ".join(cfg.region_name for cfg in REGION_CONFIGS)
    raise ValueError(f"Unsupported starter region {region!r}. Supported: {supported}.")


def _default_db_path() -> Path:
    env_path = os.getenv("TB_DB_PATH")
    if env_path:
        return Path(env_path)
    return ROOT / "TB6.sqlite"


# ---------------------------------------------------------------------------
# Brutscher DB Decoding, Filtering & Sector-Batched Cached Fetcher
# ---------------------------------------------------------------------------

_CZECH_LEGACY_CHAR_MAP = str.maketrans(
    {
        "\u008a": "\u0160",  # Š
        "\u008e": "\u017d",  # Ž
        "\u009a": "\u0161",  # š
        "\u009e": "\u017e",  # ž
    }
)
_NUMERIC_ENTITY_DEC_RE = re.compile(r"&#([0-9]+);")
_NUMERIC_ENTITY_HEX_RE = re.compile(r"&#[xX]([0-9a-fA-F]+);")


@dataclass(frozen=True)
class BdbSector:
    sektor_id: int
    region_id: int
    name_d: str
    name_cz: str
    nr: Optional[float] = None


@dataclass(frozen=True)
class BdbSummit:
    gipfel_id: int
    sektor_id: int
    name_d: str
    name_cz: str
    typ: str
    status: str
    raw_ngrd: Any
    raw_vgrd: Any
    nr: Optional[float] = None


class BdbFetchError(RuntimeError):
    """Raised when a Brutscher DB HTTP request or cached payload cannot be loaded."""


def decode_bdb_text(value: Any, *, replace_underscores: bool = True) -> str:
    """Decode a Brutscher DB text field into clean UTF-8.

    Handles HTML numeric character entities (&#NNN; / &#xHHH;), legacy
    Windows-1250/CP1252 Czech escapes (\\u008a/\\u008e/\\u009a/\\u009e),
    and underscore-encoded spaces.
    """
    if value is None:
        return ""
    text = str(value)

    def _dec_repl(match: re.Match[str]) -> str:
        try:
            code = int(match.group(1))
            return chr(code) if 0 < code <= 0x10FFFF else "?"
        except (ValueError, OverflowError):
            return "?"

    def _hex_repl(match: re.Match[str]) -> str:
        try:
            code = int(match.group(1), 16)
            return chr(code) if 0 < code <= 0x10FFFF else "?"
        except (ValueError, OverflowError):
            return "?"

    text = _NUMERIC_ENTITY_DEC_RE.sub(_dec_repl, text)
    text = _NUMERIC_ENTITY_HEX_RE.sub(_hex_repl, text)
    text = html.unescape(text)
    text = text.translate(_CZECH_LEGACY_CHAR_MAP)
    if replace_underscores:
        text = text.replace("_", " ")
    return text.strip()


def decode_bdb_json_bytes(raw_bytes: bytes, source_label: str = "payload") -> list[dict[str, Any]]:
    """Decode raw Brutscher DB HTTP/cache bytes into a list of JSON objects."""
    try:
        raw_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raw_text = raw_bytes.decode("cp1252", errors="replace")

    stripped = raw_text.strip()
    if not stripped or stripped.casefold() == "null":
        return []

    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError as exc:
        raise BdbFetchError(
            f"Invalid JSON in Brutscher DB {source_label}: {exc}"
        ) from exc

    if parsed is None:
        return []
    if not isinstance(parsed, list):
        raise BdbFetchError(
            f"Expected JSON array or null in Brutscher DB {source_label}, got {type(parsed).__name__}."
        )
    out: list[dict[str, Any]] = []
    for idx, item in enumerate(parsed):
        if not isinstance(item, dict):
            raise BdbFetchError(
                f"Expected JSON object at {source_label}[{idx}], got {type(item).__name__}."
            )
        out.append(item)
    return out


def _safe_int(value: Any) -> Optional[int]:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(str(value).strip())
    except (ValueError, TypeError):
        return None


def _safe_float(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return float(text)
    except (ValueError, TypeError):
        return None


def parse_bdb_sectors(
    rows: list[dict[str, Any]], region_id: int
) -> list[BdbSector]:
    """Parse decoded jsonteilgebiet.php rows into BdbSector objects."""
    sectors: list[BdbSector] = []
    for row in rows:
        sektor_id = _safe_int(row.get("sektor_ID"))
        if sektor_id is None or sektor_id <= 0:
            continue
        sectors.append(
            BdbSector(
                sektor_id=sektor_id,
                region_id=region_id,
                name_d=decode_bdb_text(row.get("sektorname_d")),
                name_cz=decode_bdb_text(row.get("sektorname_cz")),
                nr=_safe_float(row.get("sektornr")),
            )
        )
    return sectors


def parse_bdb_summits(
    rows: list[dict[str, Any]], sektor_id: int
) -> tuple[list[BdbSummit], int]:
    """Parse decoded jsongipfel.php rows, keeping only climbing objects.

    Returns (climbing_summits, filtered_non_climbing_count).
    """
    summits: list[BdbSummit] = []
    filtered_non_climbing = 0
    for row in rows:
        raw_typ = decode_bdb_text(row.get("typ"), replace_underscores=False).upper()
        typ_char = raw_typ[:1] if raw_typ else ""
        if typ_char not in CLIMBING_OBJECT_TYPES:
            filtered_non_climbing += 1
            continue
        gipfel_id = _safe_int(row.get("gipfel_ID"))
        if gipfel_id is None or gipfel_id <= 0:
            continue
        raw_status = decode_bdb_text(row.get("status"), replace_underscores=False).upper()
        summits.append(
            BdbSummit(
                gipfel_id=gipfel_id,
                sektor_id=sektor_id,
                name_d=decode_bdb_text(row.get("gipfelname_d")),
                name_cz=decode_bdb_text(row.get("gipfelname_cz")),
                typ=typ_char,
                status=raw_status[:1] if raw_status else "",
                raw_ngrd=row.get("ngrd"),
                raw_vgrd=row.get("vgrd"),
                nr=_safe_float(row.get("gipfelnr")),
            )
        )
    return summits, filtered_non_climbing


def build_bdb_url(
    endpoint: str,
    params: dict[str, Any],
    *,
    app_id: str = DEFAULT_APP_ID,
    base_url: str = BDB_BASE_URL,
) -> str:
    """Build a Brutscher DB JSON endpoint URL with ISO-8859-1 query encoding."""
    allowed_endpoints = frozenset(
        {"jsongebiet.php", "jsonteilgebiet.php", "jsongipfel.php"}
    )
    if endpoint not in allowed_endpoints:
        raise ValueError(
            f"Disallowed Brutscher DB endpoint {endpoint!r}. Allowed: {sorted(allowed_endpoints)}."
        )
    query_parts = [
        f"app={urllib.parse.quote(str(app_id), encoding='iso-8859-1', safe='')}"
    ]
    for key, val in params.items():
        encoded = urllib.parse.quote(str(val), encoding="iso-8859-1", safe="")
        query_parts.append(f"{key}={encoded}")
    return f"{base_url.rstrip('/')}/{endpoint}?{'&'.join(query_parts)}"


def _default_http_get(url: str, timeout: float, user_agent: str) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": user_agent,
            "Accept": "application/json, text/plain;q=0.9, */*;q=0.5",
        },
        method="GET",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        status = getattr(resp, "status", 200)
        if status != 200:
            raise BdbFetchError(f"HTTP {status} fetching {url}")
        return resp.read()


def _atomic_write_bytes(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent)
    )
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        tmp_path.write_bytes(data)
        tmp_path.replace(target)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise


def _country_cache_filename(country: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9_-]+", "_", country.strip()).strip("_") or "country"
    return f"gebiete_{safe}.json"


def fetch_region_cache(
    cfg: RegionConfig,
    cache_dir: Path | str = DEFAULT_CACHE_DIR,
    *,
    app_id: str = DEFAULT_APP_ID,
    delay: float = DEFAULT_DELAY_SECONDS,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
    refresh: bool = False,
    http_get: Optional[Callable[[str, float, str], bytes]] = None,
    sleep_fn: Optional[Callable[[float], None]] = None,
    user_agent: str = DEFAULT_USER_AGENT,
) -> dict[str, Any]:
    """Fetch and cache country regions, region sectors, and sector summits for cfg.

    Never fetches routes (jsonwege.php) or comments (jsonkomment.php).
    When cache files already exist and refresh=False, makes zero HTTP requests.
    """
    cache_root = Path(cache_dir)
    cache_root.mkdir(parents=True, exist_ok=True)
    getter = http_get or _default_http_get
    sleeper = sleep_fn or time.sleep

    http_requests = 0
    cache_hits = 0

    def _get_or_cache(cache_file: Path, endpoint: str, params: dict[str, Any]) -> list[dict[str, Any]]:
        nonlocal http_requests, cache_hits
        if cache_file.is_file() and not refresh:
            cache_hits += 1
            return decode_bdb_json_bytes(cache_file.read_bytes(), cache_file.name)

        if http_requests > 0 and delay > 0:
            sleeper(delay)
        url = build_bdb_url(endpoint, params, app_id=app_id)
        raw_bytes = getter(url, timeout, user_agent)
        http_requests += 1
        rows = decode_bdb_json_bytes(raw_bytes, url)
        _atomic_write_bytes(cache_file, raw_bytes)
        return rows

    # 1. Country -> regions list (validates gebietid)
    regions_rows = _get_or_cache(
        cache_root / _country_cache_filename(cfg.bdb_country),
        "jsongebiet.php",
        {"land": cfg.bdb_country},
    )
    resolved_region_id: Optional[int] = None
    target_norm = cfg.bdb_region_name.strip().casefold()
    for row in regions_rows:
        rid = _safe_int(row.get("gebiet_ID"))
        rname = decode_bdb_text(row.get("gebiet")).casefold()
        if rid == cfg.bdb_region_id or (rid is not None and rname == target_norm):
            resolved_region_id = rid
            break
    if resolved_region_id is None:
        raise BdbFetchError(
            f"Region {cfg.bdb_region_name!r} (expected gebiet_ID={cfg.bdb_region_id}) "
            f"not found in jsongebiet.php for country {cfg.bdb_country!r}."
        )

    # 2. Region -> sectors list
    sectors_rows = _get_or_cache(
        cache_root / f"teilgebiete_{resolved_region_id}.json",
        "jsonteilgebiet.php",
        {"gebietid": resolved_region_id},
    )
    sectors = parse_bdb_sectors(sectors_rows, resolved_region_id)
    if not sectors:
        raise BdbFetchError(
            f"No sectors returned by jsonteilgebiet.php for gebietid={resolved_region_id}."
        )

    # 3. Sector -> summits list (1 GET per sector)
    total_climbing_summits = 0
    total_non_climbing = 0
    for sector in sectors:
        summit_rows = _get_or_cache(
            cache_root / f"gipfel_{sector.sektor_id}.json",
            "jsongipfel.php",
            {"sektorid": sector.sektor_id},
        )
        climbing, non_climbing = parse_bdb_summits(summit_rows, sector.sektor_id)
        total_climbing_summits += len(climbing)
        total_non_climbing += non_climbing

    return {
        "region": cfg.region_name,
        "bdb_region_id": resolved_region_id,
        "cache_dir": str(cache_root),
        "sectors": len(sectors),
        "climbing_summits": total_climbing_summits,
        "filtered_non_climbing": total_non_climbing,
        "http_requests": http_requests,
        "cache_hits": cache_hits,
    }


def load_region_cache(
    cfg: RegionConfig,
    cache_dir: Path | str = DEFAULT_CACHE_DIR,
) -> tuple[list[BdbSector], dict[int, list[BdbSummit]], int]:
    """Load cached Brutscher DB sectors and filtered climbing summits strictly offline."""
    cache_root = Path(cache_dir)
    sectors_file = cache_root / f"teilgebiete_{cfg.bdb_region_id}.json"
    if not sectors_file.is_file():
        raise BdbFetchError(
            f"Cached sector list not found: {sectors_file}. "
            f"Run `python starter_pkg.py fetch --region \"{cfg.region_name}\"` first."
        )
    sectors = parse_bdb_sectors(
        decode_bdb_json_bytes(sectors_file.read_bytes(), sectors_file.name),
        cfg.bdb_region_id,
    )
    summits_by_sector: dict[int, list[BdbSummit]] = {}
    total_non_climbing = 0
    for sector in sectors:
        sfile = cache_root / f"gipfel_{sector.sektor_id}.json"
        if not sfile.is_file():
            raise BdbFetchError(
                f"Cached summit file missing for sector {sector.name_d!r} (ID={sector.sektor_id}): {sfile}. "
                f"Run `python starter_pkg.py fetch --region \"{cfg.region_name}\"` first."
            )
        climbing, non_climbing = parse_bdb_summits(
            decode_bdb_json_bytes(sfile.read_bytes(), sfile.name),
            sector.sektor_id,
        )
        summits_by_sector[sector.sektor_id] = climbing
        total_non_climbing += non_climbing
    return sectors, summits_by_sector, total_non_climbing


# ---------------------------------------------------------------------------
# Deterministic Matching, Coordinate Validation & Coverage Reporting
# ---------------------------------------------------------------------------

_DASH_RE = re.compile(r"[-–—]+")
_APOSTROPHE_RE = re.compile(r"['’`]+")
_PAREN_SPACE_RE = re.compile(r"\s*([()])\s*")


def normalize_exact(value: Optional[str]) -> str:
    if not value:
        return ""
    return " ".join(value.strip().split()).casefold()


def normalize_secondary(value: Optional[str]) -> str:
    text = normalize_exact(value)
    if not text:
        return ""
    text = text.replace("ß", "ss")
    text = _DASH_RE.sub(" ", text)
    text = _APOSTROPHE_RE.sub("", text)
    text = _PAREN_SPACE_RE.sub(r" \1 ", text)
    return " ".join(text.split())


def haversine_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute approximate great-circle distance in meters between two WGS84 points."""
    r = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2.0) ** 2
    )
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _try_parse_coord(raw: Any) -> tuple[str, Optional[float]]:
    """Return ('empty', None), ('unparseable', None), or ('number', float)."""
    if raw is None or isinstance(raw, bool):
        return ("empty", None)
    if isinstance(raw, (int, float)):
        return ("number", float(raw))
    text = str(raw).strip()
    if not text:
        return ("empty", None)
    try:
        return ("number", float(text))
    except ValueError:
        return ("unparseable", None)


def validate_coordinate_pair(
    lat: Any, lon: Any, bbox: BoundingBox
) -> tuple[bool, Optional[str]]:
    """Validate an already-parsed coordinate pair (or null/null) against WGS84 + bbox."""
    if lat is None and lon is None:
        return True, None
    if (lat is None) != (lon is None):
        return False, "half_populated_pair"
    if isinstance(lat, bool) or isinstance(lon, bool):
        return False, "non_numeric"
    if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
        return False, "non_numeric"
    lat_f = float(lat)
    lon_f = float(lon)
    if not (math.isfinite(lat_f) and math.isfinite(lon_f)):
        return False, "non_finite"
    if lat_f == 0.0 and lon_f == 0.0:
        return False, "zero_coordinate"
    if lat_f < -90.0 or lat_f > 90.0 or lon_f < -180.0 or lon_f > 180.0:
        return False, "out_of_wgs84_range"
    if not bbox.contains(lat_f, lon_f):
        if bbox.contains(lon_f, lat_f):
            return False, "swapped_lat_lon"
        return False, "outside_region_bbox"
    return True, None


def parse_and_validate_bdb_coords(
    raw_ngrd: Any, raw_vgrd: Any, bbox: BoundingBox
) -> tuple[str, Optional[float], Optional[float], Optional[str]]:
    """Parse Brutscher DB ngrd (lat) / vgrd (lon) and validate against WGS84 + bbox.

    Returns (status, lat, lon, reason) where status is 'valid', 'missing', or 'rejected'.
    Missing, unparseable, 0, or (0, 0) source values map to ('missing', None, None, ...).
    """
    lat_kind, lat_val = _try_parse_coord(raw_ngrd)
    lon_kind, lon_val = _try_parse_coord(raw_vgrd)

    if lat_kind != "number" or lon_kind != "number":
        return ("missing", None, None, "missing_or_unparseable_in_bdb")
    assert lat_val is not None and lon_val is not None
    if not (math.isfinite(lat_val) and math.isfinite(lon_val)):
        return ("rejected", None, None, "non_finite")
    if lat_val == 0.0 or lon_val == 0.0:
        return ("missing", None, None, "zero_in_bdb")

    ok, reason = validate_coordinate_pair(lat_val, lon_val, bbox)
    if not ok:
        return ("rejected", None, None, reason)
    return ("valid", lat_val, lon_val, None)


@dataclass(frozen=True)
class SummitOverride:
    area: str
    summit: str
    reason: str
    bdb_gipfel_id: Optional[int] = None
    gps_lat: Optional[float] = None
    gps_lon: Optional[float] = None
    skip: bool = False


def load_overrides(path: Optional[Path | str]) -> dict[tuple[str, str], SummitOverride]:
    """Load reviewed manual summit overrides from a JSON file."""
    if path is None:
        return {}
    file_path = Path(path)
    raw = json.loads(file_path.read_text(encoding="utf-8"))
    entries = raw.get("overrides") if isinstance(raw, dict) else raw
    if not isinstance(entries, list):
        raise ValueError(
            f"Overrides file {file_path} must contain a JSON list or {{\"overrides\": [...]}}."
        )
    result: dict[tuple[str, str], SummitOverride] = {}
    for idx, item in enumerate(entries):
        if not isinstance(item, dict):
            raise ValueError(f"Override entry [{idx}] in {file_path} must be an object.")
        area = str(item.get("area") or "").strip()
        summit = str(item.get("summit") or "").strip()
        reason = str(item.get("reason") or "").strip()
        if not area or not summit or not reason:
            raise ValueError(
                f"Override entry [{idx}] in {file_path} requires non-empty 'area', 'summit', and 'reason'."
            )
        has_id = item.get("bdb_gipfel_id") is not None
        has_coords = item.get("gps_lat") is not None or item.get("gps_lon") is not None
        is_skip = bool(item.get("skip", False))
        modes = int(has_id) + int(has_coords) + int(is_skip)
        if modes != 1:
            raise ValueError(
                f"Override entry [{idx}] ({area} / {summit}) must specify exactly one of "
                "'bdb_gipfel_id', ('gps_lat' + 'gps_lon'), or 'skip: true'."
            )
        bdb_id = _safe_int(item.get("bdb_gipfel_id")) if has_id else None
        if has_id and (bdb_id is None or bdb_id <= 0):
            raise ValueError(
                f"Override entry [{idx}] ({area} / {summit}) has invalid 'bdb_gipfel_id'."
            )
        gps_lat = item.get("gps_lat") if has_coords else None
        gps_lon = item.get("gps_lon") if has_coords else None
        if has_coords and (gps_lat is None or gps_lon is None):
            raise ValueError(
                f"Override entry [{idx}] ({area} / {summit}) must provide both 'gps_lat' and 'gps_lon'."
            )
        key = (normalize_exact(area), normalize_exact(summit))
        if key in result:
            raise ValueError(
                f"Duplicate override entry for ({area!r}, {summit!r}) in {file_path}."
            )
        result[key] = SummitOverride(
            area=area,
            summit=summit,
            reason=reason,
            bdb_gipfel_id=bdb_id,
            gps_lat=float(gps_lat) if gps_lat is not None else None,
            gps_lon=float(gps_lon) if gps_lon is not None else None,
            skip=is_skip,
        )
    return result


def resolve_sector_for_area(
    area_name: str, sectors: list[BdbSector], cfg: RegionConfig
) -> BdbSector:
    """Resolve a TB6 area name to a unique Brutscher DB sector using aliases + normalization."""
    norm_area = normalize_exact(area_name)
    aliased_name = cfg.area_aliases.get(norm_area, area_name)
    target_exact = normalize_exact(aliased_name)

    exact_hits = [
        s
        for s in sectors
        if target_exact in {normalize_exact(s.name_d), normalize_exact(s.name_cz)} - {""}
    ]
    if len(exact_hits) == 1:
        return exact_hits[0]
    if len(exact_hits) > 1:
        raise ValueError(
            f"Ambiguous Brutscher DB sector mapping for area {area_name!r}: "
            f"{[s.name_d for s in exact_hits]}."
        )

    target_sec = normalize_secondary(aliased_name)
    sec_hits = [
        s
        for s in sectors
        if target_sec in {normalize_secondary(s.name_d), normalize_secondary(s.name_cz)} - {""}
    ]
    if len(sec_hits) == 1:
        return sec_hits[0]
    if len(sec_hits) > 1:
        raise ValueError(
            f"Ambiguous normalized Brutscher DB sector mapping for area {area_name!r}: "
            f"{[s.name_d for s in sec_hits]}."
        )
    raise ValueError(
        f"No Brutscher DB sector found matching TB6 area {area_name!r} "
        f"(aliased as {aliased_name!r}) in region {cfg.region_name!r}."
    )


def _match_candidates_in_sector(
    summit_name: str,
    summit_name2: Optional[str],
    candidates: list[BdbSummit],
) -> tuple[str, list[BdbSummit]]:
    """Match a catalog summit against climbing candidates in one sector.

    Returns (method, matched_candidates) where method is 'exact', 'normalized', or 'none'.
    """
    query_exact = {normalize_exact(summit_name), normalize_exact(summit_name2)} - {""}
    exact_hits: list[BdbSummit] = []
    seen_ids: set[int] = set()
    for cand in candidates:
        cand_keys = {normalize_exact(cand.name_d), normalize_exact(cand.name_cz)} - {""}
        if query_exact & cand_keys and cand.gipfel_id not in seen_ids:
            exact_hits.append(cand)
            seen_ids.add(cand.gipfel_id)
    if exact_hits:
        return ("exact", exact_hits)

    query_sec = {normalize_secondary(summit_name), normalize_secondary(summit_name2)} - {""}
    sec_hits: list[BdbSummit] = []
    seen_ids.clear()
    for cand in candidates:
        cand_keys = {normalize_secondary(cand.name_d), normalize_secondary(cand.name_cz)} - {""}
        if query_sec & cand_keys and cand.gipfel_id not in seen_ids:
            sec_hits.append(cand)
            seen_ids.add(cand.gipfel_id)
    if sec_hits:
        return ("normalized", sec_hits)

    return ("none", [])


def enrich_package_coordinates(
    package_data: dict[str, Any],
    cfg: RegionConfig,
    sectors: list[BdbSector],
    summits_by_sector: dict[int, list[BdbSummit]],
    *,
    overrides: Optional[dict[tuple[str, str], SummitOverride]] = None,
    overrides_label: Optional[str] = None,
    overwrite_existing: bool = False,
    filtered_non_climbing: int = 0,
    attribution: Optional[str] = None,
) -> dict[str, Any]:
    """Enrich summit gps_lat/gps_lon on package_data in place and return a coverage report."""
    override_map = overrides or {}
    all_bdb_by_id: dict[int, BdbSummit] = {
        s.gipfel_id: s
        for slist in summits_by_sector.values()
        for s in slist
    }

    items: dict[str, list[dict[str, Any]]] = {
        "matched": [],
        "preserved_existing": [],
        "missing": [],
        "ambiguous": [],
        "rejected": [],
        "discrepancies": [],
    }
    area_reports: list[dict[str, Any]] = []
    total_summits = 0
    total_with_coords = 0

    for country in package_data.get("countries", []):
        for region in country.get("regions", []):
            if normalize_exact(region.get("name")) != normalize_exact(cfg.region_name):
                continue
            for area in region.get("areas", []):
                area_name = area["name"]
                sector = resolve_sector_for_area(area_name, sectors, cfg)
                candidates = summits_by_sector.get(sector.sektor_id, [])

                area_counts = {
                    "total_summits": 0,
                    "with_coordinates": 0,
                    "matched": 0,
                    "preserved_existing": 0,
                    "missing": 0,
                    "ambiguous": 0,
                    "rejected": 0,
                }

                for summit in area.get("summits", []):
                    area_counts["total_summits"] += 1
                    total_summits += 1
                    s_name = summit["name"]
                    s_name2 = summit.get("name2")
                    existing_lat = summit.get("gps_lat")
                    existing_lon = summit.get("gps_lon")
                    has_existing = existing_lat is not None or existing_lon is not None
                    existing_ok, _existing_reason = (
                        validate_coordinate_pair(existing_lat, existing_lon, cfg.bbox)
                        if has_existing
                        else (False, None)
                    )

                    # Resolve BDB / override candidate first (useful both for enrichment and discrepancy checks)
                    ov_key = (normalize_exact(area_name), normalize_exact(s_name))
                    ov = override_map.get(ov_key)

                    status: str
                    new_lat: Optional[float] = None
                    new_lon: Optional[float] = None
                    detail: dict[str, Any] = {
                        "area": area_name,
                        "summit": s_name,
                    }
                    if s_name2:
                        detail["name2"] = s_name2

                    if ov is not None:
                        detail["override_reason"] = ov.reason
                        if ov.skip:
                            status = "missing"
                            detail["reason"] = "override_skip"
                        elif ov.bdb_gipfel_id is not None:
                            cand = all_bdb_by_id.get(ov.bdb_gipfel_id)
                            if cand is None:
                                status = "rejected"
                                detail["reason"] = f"override_bdb_id_not_found:{ov.bdb_gipfel_id}"
                            else:
                                detail["bdb_gipfel_id"] = cand.gipfel_id
                                detail["bdb_name_d"] = cand.name_d
                                detail["match_method"] = "override_bdb_id"
                                c_stat, c_lat, c_lon, c_reason = parse_and_validate_bdb_coords(
                                    cand.raw_ngrd, cand.raw_vgrd, cfg.bbox
                                )
                                if c_stat == "valid":
                                    status = "matched"
                                    new_lat, new_lon = c_lat, c_lon
                                elif c_stat == "missing":
                                    status = "missing"
                                    detail["reason"] = c_reason
                                else:
                                    status = "rejected"
                                    detail["reason"] = c_reason
                                    detail["raw_ngrd"] = cand.raw_ngrd
                                    detail["raw_vgrd"] = cand.raw_vgrd
                        else:
                            ok, reason = validate_coordinate_pair(ov.gps_lat, ov.gps_lon, cfg.bbox)
                            detail["match_method"] = "override_coords"
                            if ok:
                                status = "matched"
                                new_lat, new_lon = ov.gps_lat, ov.gps_lon
                            else:
                                status = "rejected"
                                detail["reason"] = f"override_invalid_coords:{reason}"
                    else:
                        method, hits = _match_candidates_in_sector(s_name, s_name2, candidates)
                        if len(hits) == 0:
                            status = "missing"
                            detail["reason"] = "no_bdb_name_match"
                        elif len(hits) > 1:
                            status = "ambiguous"
                            detail["match_method"] = method
                            detail["candidates"] = [
                                {
                                    "bdb_gipfel_id": c.gipfel_id,
                                    "name_d": c.name_d,
                                    "name_cz": c.name_cz,
                                    "typ": c.typ,
                                    "raw_ngrd": c.raw_ngrd,
                                    "raw_vgrd": c.raw_vgrd,
                                }
                                for c in hits
                            ]
                        else:
                            cand = hits[0]
                            detail["bdb_gipfel_id"] = cand.gipfel_id
                            detail["bdb_name_d"] = cand.name_d
                            detail["match_method"] = method
                            c_stat, c_lat, c_lon, c_reason = parse_and_validate_bdb_coords(
                                cand.raw_ngrd, cand.raw_vgrd, cfg.bbox
                            )
                            if c_stat == "valid":
                                status = "matched"
                                new_lat, new_lon = c_lat, c_lon
                            elif c_stat == "missing":
                                status = "missing"
                                detail["reason"] = c_reason
                            else:
                                status = "rejected"
                                detail["reason"] = c_reason
                                detail["raw_ngrd"] = cand.raw_ngrd
                                detail["raw_vgrd"] = cand.raw_vgrd

                    # Preserve valid existing coordinates unless --overwrite-existing
                    if has_existing and existing_ok and not overwrite_existing:
                        ex_lat_f = float(existing_lat)
                        ex_lon_f = float(existing_lon)
                        summit["gps_lat"] = ex_lat_f
                        summit["gps_lon"] = ex_lon_f
                        area_counts["preserved_existing"] += 1
                        area_counts["with_coordinates"] += 1
                        total_with_coords += 1
                        pres_entry: dict[str, Any] = {
                            "area": area_name,
                            "summit": s_name,
                            "gps_lat": ex_lat_f,
                            "gps_lon": ex_lon_f,
                        }
                        if status == "matched" and new_lat is not None and new_lon is not None:
                            dist_m = round(
                                haversine_meters(ex_lat_f, ex_lon_f, new_lat, new_lon), 1
                            )
                            pres_entry["bdb_gipfel_id"] = detail.get("bdb_gipfel_id")
                            pres_entry["bdb_distance_m"] = dist_m
                            if dist_m > EXISTING_COORD_DISCREPANCY_METERS:
                                items["discrepancies"].append(
                                    {
                                        "area": area_name,
                                        "summit": s_name,
                                        "existing_lat": ex_lat_f,
                                        "existing_lon": ex_lon_f,
                                        "bdb_lat": new_lat,
                                        "bdb_lon": new_lon,
                                        "bdb_gipfel_id": detail.get("bdb_gipfel_id"),
                                        "distance_m": dist_m,
                                    }
                                )
                        items["preserved_existing"].append(pres_entry)
                        continue

                    if status == "matched":
                        summit["gps_lat"] = new_lat
                        summit["gps_lon"] = new_lon
                        detail["gps_lat"] = new_lat
                        detail["gps_lon"] = new_lon
                        area_counts["matched"] += 1
                        area_counts["with_coordinates"] += 1
                        total_with_coords += 1
                        items["matched"].append(detail)
                    else:
                        # Never fabricate coordinates or leave invalid existing coords in public output
                        summit["gps_lat"] = None
                        summit["gps_lon"] = None
                        area_counts[status] += 1
                        items[status].append(detail)

                pct = (
                    round((area_counts["with_coordinates"] * 100.0) / area_counts["total_summits"], 2)
                    if area_counts["total_summits"] > 0
                    else 0.0
                )
                area_reports.append(
                    {
                        "area": area_name,
                        "bdb_sector_id": sector.sektor_id,
                        "bdb_sector_name": sector.name_d,
                        **area_counts,
                        "coverage_pct": pct,
                    }
                )

    overall_pct = (
        round((total_with_coords * 100.0) / total_summits, 2)
        if total_summits > 0
        else 0.0
    )
    unresolved = len(items["ambiguous"]) + len(items["rejected"])

    return {
        "region": cfg.region_name,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "provenance": {
            "source_name": "Sandstein-Wegedatenbank (sandsteinklettern.de)",
            "source_url": BDB_BASE_URL,
            "bdb_country": cfg.bdb_country,
            "bdb_region_id": cfg.bdb_region_id,
            "attribution": attribution or cfg.default_attribution,
            "bbox": {
                "min_lat": cfg.bbox.min_lat,
                "max_lat": cfg.bbox.max_lat,
                "min_lon": cfg.bbox.min_lon,
                "max_lon": cfg.bbox.max_lon,
            },
            "overrides_file": overrides_label,
            "filtered_non_climbing_objects": filtered_non_climbing,
        },
        "summary": {
            "total_summits": total_summits,
            "with_coordinates": total_with_coords,
            "coverage_pct": overall_pct,
            "matched": len(items["matched"]),
            "preserved_existing": len(items["preserved_existing"]),
            "missing": len(items["missing"]),
            "ambiguous": len(items["ambiguous"]),
            "rejected": len(items["rejected"]),
            "discrepancies": len(items["discrepancies"]),
            "unresolved_count": unresolved,
        },
        "areas": area_reports,
        "items": items,
    }


def render_coverage_markdown(report: dict[str, Any]) -> str:
    """Render a human-readable Markdown coverage and review report."""
    s = report["summary"]
    prov = report["provenance"]
    lines = [
        f"# Coordinate Coverage Report: {report['region']}",
        "",
        f"- **Generated:** {report['generated_at']}",
        f"- **Source:** {prov['source_name']} (`{prov['source_url']}`, `gebietid={prov['bdb_region_id']}`)",
        f"- **Attribution:** {prov['attribution']}",
        f"- **Coverage:** **{s['with_coordinates']} / {s['total_summits']} ({s['coverage_pct']:.2f}%)**",
        (
            f"- **Breakdown:** matched={s['matched']}, preserved_existing={s['preserved_existing']}, "
            f"missing={s['missing']}, ambiguous={s['ambiguous']}, rejected={s['rejected']}, "
            f"discrepancies={s['discrepancies']}"
        ),
        f"- **Non-climbing BDB POIs ignored:** {prov['filtered_non_climbing_objects']}",
        "",
        "## Per-Area Coverage",
        "",
        "| Area (TB6) | BDB Sector | Total | With GPS | Coverage | Matched | Preserved | Missing | Ambiguous | Rejected |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for a in report["areas"]:
        lines.append(
            f"| {a['area']} | {a['bdb_sector_name']} (`{a['bdb_sector_id']}`) "
            f"| {a['total_summits']} | {a['with_coordinates']} | {a['coverage_pct']:.1f}% "
            f"| {a['matched']} | {a['preserved_existing']} | {a['missing']} "
            f"| {a['ambiguous']} | {a['rejected']} |"
        )

    items = report["items"]

    if items["ambiguous"]:
        lines.extend(["", "## Ambiguous Matches (Action Required)", ""])
        for entry in items["ambiguous"]:
            cands = ", ".join(
                f"{c['name_d']} (ID={c['bdb_gipfel_id']}, typ={c['typ']}, {c['raw_ngrd']}/{c['raw_vgrd']})"
                for c in entry["candidates"]
            )
            lines.append(f"- **{entry['area']} / {entry['summit']}** ({entry.get('match_method')}): {cands}")

    if items["rejected"]:
        lines.extend(["", "## Rejected Coordinates (Action Required)", ""])
        for entry in items["rejected"]:
            lines.append(
                f"- **{entry['area']} / {entry['summit']}**: `{entry.get('reason')}` "
                f"(BDB ID={entry.get('bdb_gipfel_id')}, raw={entry.get('raw_ngrd')}/{entry.get('raw_vgrd')})"
            )

    if items["discrepancies"]:
        lines.extend(["", "## Existing vs. BDB Discrepancies (>200 m)", ""])
        for entry in items["discrepancies"]:
            lines.append(
                f"- **{entry['area']} / {entry['summit']}**: existing=({entry['existing_lat']}, {entry['existing_lon']}) "
                f"vs BDB ID={entry['bdb_gipfel_id']} ({entry['bdb_lat']}, {entry['bdb_lon']}) -> **{entry['distance_m']} m**"
            )

    if items["missing"]:
        lines.extend(["", "## Missing Coordinates", ""])
        for entry in items["missing"]:
            extra = f", BDB ID={entry['bdb_gipfel_id']}" if entry.get("bdb_gipfel_id") else ""
            lines.append(f"- **{entry['area']} / {entry['summit']}**: `{entry.get('reason')}`{extra}")

    lines.append("")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="starter_pkg.py",
        description=(
            "Tourenbuch light maintainer CLI for fetching Brutscher DB summit coordinates, "
            "building geolocated public starter catalog packages (.tblight.zip), and running "
            "fresh-database release-readiness verification."
        ),
        epilog=(
            "Environment variables:\n"
            "  TB_DB_PATH      Default source SQLite path (defaults to ./TB6.sqlite)\n"
            "  TB_BDB_APP_ID   Default Brutscher DB app= identifier (defaults to 'tblight')"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_fetch = sub.add_parser(
        "fetch",
        help="Fetch and cache sector-level Brutscher DB summit JSON (politely throttled).",
        description=(
            "Fetch country regions (jsongebiet.php), region sectors (jsonteilgebiet.php), "
            "and sector summits (jsongipfel.php) into a local gitignored cache directory. "
            "Never fetches routes (jsonwege.php) or comments (jsonkomment.php)."
        ),
    )
    p_fetch.add_argument(
        "--region",
        default=ELBSANDSTEIN_CONFIG.region_name,
        help=f"Target starter region (default: {ELBSANDSTEIN_CONFIG.region_name!r}).",
    )
    p_fetch.add_argument(
        "--cache-dir",
        type=Path,
        default=DEFAULT_CACHE_DIR,
        help=f"Local cache directory (default: {DEFAULT_CACHE_DIR}).",
    )
    p_fetch.add_argument(
        "--app-id",
        default=DEFAULT_APP_ID,
        help=f"Polite Brutscher DB app= query identifier (default: {DEFAULT_APP_ID!r}).",
    )
    p_fetch.add_argument(
        "--delay",
        type=float,
        default=DEFAULT_DELAY_SECONDS,
        help=f"Delay in seconds between HTTP GET requests (default: {DEFAULT_DELAY_SECONDS}).",
    )
    p_fetch.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help=f"HTTP request timeout in seconds (default: {DEFAULT_TIMEOUT_SECONDS}).",
    )
    p_fetch.add_argument(
        "--refresh",
        action="store_true",
        help="Re-fetch payloads even when cache files already exist.",
    )

    p_build = sub.add_parser(
        "build",
        help="Export public starter slice, enrich coordinates from local cache, and build .tblight.zip.",
        description=(
            "Export a strict public-profile catalog slice from SQLite, match and validate "
            "summit WGS84 coordinates from cached Brutscher DB payloads, emit per-area "
            "coverage reports, and write a deterministic .tblight.zip + .sha256 archive."
        ),
    )
    p_build.add_argument(
        "--db",
        type=Path,
        default=_default_db_path(),
        help="Source SQLite database path (read-only; defaults to TB_DB_PATH or ./TB6.sqlite).",
    )
    p_build.add_argument(
        "--region",
        default=ELBSANDSTEIN_CONFIG.region_name,
        help=f"Target starter region (default: {ELBSANDSTEIN_CONFIG.region_name!r}).",
    )
    p_build.add_argument(
        "--cache-dir",
        type=Path,
        default=DEFAULT_CACHE_DIR,
        help=f"Local Brutscher DB cache directory (default: {DEFAULT_CACHE_DIR}).",
    )
    p_build.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help=f"Output directory for archive, checksum, and reports (default: {DEFAULT_OUT_DIR}).",
    )
    p_build.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional explicit path for the .tblight.zip output file.",
    )
    p_build.add_argument(
        "--overrides",
        type=Path,
        default=None,
        help="Optional JSON file with reviewed manual (area, summit) coordinate/ID overrides.",
    )
    p_build.add_argument(
        "--coords-overlay",
        type=Path,
        default=None,
        help="Optional path to write a summit-only .tblight.json coordinate patch for local backfill.",
    )
    p_build.add_argument(
        "--source",
        default=None,
        help="Override package header source metadata.",
    )
    p_build.add_argument(
        "--attribution",
        default=None,
        help="Override package header attribution metadata.",
    )
    p_build.add_argument(
        "--overwrite-existing",
        action="store_true",
        help="Overwrite non-null coordinates already present in source SQLite.",
    )
    p_build.add_argument(
        "--allow-unresolved",
        action="store_true",
        help="Exit 0 even when unresolved ambiguous or rejected summit matches remain.",
    )
    p_build.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing output archive/files.",
    )

    p_verify = sub.add_parser(
        "verify",
        help="Verify .tblight.zip privacy, coordinates, checksum, and clean fresh-DB import.",
        description=(
            "Run automated release-readiness checks on a built starter .tblight.zip: "
            "SHA-256 sidecar, strict public allowlist, coordinate plausibility, and "
            "end-to-end import into a fresh init_db.py canonical SQLite database."
        ),
    )
    p_verify.add_argument(
        "package",
        type=Path,
        help="Path to the .tblight.zip starter archive to verify.",
    )
    p_verify.add_argument(
        "--region",
        default=ELBSANDSTEIN_CONFIG.region_name,
        help=f"Expected starter region for bounding-box checks (default: {ELBSANDSTEIN_CONFIG.region_name!r}).",
    )
    p_verify.add_argument(
        "--sha256-file",
        type=Path,
        default=None,
        help="Optional explicit .sha256 checksum file (defaults to <package>.sha256 if present).",
    )
    p_verify.add_argument(
        "--min-coverage",
        type=float,
        default=None,
        help="Optional minimum percentage (0-100) of summits with valid coordinates.",
    )

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        cfg = get_region_config(args.region)
        if args.command == "fetch":
            result = fetch_region_cache(
                cfg,
                cache_dir=args.cache_dir,
                app_id=args.app_id,
                delay=args.delay,
                timeout=args.timeout,
                refresh=args.refresh,
            )
            print(json.dumps(result, indent=2, ensure_ascii=False))
            return 0
        raise NotImplementedError(f"Subcommand {args.command!r} is not yet implemented.")
    except (ValueError, BdbFetchError, FileNotFoundError, FileExistsError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
