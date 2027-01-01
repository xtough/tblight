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


def _number(value: str | None) -> float | None:
    try:
        number = float(value or "")
        return number if math.isfinite(number) else None
    except ValueError:
        return None


def _order(row: dict[str, str], number: str, identifier: str) -> tuple[float, int]:
    value = _number(row.get(number))
    return (value if value is not None else math.inf, int(row[identifier]))


def _scope_key(value: str) -> str:
    return value.strip().casefold().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss").replace(" ", "-")


def select_rows(rows: list[dict[str, str]], selectors: list[str] | None,
                identifier: str, names: tuple[str, ...]) -> list[dict[str, str]]:
    if not selectors:
        return rows
    selected: dict[int, dict[str, str]] = {}
    for selector in selectors:
        hits = [r for r in rows if selector == r[identifier] or
                _scope_key(selector) in {_scope_key(r.get(n, "")) for n in names}]
        if not hits:
            raise BdbError(f"Requested scope {selector!r} is absent from local KLF. Run `bdb list` or refresh the full dump.")
        for row in hits:
            selected[int(row[identifier])] = row
    return list(selected.values())


def normalize_country(name: str) -> tuple[str, str]:
    aliases = {"slowakei": "Slowakische Republik", "grossbritannien": "Grossbritannien (UK)"}
    canonical = aliases.get(name.casefold(), name)
    seed = (ROOT / "schema" / "seed_reference.sql").read_text(encoding="utf-8")
    for code, label in re.findall(r'INSERT INTO "LAND"[^\n]+VALUES \(\d+, \'([^\']+)\', \'([^\']+)\'', seed):
        if canonical.casefold() == label.casefold():
            return code, label
    return ({"russland": "RUS"}.get(name.casefold(), name), name)


SAXON_GRADES = {label: index for index, label in enumerate(
    ["I", "II", "III", "IV", "V", "VI"] +
    [roman + suffix for roman in ("VII", "VIII", "IX", "X", "XI", "XII") for suffix in "abc"], 1)}
_GRADE_TOKEN = r"(?<![A-Za-z])(?:XII[abc]|XI[abc]|X[abc]|IX[abc]|VIII[abc]|VII[abc]|VI|IV|III|II|V|I)(?![A-Za-z])"


def parse_grades(raw: str, numeric: str = "", *, jump: bool = False) -> dict[str, Any]:
    result: dict[str, Any] = {"grade_original": raw.strip() or None}
    matches = list(re.finditer(_GRADE_TOKEN, raw))
    for match in matches:
        prefix = raw[:match.start()]
        code = SAXON_GRADES[match.group()]
        if re.search(r"\bRP\s*$", prefix, re.IGNORECASE):
            result["grade_rp"] = code
        elif prefix.count("(") > prefix.count(")"):
            result["grade_ou"] = code
        elif "grade" not in result:
            result["grade"] = code
    if "grade" not in result:
        if "grade_rp" in result:
            result["grade"] = result["grade_rp"]
        elif not matches:
            try:
                code = int(numeric)
                if 1 <= code <= 24:
                    result["grade"] = code
            except ValueError:
                pass
    jump_match = re.search(r"\bSprung\s*([1-4])\b|\(([1-4])\)", raw, re.IGNORECASE)
    if jump_match:
        result["grade_jump"] = int(next(g for g in jump_match.groups() if g))
    elif jump and raw.strip() in {"1", "2", "3", "4"}:
        result["grade_jump"] = int(raw.strip())
        result.pop("grade", None)
    return result


def _names(row: dict[str, str], primary: str, secondary: str) -> dict[str, Any]:
    name = row.get(primary) or row.get(secondary, "")
    return {"name": name, "name2": row.get(secondary) if row.get(secondary) != name else None}


def map_route(row: dict[str, str]) -> dict[str, Any]:
    date = row.get("ERSTBEGEHUNGSDATUM", "")
    year = re.search(r"(?<!\d)(?:18\d\d|19\d\d|20\d\d|2100)(?!\d)", date)
    leaders = ", ".join(v for v in (row.get("ERSTBEGEHERVORSTIEG"), row.get("ERSTBEGEHERNACHSTIEG")) if v)
    first_ascent = f"{leaders} ({date})" if leaders and date else leaders or date
    number = _number(row.get("WEGNR"))
    return {
        **_names(row, "WEGNAME_D", "WEGNAME_CZ"),
        "number": int(number) if number is not None and number.is_integer() else None,
        "type": "Kletterweg", "status": "Sperrung" if row.get("WEGSTATUS") in {"3", "5"} else "keine",
        "key_bdb": int(row["WEGID"]),
        **parse_grades(row.get("SCHWIERIGKEIT", ""), row.get("SCHWIERIGKEITSWERTUNG", ""),
                       jump="sprung" in (row.get("STICHWORTE", "") + row.get("WEGNAME_D", "")).casefold()),
        "first_ascent_year": int(year.group()) if year else None,
        "first_ascent_text": first_ascent or None,
        "description": row.get("WEGBESCHREIBUNG_D") or row.get("WEGBESCHREIBUNG_CZ") or None,
    }


def map_catalog(data: KlfData, *, regions: list[str] | None = None,
                sectors: list[str] | None = None, country: str | None = None) -> dict[str, Any]:
    region_rows = list(data.regions.values())
    if country:
        region_rows = [r for r in region_rows if country.casefold() in
                       {r["LAND"].casefold(), *(v.casefold() for v in normalize_country(r["LAND"]))}]
        if not region_rows:
            raise BdbError(f"Country {country!r} is absent from local KLF.")
    region_rows = select_rows(region_rows, regions, "GEBIETID", ("GEBIET",))
    region_ids = {int(r["GEBIETID"]) for r in region_rows}
    sector_rows = select_rows([s for s in data.sectors.values() if int(s["GEBIETID"]) in region_ids],
                              sectors, "SEKTORID", ("SEKTORNAME_D", "SEKTORNAME_CZ"))
    sectors_by_region: dict[int, list[dict[str, str]]] = {}
    for row in sector_rows:
        sectors_by_region.setdefault(int(row["GEBIETID"]), []).append(row)
    summits_by_sector: dict[int, list[dict[str, str]]] = {}
    for row in data.summits.values():
        summits_by_sector.setdefault(int(row["SEKTORID"]), []).append(row)
    countries: dict[tuple[str, str], dict[str, Any]] = {}
    for region in sorted(region_rows, key=lambda r: int(r["GEBIETID"])):
        rid = int(region["GEBIETID"])
        if sectors and rid not in sectors_by_region:
            continue
        code, label = normalize_country(region["LAND"])
        target = countries.setdefault((code, label), {"nkz": code, "name": label, "regions": []})
        areas = []
        for sector in sorted(sectors_by_region.get(rid, []), key=lambda r: _order(r, "SEKTORNR", "SEKTORID")):
            summits = []
            for row in sorted(summits_by_sector.get(int(sector["SEKTORID"]), []), key=lambda r: _order(r, "GIPFELNR", "GIPFELID")):
                lat, lon = _number(row.get("LAT")), _number(row.get("LONG"))
                if lat is None or lon is None or lat == 0 or lon == 0:
                    lat = lon = None
                elif not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    data.warnings.append({"section": "GIPFEL", "id": row["GIPFELID"], "reason": "out_of_wgs84_range"})
                    lat = lon = None
                summits.append({
                    **_names(row, "GIPFELNAME_D", "GIPFELNAME_CZ"), "type": CLIMBING_TYPES[row["TYP"]],
                    "status": {"Z": "zeitweilig", "T": "teilweise", "X": "Sperrung", "E": "Sperrung"}.get(row["STATUS"], "keine"),
                    "gps_lat": lat, "gps_lon": lon,
                    "routes": [map_route(r) for r in sorted(data.routes.get(int(row["GIPFELID"]), []), key=lambda r: _order(r, "WEGNR", "WEGID"))],
                })
            areas.append({**_names(sector, "SEKTORNAME_D", "SEKTORNAME_CZ"), "summit_groups": [], "summits": summits})
        target["regions"].append({"name": region["GEBIET"], "areas": areas})
    package = {
        "format_version": 1, "app": catalog_pkg.APP_IDENTIFIER, "profile": "share", "created_at": None,
        "source": SOURCE, "attribution": ATTRIBUTION, "countries": list(countries.values()),
        "scope": {"regions": [r["name"] for c in countries.values() for r in c["regions"]],
                  "areas": [a["name"] for c in countries.values() for r in c["regions"] for a in r["areas"]],
                  "summits": [], "counts": None},
    }
    package["scope"]["counts"] = catalog_pkg.validate_package_data(package)["counts"]
    return package


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Cache, inspect, export, or import Brutscher DB catalogs (sandsteinklettern.de).")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("fetch", "list", "export", "import"):
        child = sub.add_parser(name, help={"fetch": "Conditionally refresh the cached Format 2 dump.",
                                          "list": "List cached countries, regions, sectors and counts offline.",
                                          "export": "Export a selected catalog scope offline.",
                                          "import": "Additively merge a selected scope into SQLite offline."}[name])
        child.add_argument("--klf", type=Path, help="Local Format 2 file (no network except fetch).")
        child.add_argument("--cache-dir", type=Path, help="Override TB_BDB_CACHE_DIR / source or packaged user-data cache.")
        if name == "fetch":
            child.add_argument("--allow-partial", action="store_true", help="Allow replacing a full cache with a single-region dump.")
            child.add_argument("--timeout", type=float, default=60.0)
        else:
            child.add_argument("--region", action="append", help="Region name, slug, or numeric ID; repeatable.")
            child.add_argument("--sector", action="append", help="Sector name or numeric ID; repeatable.")
            child.add_argument("--country", help="Country name or canonical code.")
        if name == "export":
            child.add_argument("--output", type=Path, required=True, help="Destination .tblight.json or .tblight.zip.")
            child.add_argument("--force", action="store_true")
        if name == "import":
            child.add_argument("--db", type=Path, default=catalog_pkg.default_db_path())
            child.add_argument("--dry-run", action="store_true")
            child.add_argument("--mode", choices=catalog_pkg.VALID_IMPORT_MODES, default="fill-missing")
            child.add_argument("--yes", action="store_true", help="Confirm non-interactive import.")
            child.add_argument("--no-backup", action="store_true", help="Disable automatic <db>.previous snapshot.")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "fetch":
            result = fetch_klf(args.cache_dir, klf=args.klf, allow_partial=args.allow_partial, timeout=args.timeout)
        else:
            data = parse_klf(cache_path(args.cache_dir, args.klf))
            package = map_catalog(data, regions=args.region, sectors=args.sector, country=args.country)
            for warning in data.warnings:
                print(f"Warning: {json.dumps(warning, ensure_ascii=False)}", file=sys.stderr)
            if args.command == "list":
                result = []
                for country in package["countries"]:
                    for region in country["regions"]:
                        rid = next(k for k, r in data.regions.items() if r["GEBIET"] == region["name"] and normalize_country(r["LAND"])[0] == country["nkz"])
                        for area in region["areas"]:
                            sid = next(k for k, s in data.sectors.items() if int(s["GEBIETID"]) == rid and (s["SEKTORNAME_D"] or s["SEKTORNAME_CZ"]) == area["name"])
                            summits = area["summits"]
                            result.append({"country": country["name"], "country_code": country["nkz"],
                                           "region": region["name"], "region_id": rid, "sector": area["name"], "sector_id": sid,
                                           "summits": len(summits), "gps": sum(s["gps_lat"] is not None for s in summits),
                                           "routes": sum(len(s["routes"]) for s in summits)})
                        if not region["areas"]:
                            result.append({"country": country["name"], "region": region["name"], "region_id": rid,
                                           "summits": 0, "gps": 0, "routes": 0})
            elif args.command == "export":
                result = catalog_pkg.write_package(package, args.output, fmt="zip" if args.output.suffix == ".zip" else "json", force=args.force)
            else:
                with tempfile.TemporaryDirectory(prefix="tblight_bdb_import_") as directory:
                    temporary = Path(directory) / "catalog.tblight.json"
                    catalog_pkg.write_package(package, temporary, fmt="json")
                    result = catalog_pkg.preview_catalog_import(temporary, args.db, mode=args.mode)
                    if not args.dry_run:
                        if not args.yes:
                            if not sys.stdin.isatty():
                                raise BdbError("Non-interactive import requires --yes; use --dry-run to preview.")
                            print(catalog_pkg._format_summary_lines("Preview", result))
                            if input("Import catalog? [y/N] ").strip().casefold() not in {"y", "yes"}:
                                return 0
                        result = catalog_pkg.import_catalog(temporary, args.db, mode=args.mode, create_backup=not args.no_backup)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (ValueError, OSError, catalog_pkg.CatalogSchemaError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
