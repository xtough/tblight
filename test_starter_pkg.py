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
