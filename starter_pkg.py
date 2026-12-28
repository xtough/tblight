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
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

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
    raise NotImplementedError(f"Subcommand {args.command!r} is not yet implemented.")


if __name__ == "__main__":
    sys.exit(main())
