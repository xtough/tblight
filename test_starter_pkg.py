"""Unit tests for starter_pkg.py (Brutscher DB fetch/cache/decode, matching, build, verify)."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

import catalog_pkg
import init_db
import starter_pkg as sp


def _json_bytes(obj: object) -> bytes:
    return json.dumps(obj, ensure_ascii=False).encode("utf-8")


# ---------------------------------------------------------------------------
# Task 2.1: Sector-batched Brutscher DB HTTP client & cache
# ---------------------------------------------------------------------------


def test_build_bdb_url_uses_iso_8859_1_encoding_and_rejects_disallowed_endpoints() -> None:
    url_at = sp.build_bdb_url("jsongebiet.php", {"land": "Österreich"}, app_id="tblight")
    assert url_at == (
        "http://db-sandsteinklettern.gipfelbuch.de/jsongebiet.php?app=tblight&land=%D6sterreich"
    )

    url_cz = sp.build_bdb_url(
        "jsongebiet.php", {"land": "Tschechische Republik"}, app_id="my_app"
    )
    assert url_cz == (
        "http://db-sandsteinklettern.gipfelbuch.de/jsongebiet.php"
        "?app=my_app&land=Tschechische%20Republik"
    )

    with pytest.raises(ValueError, match="Disallowed"):
        sp.build_bdb_url("jsonwege.php", {"sektorid": 1})
    with pytest.raises(ValueError, match="Disallowed"):
        sp.build_bdb_url("jsonkomment.php", {"sektorid": 1})


def test_fetch_region_cache_throttles_and_reuses_cache_with_zero_http_calls(
    tmp_path: Path,
) -> None:
    requested_urls: list[str] = []
    requested_user_agents: list[str] = []
    sleeps: list[float] = []

    fixtures: dict[str, bytes] = {
        "jsongebiet.php?app=custom_id&land=Deutschland": _json_bytes(
            [
                {"gebiet_ID": "18", "gebiet": "Zittauer_Gebirge"},
                {"gebiet_ID": "19", "gebiet": "Sächsische_Schweiz"},
            ]
        ),
        "jsonteilgebiet.php?app=custom_id&gebietid=19": _json_bytes(
            [
                {
                    "sektor_ID": "101",
                    "sektornr": "1",
                    "sektorname_d": "Rathen",
                    "sektorname_cz": "",
                },
                {
                    "sektor_ID": "102",
                    "sektornr": "2",
                    "sektorname_d": "Gebiet_der_Steine",
                    "sektorname_cz": "",
                },
            ]
        ),
        "jsongipfel.php?app=custom_id&sektorid=101": _json_bytes(
            [
                {
                    "gipfel_ID": "5001",
                    "gipfelnr": "1",
                    "gipfelname_d": "Talwächter",
                    "gipfelname_cz": "",
                    "typ": "G",
                    "status": "",
                    "ngrd": "50.9612",
                    "vgrd": "14.0721",
                },
                {
                    "gipfel_ID": "5002",
                    "gipfelnr": "2",
                    "gipfelname_d": "Parkplatz_Rathen",
                    "gipfelname_cz": "",
                    "typ": "P",
                    "status": "",
                    "ngrd": "50.9580",
                    "vgrd": "14.0790",
                },
            ]
        ),
        "jsongipfel.php?app=custom_id&sektorid=102": b"null",
    }

    def fake_get(url: str, timeout: float, user_agent: str) -> bytes:
        requested_urls.append(url)
        requested_user_agents.append(user_agent)
        suffix = url.removeprefix("http://db-sandsteinklettern.gipfelbuch.de/")
        assert suffix in fixtures, f"Unexpected URL: {url}"
        return fixtures[suffix]

    cache_dir = tmp_path / "bdb_cache"
    res1 = sp.fetch_region_cache(
        sp.ELBSANDSTEIN_CONFIG,
        cache_dir=cache_dir,
        app_id="custom_id",
        delay=0.75,
        http_get=fake_get,
        sleep_fn=sleeps.append,
    )

    assert res1["http_requests"] == 4
    assert res1["cache_hits"] == 0
    assert res1["sectors"] == 2
    assert res1["climbing_summits"] == 1
    assert res1["filtered_non_climbing"] == 1
    # 4 requests -> 3 inter-request sleeps (never before first request)
    assert sleeps == [0.75, 0.75, 0.75]
    assert all("tourenbuch-light" in ua for ua in requested_user_agents)
    assert all("jsonwege.php" not in u and "jsonkomment.php" not in u for u in requested_urls)
    assert (cache_dir / "gebiete_Deutschland.json").is_file()
    assert (cache_dir / "teilgebiete_19.json").is_file()
    assert (cache_dir / "gipfel_101.json").is_file()
    assert (cache_dir / "gipfel_102.json").is_file()

    # Second run without --refresh must make zero HTTP requests and zero sleeps
    requested_urls.clear()
    sleeps.clear()
    res2 = sp.fetch_region_cache(
        sp.ELBSANDSTEIN_CONFIG,
        cache_dir=cache_dir,
        app_id="custom_id",
        delay=0.75,
        http_get=fake_get,
        sleep_fn=sleeps.append,
    )
    assert res2["http_requests"] == 0
    assert res2["cache_hits"] == 4
    assert requested_urls == []
    assert sleeps == []

    # Refresh re-fetches all 4 payloads
    res3 = sp.fetch_region_cache(
        sp.ELBSANDSTEIN_CONFIG,
        cache_dir=cache_dir,
        app_id="custom_id",
        delay=0.25,
        refresh=True,
        http_get=fake_get,
        sleep_fn=sleeps.append,
    )
    assert res3["http_requests"] == 4
    assert res3["cache_hits"] == 0
    assert sleeps == [0.25, 0.25, 0.25]


def test_fetch_does_not_poison_cache_on_invalid_json(tmp_path: Path) -> None:
    cache_dir = tmp_path / "bdb_cache"

    def bad_get(url: str, timeout: float, user_agent: str) -> bytes:
        return b"<html>500 Internal Server Error</html>"

    with pytest.raises(sp.BdbFetchError, match="Invalid JSON"):
        sp.fetch_region_cache(
            sp.ELBSANDSTEIN_CONFIG,
            cache_dir=cache_dir,
            delay=0,
            http_get=bad_get,
        )
    assert not (cache_dir / "gebiete_Deutschland.json").exists()


# ---------------------------------------------------------------------------
# Task 2.2: Brutscher DB payload decoding & climbing-object filtering
# ---------------------------------------------------------------------------


def test_decode_bdb_json_bytes_handles_null_and_encoding_quirks() -> None:
    assert sp.decode_bdb_json_bytes(b"null") == []
    assert sp.decode_bdb_json_bytes(b"  NULL \n") == []
    with pytest.raises(sp.BdbFetchError, match="Empty response"):
        sp.decode_bdb_json_bytes(b"")
    with pytest.raises(sp.BdbFetchError, match="Empty response"):
        sp.decode_bdb_json_bytes(b"   \n")

    # Numeric HTML entities, underscores, and legacy Czech \u008a/\u008e/\u009a/\u009e escapes
    raw = (
        '[{"gipfel_ID":"1","gipfelname_d":"Gro&#223;er_Wehlturm",'
        '"gipfelname_cz":"\\u008a\\u008e\\u009a\\u009e_V&#283;&#x017E;",'
        '"typ":"G","status":"","ngrd":"50.96","vgrd":"14.07"}]'
    ).encode("utf-8")
    rows = sp.decode_bdb_json_bytes(raw)
    summits, filtered = sp.parse_bdb_summits(rows, sektor_id=1)
    assert filtered == 0
    assert len(summits) == 1
    assert summits[0].name_d == "Großer Wehlturm"
    assert summits[0].name_cz == "ŠŽšž Věž"


def test_parse_bdb_summits_filters_out_non_climbing_pois() -> None:
    rows = [
        {"gipfel_ID": "1", "gipfelname_d": "Falkenstein", "gipfelname_cz": "", "typ": "G", "status": "", "ngrd": "50.9", "vgrd": "14.2"},
        {"gipfel_ID": "2", "gipfelname_d": "Massiv_X", "gipfelname_cz": "", "typ": "M", "status": "", "ngrd": "50.9", "vgrd": "14.2"},
        {"gipfel_ID": "3", "gipfelname_d": "Block_Y", "gipfelname_cz": "", "typ": "B", "status": "", "ngrd": "50.9", "vgrd": "14.2"},
        {"gipfel_ID": "4", "gipfelname_d": "Bruch_Z", "gipfelname_cz": "", "typ": "S", "status": "", "ngrd": "50.9", "vgrd": "14.2"},
        {"gipfel_ID": "5", "gipfelname_d": "Alpin_A", "gipfelname_cz": "", "typ": "A", "status": "", "ngrd": "50.9", "vgrd": "14.2"},
        {"gipfel_ID": "6", "gipfelname_d": "Hoehle_H", "gipfelname_cz": "", "typ": "H", "status": "", "ngrd": "50.9", "vgrd": "14.2"},
        {"gipfel_ID": "7", "gipfelname_d": "Nebengipfel_N", "gipfelname_cz": "", "typ": "N", "status": "", "ngrd": "50.9", "vgrd": "14.2"},
        # Non-climbing POIs that must be ignored even if sharing a summit name!
        {"gipfel_ID": "8", "gipfelname_d": "Falkenstein", "gipfelname_cz": "", "typ": "P", "status": "", "ngrd": "50.89", "vgrd": "14.19"},
        {"gipfel_ID": "9", "gipfelname_d": "Gasthof", "gipfelname_cz": "", "typ": "R", "status": "", "ngrd": "50.89", "vgrd": "14.19"},
        {"gipfel_ID": "10", "gipfelname_d": "Aussicht", "gipfelname_cz": "", "typ": "V", "status": "", "ngrd": "50.89", "vgrd": "14.19"},
        {"gipfel_ID": "11", "gipfelname_d": "Unknown", "gipfelname_cz": "", "typ": "", "status": "", "ngrd": "50.89", "vgrd": "14.19"},
    ]
    summits, filtered = sp.parse_bdb_summits(rows, sektor_id=42)
    assert filtered == 4
    assert [s.gipfel_id for s in summits] == [1, 2, 3, 4, 5, 6, 7]
    assert all(s.sektor_id == 42 for s in summits)


# ---------------------------------------------------------------------------
# Tasks 3.1, 3.2, 3.3: Matching, coordinate validation & coverage reporting
# ---------------------------------------------------------------------------


def _sample_package(summits_by_area: dict[str, list[dict[str, object]]]) -> dict[str, object]:
    areas = []
    for area_name, summits in summits_by_area.items():
        areas.append(
            {
                "name": area_name,
                "name2": None,
                "scale": "Sächsische Skala",
                "rock_type": "Sandstein",
                "quality": None,
                "summit_groups": [],
                "summits": summits,
            }
        )
    return {
        "format_version": 1,
        "app": "tourenbuch-light",
        "profile": "public",
        "created_at": None,
        "source": None,
        "attribution": None,
        "scope": None,
        "countries": [
            {
                "nkz": "D",
                "name": "Deutschland",
                "regions": [
                    {
                        "name": "Sächsische Schweiz",
                        "name2": None,
                        "areas": areas,
                    }
                ],
            }
        ],
    }


def _summit_dict(
    name: str,
    *,
    name2: str | None = None,
    gps_lat: float | None = None,
    gps_lon: float | None = None,
) -> dict[str, object]:
    return {
        "name": name,
        "name2": name2,
        "group": None,
        "type": "Gipfel",
        "status": None,
        "quality": None,
        "child_friendly": None,
        "height": None,
        "closure_from": None,
        "closure_to": None,
        "gps_lat": gps_lat,
        "gps_lon": gps_lon,
        "routes": [],
    }


def test_parse_and_validate_bdb_coords_handles_zero_swapped_and_bbox() -> None:
    bbox = sp.ELBSANDSTEIN_CONFIG.bbox

    # Valid Elbsandstein coords
    assert sp.parse_and_validate_bdb_coords("50.96188", "14.06443", bbox) == (
        "valid",
        50.96188,
        14.06443,
        None,
    )

    # Empty, unparseable, 0, and (0, 0) -> missing (never fabricated 0,0)
    for ngrd, vgrd in [
        ("", ""),
        (None, None),
        ("0", "0"),
        ("0.0", "0.0"),
        ("50.96", "0"),
        ("0", "14.06"),
        ("n/a", "14.06"),
    ]:
        stat, lat, lon, _ = sp.parse_and_validate_bdb_coords(ngrd, vgrd, bbox)
        assert stat == "missing"
        assert lat is None and lon is None

    # Swapped lat/lon
    stat, lat, lon, reason = sp.parse_and_validate_bdb_coords("14.06443", "50.96188", bbox)
    assert stat == "rejected"
    assert lat is None and lon is None
    assert reason == "swapped_lat_lon"

    # Out of region bounding box
    stat, lat, lon, reason = sp.parse_and_validate_bdb_coords("49.15", "7.80", bbox)
    assert stat == "rejected"
    assert reason == "outside_region_bbox"

    # Non-finite
    stat, lat, lon, reason = sp.parse_and_validate_bdb_coords("nan", "14.06", bbox)
    assert stat == "rejected"
    assert reason == "non_finite"

    # validate_coordinate_pair catches half-null and (0, 0)
    assert sp.validate_coordinate_pair(50.96, None, bbox) == (False, "half_populated_pair")
    assert sp.validate_coordinate_pair(0.0, 0.0, bbox) == (False, "zero_coordinate")


def test_enrich_package_matching_aliases_overrides_ambiguity_and_reporting(
    tmp_path: Path,
) -> None:
    sectors = [
        sp.BdbSector(sektor_id=10, region_id=19, name_d="Gebiet der Steine", name_cz=""),
        sp.BdbSector(sektor_id=11, region_id=19, name_d="Rathen", name_cz=""),
    ]
    summits_by_sector = {
        10: [
            # Exact match
            sp.BdbSummit(1001, 10, "Pfaffenstein", "", "G", "", "50.9001", "14.0825"),
            # Secondary normalized match (ß vs ss)
            sp.BdbSummit(1002, 10, "Grosser Bärenstein", "", "G", "", "50.9462", "14.0410"),
            # Zero coordinates -> missing
            sp.BdbSummit(1003, 10, "Ohne GPS Turm", "", "G", "", "0", "0"),
            # Swapped coordinates -> rejected
            sp.BdbSummit(1004, 10, "Verdrehter Turm", "", "G", "", "14.08", "50.90"),
        ],
        11: [
            # Preserved existing (with discrepancy > 200 m)
            sp.BdbSummit(2001, 11, "Querkopf", "", "G", "", "50.96800", "14.06443"),
            # Ambiguous duplicate climbing objects in same sector
            sp.BdbSummit(2002, 11, "Doppelgänger", "", "G", "", "50.9610", "14.0720"),
            sp.BdbSummit(2003, 11, "Doppelgänger", "", "M", "", "50.9615", "14.0725"),
            # Target for explicit reviewed override (spelling variant)
            sp.BdbSummit(2004, 11, "Alter Turm (neu)", "", "G", "", "50.9620", "14.0750"),
        ],
    }

    overrides_path = tmp_path / "overrides.json"
    overrides_path.write_text(
        json.dumps(
            {
                "overrides": [
                    {
                        "area": "Rathen",
                        "summit": "Alter Turm",
                        "bdb_gipfel_id": 2004,
                        "reason": "Reviewed rename in Brutscher DB",
                    }
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    overrides = sp.load_overrides(overrides_path)

    pkg = _sample_package(
        {
            "Steine": [
                _summit_dict("Pfaffenstein"),
                _summit_dict("Großer Bärenstein"),
                _summit_dict("Ohne GPS Turm"),
                _summit_dict("Verdrehter Turm"),
                _summit_dict("Unbekannter Fels"),
            ],
            "Rathen": [
                _summit_dict("Querkopf", gps_lat=50.96188, gps_lon=14.06443),
                _summit_dict("Doppelgänger"),
                _summit_dict("Alter Turm"),
            ],
        }
    )

    report = sp.enrich_package_coordinates(
        pkg,
        sp.ELBSANDSTEIN_CONFIG,
        sectors,
        summits_by_sector,
        overrides=overrides,
        overrides_label=overrides_path.name,
        filtered_non_climbing=5,
    )

    s = report["summary"]
    assert s["total_summits"] == 8
    assert s["matched"] == 3  # Pfaffenstein, Großer Bärenstein, Alter Turm (override)
    assert s["preserved_existing"] == 1  # Querkopf
    assert s["with_coordinates"] == 4
    assert s["missing"] == 2  # Ohne GPS Turm (0,0), Unbekannter Fels
    assert s["ambiguous"] == 1  # Doppelgänger
    assert s["rejected"] == 1  # Verdrehter Turm (swapped)
    assert s["unresolved_count"] == 2
    assert s["discrepancies"] == 1  # Querkopf delta > 200 m

    # Verify actual coordinates written to package_data
    areas = pkg["countries"][0]["regions"][0]["areas"]
    steine = {sm["name"]: sm for sm in areas[0]["summits"]}
    rathen = {sm["name"]: sm for sm in areas[1]["summits"]}

    assert steine["Pfaffenstein"]["gps_lat"] == pytest.approx(50.9001)
    assert steine["Pfaffenstein"]["gps_lon"] == pytest.approx(14.0825)
    assert steine["Großer Bärenstein"]["gps_lat"] == pytest.approx(50.9462)
    assert steine["Ohne GPS Turm"]["gps_lat"] is None
    assert steine["Verdrehter Turm"]["gps_lat"] is None
    assert steine["Unbekannter Fels"]["gps_lat"] is None

    # Querkopf preserved existing verified coords
    assert rathen["Querkopf"]["gps_lat"] == pytest.approx(50.96188)
    assert rathen["Querkopf"]["gps_lon"] == pytest.approx(14.06443)
    # Ambiguous left null
    assert rathen["Doppelgänger"]["gps_lat"] is None
    # Override applied
    assert rathen["Alter Turm"]["gps_lat"] == pytest.approx(50.9620)
    assert rathen["Alter Turm"]["gps_lon"] == pytest.approx(14.0750)

    md = sp.render_coverage_markdown(report)
    assert "Gebiet der Steine" in md
    assert "Ambiguous Matches" in md
    assert "Doppelgänger" in md
    assert "Rejected Coordinates" in md
    assert "swapped_lat_lon" in md
    assert "Discrepancies" in md


# ---------------------------------------------------------------------------
# Tasks 4.1 & 4.2: End-to-end build, coordinate overlay & verification gate
# ---------------------------------------------------------------------------


def _seed_personal_elbsandstein_db(db_path: Path) -> None:
    init_db.init_database(
        db_path,
        force=True,
        owner=("Max", "Mustermann", "Maxi"),
    )
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA foreign_keys = ON")
    try:
        land_id = con.execute("SELECT ID FROM LAND WHERE NKZ = 'D'").fetchone()[0]
        skala_id = con.execute("SELECT ID FROM SKALEN LIMIT 1").fetchone()[0]
        gestein_id = con.execute("SELECT ID FROM GESTEINE LIMIT 1").fetchone()[0]

        con.execute(
            "INSERT INTO REGIONEN (ID, REGION, LAND_ID, NOTIZ, POSNR, B) VALUES (1, 'Sächsische Schweiz', ?, 'Private region note', 1, 'F')",
            (land_id,),
        )
        con.execute(
            "INSERT INTO GEBIETE (ID, REGION_ID, GEBIET, SKALA, GESTEIN, NOTIZ, POSNR, B) VALUES (10, 1, 'Rathen', ?, ?, 'Area note', 1, 'F')",
            (skala_id, gestein_id),
        )
        con.execute(
            "INSERT INTO GEBIETE (ID, REGION_ID, GEBIET, SKALA, GESTEIN, NOTIZ, POSNR, B) VALUES (11, 1, 'Steine', ?, ?, NULL, 2, 'F')",
            (skala_id, gestein_id),
        )
        # Summits: Talwächter (null GPS), Querkopf (existing verified GPS), Secret Rock (PRIVAT='T'), Pfaffenstein (Steine)
        con.execute(
            "INSERT INTO GIPFEL (ID, GIP_GUID, GEBIET_ID, GIPFEL, NOTIZ, POSNR, TYP, PRIVAT, GPS_B, GPS_L) "
            "VALUES (100, 'guid-100', 10, 'Talwächter', 'My summit note', 1, 1, 'F', NULL, NULL)"
        )
        con.execute(
            "INSERT INTO GIPFEL (ID, GIP_GUID, GEBIET_ID, GIPFEL, NOTIZ, POSNR, TYP, PRIVAT, GPS_B, GPS_L) "
            "VALUES (101, 'guid-101', 10, 'Querkopf', NULL, 2, 1, 'F', 50.96188, 14.06443)"
        )
        con.execute(
            "INSERT INTO GIPFEL (ID, GIP_GUID, GEBIET_ID, GIPFEL, NOTIZ, POSNR, TYP, PRIVAT, GPS_B, GPS_L) "
            "VALUES (102, 'guid-102', 10, 'Geheimer Fels', 'Do not leak', 3, 1, 'T', 50.9600, 14.0700)"
        )
        con.execute(
            "INSERT INTO GIPFEL (ID, GIP_GUID, GEBIET_ID, GIPFEL, NOTIZ, POSNR, TYP, PRIVAT, GPS_B, GPS_L) "
            "VALUES (200, 'guid-200', 11, 'Pfaffenstein', NULL, 1, 1, 'F', NULL, NULL)"
        )
        # Routes (with guidebook/prose fields that public export must strip)
        con.execute(
            "INSERT INTO WEGE (ID, WEG_GUID, GIPFEL_ID, WEG, GRDX, GRDX_HEINI, BESCHREIBUNG, NOTIZ, TIPP, POSNR, PRIVAT) "
            "VALUES (1000, 'wguid-1000', 100, 'Alter Weg', 2, 2, 'Guidebook text', 'My route note', 'Bring friends', 1, 'F')"
        )
        con.execute(
            "INSERT INTO WEGE (ID, WEG_GUID, GIPFEL_ID, WEG, GRDX, POSNR, PRIVAT) "
            "VALUES (1001, 'wguid-1001', 102, 'Geheimer Weg', 2, 1, 'F')"
        )
        con.execute(
            "INSERT INTO WEGE (ID, WEG_GUID, GIPFEL_ID, WEG, GRDX, POSNR, PRIVAT) "
            "VALUES (2000, 'wguid-2000', 200, 'Südriss', 5, 1, 'F')"
        )
        # Personal ascent that must never appear in public starter package and must survive overlay import
        con.execute(
            "INSERT INTO BEGEHUNGEN (ID, WEG_ID, DATUM, NOTIZ, POSNR) VALUES (500, 1000, '2026-06-01', 'Great climb', 1)"
        )
        begart_id = con.execute("SELECT ID FROM BEGART LIMIT 1").fetchone()[0]
        con.execute(
            "INSERT INTO SEILSCHAFT (ID, BEGEHUNG_ID, PERSON_ID, ART, VERSUCH, V, POSNR) VALUES (600, 500, 1, ?, 'F', 'T', 1)",
            (begart_id,),
        )
        con.commit()
    finally:
        con.close()


def _write_fake_elbsandstein_cache(cache_dir: Path, *, include_ambiguity: bool = False) -> None:
    cache_dir.mkdir(parents=True, exist_ok=True)
    (cache_dir / "teilgebiete_19.json").write_bytes(
        _json_bytes(
            [
                {"sektor_ID": "101", "sektornr": "1", "sektorname_d": "Rathen", "sektorname_cz": ""},
                {"sektor_ID": "102", "sektornr": "2", "sektorname_d": "Gebiet_der_Steine", "sektorname_cz": ""},
            ]
        )
    )
    rathen_rows = [
        {
            "gipfel_ID": "5001",
            "gipfelnr": "1",
            "gipfelname_d": "Talwächter",
            "gipfelname_cz": "",
            "typ": "G",
            "status": "",
            "ngrd": "50.96120",
            "vgrd": "14.07210",
        },
        {
            "gipfel_ID": "5002",
            "gipfelnr": "2",
            "gipfelname_d": "Querkopf",
            "gipfelname_cz": "",
            "typ": "G",
            "status": "",
            "ngrd": "50.96190",
            "vgrd": "14.06445",
        },
        # Non-climbing POI sharing Talwächter's name — must be ignored!
        {
            "gipfel_ID": "5099",
            "gipfelnr": "99",
            "gipfelname_d": "Talwächter",
            "gipfelname_cz": "",
            "typ": "P",
            "status": "",
            "ngrd": "50.95000",
            "vgrd": "14.07000",
        },
    ]
    if include_ambiguity:
        rathen_rows.append(
            {
                "gipfel_ID": "5003",
                "gipfelnr": "3",
                "gipfelname_d": "Talwächter",
                "gipfelname_cz": "",
                "typ": "M",
                "status": "",
                "ngrd": "50.96150",
                "vgrd": "14.07250",
            }
        )
    (cache_dir / "gipfel_101.json").write_bytes(_json_bytes(rathen_rows))
    (cache_dir / "gipfel_102.json").write_bytes(
        _json_bytes(
            [
                {
                    "gipfel_ID": "6001",
                    "gipfelnr": "1",
                    "gipfelname_d": "Pfaffenstein",
                    "gipfelname_cz": "",
                    "typ": "G",
                    "status": "",
                    "ngrd": "50.90010",
                    "vgrd": "14.08250",
                }
            ]
        )
    )


def test_build_verify_and_overlay_backfill_end_to_end(tmp_path: Path) -> None:
    src_db = tmp_path / "personal.sqlite"
    cache_dir = tmp_path / "cache"
    out_dir = tmp_path / "out"
    overlay_path = out_dir / "saechsische-schweiz.coords-only.tblight.json"

    _seed_personal_elbsandstein_db(src_db)
    _write_fake_elbsandstein_cache(cache_dir)

    build_res = sp.build_starter_package(
        src_db,
        sp.ELBSANDSTEIN_CONFIG,
        cache_dir=cache_dir,
        out_dir=out_dir,
        coords_overlay_path=overlay_path,
        source_mode="json",
        force=True,
    )

    zip_path = Path(build_res["output_zip"])
    sha_path = Path(build_res["sha256_file"])
    assert zip_path.is_file()
    assert sha_path.is_file()
    assert Path(build_res["coverage_json"]).is_file()
    assert Path(build_res["coverage_md"]).is_file()
    assert overlay_path.is_file()

    # Private summit + its route were excluded; 3 public summits all have GPS (2 matched + 1 preserved)
    assert build_res["counts"]["summits"] == 3
    assert build_res["counts"]["routes"] == 2
    assert build_res["coverage"]["with_coordinates"] == 3
    assert build_res["coverage"]["coverage_pct"] == 100.0
    assert build_res["coverage"]["unresolved_count"] == 0

    # Verification gate passes against a fresh init_db.py canonical database
    verify_res = sp.verify_starter_package(
        zip_path, sp.ELBSANDSTEIN_CONFIG, min_coverage=95.0
    )
    assert verify_res["status"] == "ok"
    assert verify_res["sha256_sidecar_verified"] is True
    assert verify_res["summits_with_coordinates"] == 3
    assert "sandsteinklettern.de" in verify_res["attribution"]

    # Summit-only coordinate overlay backfills personal DB via fill-missing without touching notes/ascents
    imp = catalog_pkg.import_catalog(
        overlay_path, src_db, mode="fill-missing", create_backup=False
    )
    assert imp["entities"]["summits"]["updated"] == 2  # Talwächter + Pfaffenstein
    assert imp["entities"]["summits"]["skipped"] == 1  # Querkopf already had GPS
    assert imp["entities"]["routes"]["added"] == 0

    con = sqlite3.connect(src_db)
    try:
        rows = dict(
            con.execute(
                "SELECT GIPFEL, GPS_B FROM GIPFEL WHERE ID IN (100, 101, 200)"
            ).fetchall()
        )
        assert rows["Talwächter"] == pytest.approx(50.96120)
        assert rows["Querkopf"] == pytest.approx(50.96188)
        assert rows["Pfaffenstein"] == pytest.approx(50.90010)
        # Personal notes and ascents remain completely intact
        assert con.execute("SELECT NOTIZ FROM GIPFEL WHERE ID = 100").fetchone()[0] == "My summit note"
        assert con.execute("SELECT COUNT(*) FROM BEGEHUNGEN").fetchone()[0] == 1
    finally:
        con.close()


def test_build_blocks_on_unresolved_ambiguity_unless_allowed(tmp_path: Path) -> None:
    src_db = tmp_path / "personal.sqlite"
    cache_dir = tmp_path / "cache"
    out_dir = tmp_path / "out"

    _seed_personal_elbsandstein_db(src_db)
    _write_fake_elbsandstein_cache(cache_dir, include_ambiguity=True)

    with pytest.raises(sp.StarterGateError, match="unresolved"):
        sp.build_starter_package(
            src_db,
            sp.ELBSANDSTEIN_CONFIG,
            cache_dir=cache_dir,
            out_dir=out_dir,
            force=True,
            source_mode="json",
        )
    # Coverage report is still written so the maintainer can review the ambiguity
    assert (out_dir / "saechsische-schweiz.coverage.md").is_file()

    # Passing allow_unresolved=True succeeds
    res = sp.build_starter_package(
        src_db,
        sp.ELBSANDSTEIN_CONFIG,
        cache_dir=cache_dir,
        out_dir=out_dir,
        allow_unresolved=True,
        source_mode="json",
        force=True,
    )
    assert res["coverage"]["ambiguous"] == 1


def test_verify_blocks_tampered_checksum_bad_coords_and_share_profile(
    tmp_path: Path,
) -> None:
    src_db = tmp_path / "personal.sqlite"
    cache_dir = tmp_path / "cache"
    out_dir = tmp_path / "out"

    _seed_personal_elbsandstein_db(src_db)
    _write_fake_elbsandstein_cache(cache_dir)

    build_res = sp.build_starter_package(
        src_db,
        sp.ELBSANDSTEIN_CONFIG,
        cache_dir=cache_dir,
        out_dir=out_dir,
        force=True,
        source_mode="json",
    )
    zip_path = Path(build_res["output_zip"])
    sha_path = Path(build_res["sha256_file"])

    # 1. Tampered SHA-256 sidecar must fail
    sha_path.write_text("0" * 64 + f"  {zip_path.name}\n", encoding="utf-8")
    with pytest.raises(sp.StarterVerificationError, match="SHA-256 mismatch"):
        sp.verify_starter_package(zip_path, sp.ELBSANDSTEIN_CONFIG)
    sha_path.unlink()

    # 2. Package containing (0, 0) coordinates must fail
    bad_zero_pkg = _sample_package({"Rathen": [_summit_dict("BadZero", gps_lat=0.0, gps_lon=0.0)]})
    bad_zero_pkg["attribution"] = "sandsteinklettern.de"
    bad_zero_zip = tmp_path / "bad_zero.tblight.zip"
    catalog_pkg.write_package(bad_zero_pkg, bad_zero_zip, fmt="zip", force=True)
    with pytest.raises(sp.StarterVerificationError, match="zero_coordinate"):
        sp.verify_starter_package(bad_zero_zip, sp.ELBSANDSTEIN_CONFIG)

    # 3. Package with swapped/out-of-bbox coordinates must fail
    bad_bbox_pkg = _sample_package({"Rathen": [_summit_dict("Swapped", gps_lat=14.07, gps_lon=50.96)]})
    bad_bbox_pkg["attribution"] = "sandsteinklettern.de"
    bad_bbox_zip = tmp_path / "bad_bbox.tblight.zip"
    catalog_pkg.write_package(bad_bbox_pkg, bad_bbox_zip, fmt="zip", force=True)
    with pytest.raises(sp.StarterVerificationError, match="swapped_lat_lon"):
        sp.verify_starter_package(bad_bbox_zip, sp.ELBSANDSTEIN_CONFIG)

    # 4. Share-profile package leaking notes must fail strict public check
    share_pkg = _sample_package({"Rathen": [{**_summit_dict("WithNote", gps_lat=50.96, gps_lon=14.07), "notes": "Personal"}]})
    share_pkg["profile"] = "share"
    share_pkg["attribution"] = "sandsteinklettern.de"
    share_zip = tmp_path / "share.tblight.zip"
    catalog_pkg.write_package(share_pkg, share_zip, fmt="zip", force=True)
    with pytest.raises(sp.StarterVerificationError, match="validation failed"):
        sp.verify_starter_package(share_zip, sp.ELBSANDSTEIN_CONFIG)

    # 5. Missing attribution must fail
    no_attr_pkg = _sample_package({"Rathen": [_summit_dict("NoAttr", gps_lat=50.96, gps_lon=14.07)]})
    no_attr_zip = tmp_path / "no_attr.tblight.zip"
    catalog_pkg.write_package(no_attr_pkg, no_attr_zip, fmt="zip", force=True)
    with pytest.raises(sp.StarterVerificationError, match="sandsteinklettern.de"):
        sp.verify_starter_package(no_attr_zip, sp.ELBSANDSTEIN_CONFIG)


def test_klf_slice_enrichment_is_default_and_offline(tmp_path, monkeypatch):
    from test_bdb_klf import fixture_klf
    klf = fixture_klf(tmp_path / "source.klf")
    # Add the second area needed by the existing SQLite fixture.
    raw = klf.read_bytes().replace(b"$GIPFEL:", b"19\t103\tGebiet_der_Steine\t\t2\n$GIPFEL:")
    raw = raw.replace(b"$WEGE:", b"103\t7001\tPfaffenstein\t\t\tG\t50.9001\t14.0825\t1\n$WEGE:")
    klf.write_bytes(raw)
    db = tmp_path / "personal.sqlite"
    _seed_personal_elbsandstein_db(db)
    def no_network(*args, **kwargs):
        pytest.fail("Slice enrichment must remain offline")
    monkeypatch.setattr(sp.urllib.request, "urlopen", no_network)
    result = sp.build_starter_package(db, sp.ELBSANDSTEIN_CONFIG, klf=klf, out_dir=tmp_path / "out")
    assert result["coverage"]["with_coordinates"] == 3
    assert result["coverage"]["preserved_existing"] == 1
    assert sp.verify_starter_package(result["output_zip"], sp.ELBSANDSTEIN_CONFIG)["status"] == "ok"
    assert sp.main(["fetch", "--klf", str(klf)]) == 0


@pytest.mark.parametrize("region", ["19", "saechsische-schweiz", "174", "Cornwall"])
def test_direct_bdb_bundle_without_sqlite_is_deterministic(tmp_path, region):
    from test_bdb_klf import fixture_klf
    klf = fixture_klf(tmp_path / "source.klf")
    result = sp.build_bdb_starter_package(region, klf=klf, out_dir=tmp_path / "out")
    archive = Path(result["output_zip"])
    original = archive.read_bytes()
    again = sp.build_bdb_starter_package(region, klf=klf, out_dir=tmp_path / "out", force=True)
    assert archive.read_bytes() == original
    assert again["archive_sha256"] == result["archive_sha256"]
    assert result["coverage"]["with_coordinates"] == 1
    assert Path(result["coverage_json"]).is_file() and Path(result["coverage_md"]).is_file()
    package, _ = catalog_pkg.load_package(archive)
    assert package["profile"] == "share"
    route = package["countries"][0]["regions"][0]["areas"][0]["summits"][0]["routes"][0]
    assert route["key_bdb"] > 0
    if region in {"19", "saechsische-schweiz"}:
        assert route["description"] == "Public description"
        assert route["first_ascent_year"] == 1905
    assert "sandsteinklettern.de" in package["attribution"]
    assert not (tmp_path / "TB6.sqlite").exists()
    assert sp.verify_starter_package(archive)["status"] == "ok"


def test_direct_build_rejects_out_of_region_coordinates_and_missing_scope(tmp_path):
    from test_bdb_klf import fixture_klf
    klf = fixture_klf(tmp_path / "source.klf")
    klf.write_bytes(klf.read_bytes().replace(b"50.9612", b"49.9612"))
    with pytest.raises(sp.StarterGateError, match="Rejected"):
        sp.build_bdb_starter_package("19", klf=klf, out_dir=tmp_path / "out")
    assert not list((tmp_path / "out").glob("*.zip"))
    assert sp.build_bdb_starter_package("19", klf=klf, out_dir=tmp_path / "out", allow_unresolved=True)["coverage"]["rejected"] == 1
    assert sp.main(["build", "--from-bdb", "--region", "missing", "--klf", str(klf), "--out-dir", str(tmp_path / "missing")]) == 1


@pytest.mark.parametrize("entity,field", [("region", "notes"), ("area", "notes"), ("summit", "notes"),
                                           ("route", "notes"), ("route", "crux"), ("route", "tip"),
                                           ("route", "GRDX_HEINI"), ("route", "WEG_GUID"), ("route", "PRIVAT")])
def test_bdb_share_verifier_blocks_private_fields(tmp_path, entity, field):
    from test_bdb_klf import fixture_klf
    package = sp.bdb_klf.map_catalog(sp.bdb_klf.parse_klf(fixture_klf(tmp_path / "source.klf")), regions=["19"])
    region = package["countries"][0]["regions"][0]
    area = region["areas"][0]
    summit = area["summits"][0]
    target = {"region": region, "area": area, "summit": summit, "route": summit["routes"][0]}[entity]
    target[field] = "private"
    if field in {"GRDX_HEINI", "WEG_GUID", "PRIVAT"}:
        with pytest.raises(catalog_pkg.CatalogValidationError):
            catalog_pkg.write_package(package, tmp_path / "bad.zip", fmt="zip")
    else:
        archive = tmp_path / "private.zip"
        catalog_pkg.write_package(package, archive, fmt="zip")
        with pytest.raises(sp.StarterVerificationError, match="validation failed"):
            sp.verify_starter_package(archive)


def test_verifier_rejects_manifest_count_and_attribution_tampering(tmp_path):
    from test_bdb_klf import fixture_klf
    result = sp.build_bdb_starter_package("19", klf=fixture_klf(tmp_path / "source.klf"), out_dir=tmp_path / "out")
    archive = Path(result["output_zip"])
    for defect in ("attribution", "counts"):
        with sp.zipfile.ZipFile(archive) as original:
            contents = {n: original.read(n) for n in original.namelist()}
        manifest = json.loads(contents["manifest.json"])
        if defect == "attribution":
            manifest["attribution"] = "unknown"
        else:
            manifest["scope"]["counts"]["routes"] = 999
        contents["manifest.json"] = json.dumps(manifest).encode()
        bad = tmp_path / f"bad-{defect}.zip"
        with sp.zipfile.ZipFile(bad, "w") as modified:
            for name, raw in contents.items():
                modified.writestr(name, raw)
        with pytest.raises(sp.StarterVerificationError, match=defect):
            sp.verify_starter_package(bad)


@pytest.mark.parametrize("sql", [
    "UPDATE WEGE SET GRDXOU_HEINI=9", "UPDATE WEGE SET A_KKF='T'",
    "UPDATE WEGE SET WEG_GUID='private'", "UPDATE GIPFEL SET PRIVAT='T'",
    "UPDATE GEBIETE SET NOTIZ='private'", "INSERT INTO PERSONEN (ID, VORNAME) VALUES (1, 'Private')",
    "UPDATE GIPFEL SET GEBIET_ID=999",
])
def test_fresh_db_verifier_blocks_contaminated_import(tmp_path, monkeypatch, sql):
    from test_bdb_klf import fixture_klf
    result = sp.build_bdb_starter_package("19", klf=fixture_klf(tmp_path / "source.klf"), out_dir=tmp_path / "out")
    importer = catalog_pkg.import_catalog
    calls = 0
    def contaminated(package, db, **kwargs):
        nonlocal calls
        result = importer(package, db, **kwargs)
        calls += 1
        if calls == 2:
            con = sqlite3.connect(db)
            try:
                con.execute(sql)
                con.commit()
            finally:
                con.close()
        return result
    monkeypatch.setattr(catalog_pkg, "import_catalog", contaminated)
    with pytest.raises(sp.StarterVerificationError):
        sp.verify_starter_package(result["output_zip"])


