"""Offline fixtures and end-to-end checks for the Brutscher DB connector."""

import io
import json
import sqlite3
import urllib.error
from pathlib import Path

import pytest

import bdb_klf as bdb
import init_db


def dump_bytes(regions=2):
    return ("$GEBIET:\nGEBIETID\tGEBIET\tLAND\n" +
            "".join(f"{n}\tRegion_{n}\tDeutschland\n" for n in range(1, regions + 1)) +
            "$TEILGEBIET:\nGEBIETID\tSEKTORID\tSEKTORNAME_D\n" +
            "$GIPFEL:\nSEKTORID\tGIPFELID\tGIPFELNAME_D\n" +
            "$WEGE:\nGIPFELID\tWEGID\tWEGNAME_D\n").encode("cp1252")


class Response(io.BytesIO):
    status = 200
    headers = {"ETag": '"v1"', "Last-Modified": "Fri, 01 Jan 2027 00:00:05 GMT"}


def test_fetch_conditional_304_and_partial_protection(tmp_path, monkeypatch):
    requests = []
    def get(request, timeout):
        requests.append(request)
        return Response(dump_bytes())
    monkeypatch.setattr(bdb.urllib.request, "urlopen", get)
    result = bdb.fetch_klf(tmp_path)
    target = Path(result["path"])
    assert result["counts"]["GEBIET"] == 2
    meta = json.loads(Path(f"{target}.meta.json").read_text())
    assert meta["region_count"] == 2 and meta["etag"] == '"v1"'
    original = target.read_bytes()
    modified = target.stat().st_mtime_ns
    def unchanged(request, timeout):
        assert request.get_header("If-none-match") == '"v1"'
        assert request.get_header("If-modified-since") == meta["last_modified"]
        raise urllib.error.HTTPError(bdb.KLF_URL, 304, "unchanged", {}, None)
    monkeypatch.setattr(bdb.urllib.request, "urlopen", unchanged)
    assert bdb.fetch_klf(tmp_path)["unchanged"]
    assert target.stat().st_mtime_ns == modified
    monkeypatch.setattr(bdb.urllib.request, "urlopen", lambda *a, **kw: Response(dump_bytes(1)))
    with pytest.raises(bdb.BdbError, match="Partial"):
        bdb.fetch_klf(tmp_path)
    assert target.read_bytes() == original
    assert json.loads(Path(f"{target}.meta.json").read_text()) == meta
    assert bdb.fetch_klf(tmp_path, allow_partial=True)["counts"]["GEBIET"] == 1
    assert not list(tmp_path.glob("*.tmp"))


def test_invalid_and_offline_fetch_preserve_cache(tmp_path, monkeypatch):
    target = tmp_path / "klefue.klf"
    target.write_bytes(dump_bytes())
    monkeypatch.setattr(bdb.urllib.request, "urlopen", lambda *a, **kw: Response(b"<html>error</html>"))
    with pytest.raises(bdb.BdbError, match="Structurally"):
        bdb.fetch_klf(tmp_path)
    def offline(*args, **kwargs):
        raise OSError("offline")
    monkeypatch.setattr(bdb.urllib.request, "urlopen", offline)
    with pytest.raises(bdb.BdbError, match="offline"):
        bdb.fetch_klf(tmp_path)
    assert target.read_bytes() == dump_bytes()


def test_cache_resolution(tmp_path, monkeypatch):
    monkeypatch.setenv("TB_BDB_CACHE_DIR", str(tmp_path))
    assert bdb.cache_path() == tmp_path / "klefue.klf"
    assert bdb.cache_path(klf=tmp_path / "local.klf") == tmp_path / "local.klf"
    monkeypatch.delenv("TB_BDB_CACHE_DIR")
    monkeypatch.setenv("TB_PACKAGED", "1")
    monkeypatch.setattr(bdb, "os_user_data_dir", lambda: tmp_path)
    assert bdb.cache_path() == tmp_path / "bdb_cache" / "klefue.klf"


def fixture_klf(path):
    """Small Format 2 source, including private sections that must never be read."""
    sections = {
        "GEBIET": [
            ["GEBIETID", "GEBIET", "LAND"],
            ["19", "Sächsische_Schweiz", "Deutschland"],
            ["174", "Cornwall", "Großbritannien"],
        ],
        "TEILGEBIET": [
            ["GEBIETID", "SEKTORID", "SEKTORNAME_D", "SEKTORNAME_CZ", "SEKTORNR"],
            ["19", "101", "Rathen", "", "1"],
            ["174", "102", "Coast", "", "1"],
        ],
        "GIPFEL": [
            ["SEKTORID", "GIPFELID", "GIPFELNAME_D", "GIPFELNAME_CZ", "STATUS", "TYP", "LAT", "LONG", "GIPFELNR"],
            ["101", "5001", "Talwächter", "", "Z", "G", "50.9612", "14.0721", "1"],
            ["101", "5002", "Parkplatz", "", "", "P", "50.96", "14.07", "2"],
            ["102", "6001", "Sea_Cliff", "", "", "M", "50.1", "-5.1", "1"],
        ],
        "WEGE": [
            ["GIPFELID", "WEGID", "WEGNAME_D", "WEGNAME_CZ", "ERSTBEGEHERVORSTIEG", "ERSTBEGEHERNACHSTIEG", "ERSTBEGEHUNGSDATUM", "WEGBESCHREIBUNG_D", "WEGBESCHREIBUNG_CZ", "SCHWIERIGKEIT", "SCHWIERIGKEITSWERTUNG", "WEGNR", "WEGSTATUS"],
            ["5001", "9001", "Alter_Weg", "", "Oscar_Schuster", "O._Perry-Smith", "1905-05-01", "Public_description", "", "VIIb (VIIc)", "8", "1", "1"],
            ["5001", "9002", "", "V&#283;&#x017E;", "", "", "", "", "Czech_description", "RP VIIIa", "10", "2", "3"],
            ["5002", "9003", "POI_route", "", "", "", "", "", "", "", "", "1", "1"],
            ["6001", "9004", "Coastal_route", "", "", "", "", "", "", "6+", "8", "1", "1"],
        ],
    }
    text = "".join(f"${section}:\n" + "\n".join("\t".join(row) for row in rows) + "\n" for section, rows in sections.items())
    path.write_bytes((text + "$Kommentare:\nSECRET_COMMENT\n$BENUTZER:\nSECRET_USER\n").encode("cp1252"))
    return path


def test_stream_parser_decoding_fallback_filtering_and_warnings(tmp_path):
    path = fixture_klf(tmp_path / "source.klf")
    raw = path.read_bytes().replace(b"$WEGE:", b"101\tbroken\n101\t7000\tBad\t\tcorrupt\tG\t50\t14\t3\n$WEGE:")
    path.write_bytes(raw)
    data = bdb.parse_klf(path)
    assert data.regions[19]["GEBIET"] == "Sächsische Schweiz"
    assert data.filtered_non_climbing == 1
    assert list(data.summits) == [5001, 6001]
    assert 5002 not in data.routes
    assert data.routes[5001][1]["WEGNAME_CZ"] == "Věž"
    assert {w["reason"] for w in data.warnings} == {"column_count", "invalid_status"}
    assert "SECRET" not in repr(data)
    assert bdb.decode_bdb_text(r"\u008a\u008e\u009a\u009e_V&#283;&#x017E;") == "ŠŽšž Věž"


def test_parser_rejects_invalid_headers_and_missing_source(tmp_path):
    with pytest.raises(bdb.BdbError, match="not found"):
        bdb.parse_klf(tmp_path / "missing.klf")
    path = fixture_klf(tmp_path / "source.klf")
    path.write_bytes(path.read_bytes().replace(b"GIPFELID\tWEGID", b"bad\tWEGID"))
    with pytest.raises(bdb.BdbError, match="Invalid WEGE header"):
        bdb.parse_klf(path)


@pytest.mark.parametrize("raw,numeric,expected", [
    ("VIIb", "", {"grade": 8}), ("VIIa !", "", {"grade": 7}),
    ("VIIb (VIIc)", "", {"grade": 8, "grade_ou": 9}),
    ("RP VIIIa", "", {"grade": 10, "grade_rp": 10}),
    ("VIIIa RP VIIIb", "", {"grade": 10, "grade_rp": 11}),
    ("Sprung 2", "", {"grade_jump": 2}),
    ("VIIa (3)", "", {"grade": 7, "grade_jump": 3}),
    ("6+", "8", {"grade": 8}), ("7-", "10", {"grade": 10}),
    ("5", "5", {"grade": 5}), ("n/a", "25", {}),
])
def test_grades(raw, numeric, expected):
    assert bdb.parse_grades(raw, numeric) == {"grade_original": raw, **expected}
    assert bdb.parse_grades("3", "3", jump=True) == {"grade_original": "3", "grade_jump": 3}


def test_catalog_mapping_and_canonical_countries(tmp_path):
    data = bdb.parse_klf(fixture_klf(tmp_path / "source.klf"))
    package = bdb.map_catalog(data, regions=["saechsische-schweiz"])
    assert bdb.catalog_pkg.validate_package_data(package)["counts"]["routes"] == 2
    summit = package["countries"][0]["regions"][0]["areas"][0]["summits"][0]
    assert summit["type"] == "Gipfel" and summit["status"] == "zeitweilig"
    route = summit["routes"][0]
    assert route["key_bdb"] == 9001
    assert route["first_ascent_year"] == 1905
    assert route["first_ascent_text"] == "Oscar Schuster, O. Perry-Smith (1905-05-01)"
    assert route["description"] == "Public description"
    assert route["grade"] == 8 and route["grade_ou"] == 9
    assert not {"notes", "crux", "tip", "quality", "protection"} & route.keys()
    assert summit["routes"][1]["name"] == "Věž"
    assert summit["routes"][1]["status"] == "Sperrung"
    assert bdb.normalize_country("Slowakei") == ("SK", "Slowakische Republik")
    assert bdb.normalize_country("Großbritannien") == ("GB", "Grossbritannien (UK)")
    assert bdb.normalize_country("Russland") == ("RUS", "Russland")
    assert "sandsteinklettern.de" in package["attribution"]


@pytest.mark.parametrize("lat,lon", [("0", "0"), ("0", "14"), ("", ""), ("bad", "14"), ("nan", "14"), ("91", "14"), ("50", "181")])
def test_invalid_coordinate_mapping(tmp_path, lat, lon):
    data = bdb.parse_klf(fixture_klf(tmp_path / "source.klf"))
    data.summits[5001].update(LAT=lat, LONG=lon)
    package = bdb.map_catalog(data, regions=["19"])
    summit = package["countries"][0]["regions"][0]["areas"][0]["summits"][0]
    assert summit["gps_lat"] is None and summit["gps_lon"] is None


def test_cli_offline_export_import_idempotency_backup_and_personal_data(tmp_path, monkeypatch, capsys):
    path = fixture_klf(tmp_path / "source.klf")
    def no_network(*args, **kwargs):
        pytest.fail("Offline commands must not access the network")
    monkeypatch.setattr(bdb.urllib.request, "urlopen", no_network)
    assert bdb.main(["list", "--klf", str(path), "--country", "GB"]) == 0
    assert '"region_id": 174' in capsys.readouterr().out
    output = tmp_path / "region.tblight.zip"
    assert bdb.main(["export", "--klf", str(path), "--region", "19", "--output", str(output)]) == 0
    first = output.read_bytes()
    assert bdb.main(["export", "--klf", str(path), "--region", "19", "--output", str(output), "--force"]) == 0
    assert output.read_bytes() == first
    with bdb.catalog_pkg.zipfile.ZipFile(output) as archive:
        assert "sandsteinklettern.de" in archive.read("manifest.json").decode()
    db = tmp_path / "fresh.sqlite"
    init_db.init_database(db)
    args = ["import", "--klf", str(path), "--region", "19", "--db", str(db)]
    before = db.read_bytes()
    assert bdb.main([*args, "--dry-run"]) == 0
    assert db.read_bytes() == before
    assert not Path(f"{db}.previous").exists()
    assert bdb.main([*args, "--yes"]) == 0
    with sqlite3.connect(f"{db}.previous") as backup:
        assert backup.execute("SELECT COUNT(*) FROM WEGE").fetchone()[0] == 0
        assert backup.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    backup.close()
    with sqlite3.connect(db) as con:
        route_id = con.execute("SELECT ID FROM WEGE WHERE KEY_BDB=9001").fetchone()[0]
        con.execute("UPDATE WEGE SET NOTIZ='Local note' WHERE ID=?", (route_id,))
        con.execute("INSERT INTO BEGEHUNGEN (ID, WEG_ID, DATUM) VALUES (1, ?, '2026-06-01')", (route_id,))
    capsys.readouterr()
    assert bdb.main([*args, "--yes"]) == 0
    result = json.loads(capsys.readouterr().out)
    assert all(c["added"] == c["updated"] == 0 for c in result["entities"].values())
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT NOTIZ FROM WEGE WHERE KEY_BDB=9001").fetchone()[0] == "Local note"
        assert con.execute("SELECT COUNT(*) FROM BEGEHUNGEN").fetchone()[0] == 1
    assert bdb.main([*args, "--region", "Missing", "--yes"]) == 1
    assert "absent" in capsys.readouterr().err
    assert bdb.main(["export", "--klf", str(path), "--sector", "missing", "--output", str(tmp_path / "absent.json")]) == 1
    assert not (tmp_path / "absent.json").exists()


@pytest.mark.parametrize("command", [[], ["fetch"], ["list"], ["export"], ["import"]])
def test_cli_help(command):
    with pytest.raises(SystemExit) as exc:
        bdb.main([*command, "--help"])
    assert exc.value.code == 0
