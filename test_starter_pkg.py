"""Unit tests for starter_pkg.py (Brutscher DB fetch/cache/decode, matching, build, verify)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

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
    assert sp.decode_bdb_json_bytes(b"") == []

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

