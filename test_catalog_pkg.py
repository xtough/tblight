"""Tests for versioned JSON catalog package format, validation, export, and additive import."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import zipfile
from pathlib import Path

import pytest

import catalog_pkg
import init_db


def _sample_public_package() -> dict:
    return {
        "format_version": 1,
        "app": "tourenbuch-light",
        "profile": "public",
        "created_at": "2026-12-28T10:00:00Z",
        "source": "unit-test",
        "attribution": "CC0",
        "scope": {
            "regions": ["Sächsische Schweiz"],
            "areas": ["Rathen"],
            "summits": [],
            "counts": {
                "countries": 1,
                "regions": 1,
                "areas": 1,
                "summit_groups": 1,
                "summits": 1,
                "routes": 1,
                "msl": 1,
            },
        },
        "countries": [
            {
                "nkz": "D",
                "name": "Deutschland",
                "regions": [
                    {
                        "name": "Sächsische Schweiz",
                        "name2": "Elbsandsteingebirge",
                        "areas": [
                            {
                                "name": "Rathen",
                                "name2": None,
                                "scale": "sächsisch",
                                "rock_type": "Sandstein",
                                "quality": 3,
                                "summit_groups": [
                                    {"name": "Basteigruppe", "quality": 2, "child_friendly": 1}
                                ],
                                "summits": [
                                    {
                                        "name": "Mönch",
                                        "name2": None,
                                        "group": "Basteigruppe",
                                        "type": "Gipfel",
                                        "status": "keine",
                                        "quality": 2,
                                        "child_friendly": 1,
                                        "height": 45,
                                        "closure_from": None,
                                        "closure_to": None,
                                        "gps_lat": 50.9621,
                                        "gps_lon": 14.0753,
                                        "routes": [
                                            {
                                                "name": "Alter Weg",
                                                "name2": None,
                                                "number": 1,
                                                "type": "Kletterweg",
                                                "status": "keine",
                                                "grade": 4,
                                                "grade_ou": None,
                                                "grade_rp": None,
                                                "grade_jump": None,
                                                "grade_original": None,
                                                "grade_text": None,
                                                "quality": 2,
                                                "protection": 1,
                                                "aspect": "S",
                                                "variant_of": None,
                                                "key_bdb": 1001,
                                                "key_tt": 2002,
                                                "first_ascent_year": 1874,
                                                "attributes": {
                                                    "character": ["Wand", "Riss"],
                                                    "protection_types": ["Ring", "Schlinge"],
                                                },
                                                "msl": {
                                                    "pitches": 2,
                                                    "length_m": 45,
                                                    "approach_time": "0.25",
                                                    "climbing_time": "0.5",
                                                    "descent_time": "0.25",
                                                    "rating": None,
                                                    "grade_uiaa": 7,
                                                    "grade_uiaa_obligatory": 6,
                                                    "aid_grade": 0,
                                                },
                                            }
                                        ],
                                    }
                                ],
                            }
                        ],
                    }
                ],
            }
        ],
    }


def test_write_and_load_json_and_zip_roundtrip(tmp_path: Path):
    pkg = _sample_public_package()
    json_path = tmp_path / "sample.tblight.json"
    zip_path = tmp_path / "sample.tblight.zip"

    json_info = catalog_pkg.write_package(pkg, json_path)
    zip_info = catalog_pkg.write_package(pkg, zip_path)

    assert json_info["format"] == "json"
    assert zip_info["format"] == "zip"
    assert zip_info["manifest"]["format_version"] == 1
    assert zip_info["manifest"]["app"] == "tourenbuch-light"
    assert zip_info["manifest"]["sha256"] == json_info["sha256"]

    loaded_json, meta_json = catalog_pkg.load_package(json_path)
    loaded_zip, meta_zip = catalog_pkg.load_package(zip_path)

    assert loaded_json == pkg
    assert loaded_zip == pkg
    assert meta_json["input_format"] == "json"
    assert meta_zip["input_format"] == "zip"
    assert meta_zip["counts"] == {
        "countries": 1,
        "regions": 1,
        "areas": 1,
        "summit_groups": 1,
        "summits": 1,
        "routes": 1,
        "msl": 1,
    }


def test_write_package_refuses_overwrite_without_force(tmp_path: Path):
    pkg = _sample_public_package()
    dst = tmp_path / "existing.tblight.json"
    catalog_pkg.write_package(pkg, dst)

    with pytest.raises(FileExistsError):
        catalog_pkg.write_package(pkg, dst, force=False)

    catalog_pkg.write_package(pkg, dst, force=True)


def test_validate_rejects_unsupported_format_version():
    pkg = _sample_public_package()
    pkg["format_version"] = 2
    with pytest.raises(catalog_pkg.CatalogValidationError, match="format_version"):
        catalog_pkg.validate_package_data(pkg)


def test_validate_rejects_unexpected_and_personal_fields():
    pkg = _sample_public_package()
    pkg["BEGEHUNGEN"] = []
    with pytest.raises(catalog_pkg.CatalogValidationError, match="BEGEHUNGEN"):
        catalog_pkg.validate_package_data(pkg)

    pkg2 = _sample_public_package()
    pkg2["countries"][0]["regions"][0]["areas"][0]["summits"][0]["routes"][0][
        "weg_guid"
    ] = "abc"
    with pytest.raises(catalog_pkg.CatalogValidationError, match="weg_guid"):
        catalog_pkg.validate_package_data(pkg2)

    pkg3 = _sample_public_package()
    pkg3["countries"][0]["regions"][0]["areas"][0]["summits"][0]["routes"][0][
        "notes"
    ] = "private note"
    with pytest.raises(catalog_pkg.CatalogValidationError, match="public"):
        catalog_pkg.validate_package_data(pkg3)

    # Same notes field is permitted under share profile
    pkg3["profile"] = "share"
    meta = catalog_pkg.validate_package_data(pkg3)
    assert meta["profile"] == "share"

    # Enforcing expected_profile="public" still rejects share prose fields
    with pytest.raises(catalog_pkg.CatalogValidationError, match="public"):
        catalog_pkg.validate_package_data(pkg3, expected_profile="public")


@pytest.mark.parametrize(
    "lat,lon",
    [
        (91.0, 14.0),
        (-90.1, 14.0),
        (50.0, 180.5),
        (50.0, -181.0),
        (float("nan"), 14.0),
        (50.0, float("inf")),
        (True, 14.0),
    ],
)
def test_validate_rejects_invalid_gps_coordinates(lat, lon):
    pkg = _sample_public_package()
    summit = pkg["countries"][0]["regions"][0]["areas"][0]["summits"][0]
    summit["gps_lat"] = lat
    summit["gps_lon"] = lon
    with pytest.raises(catalog_pkg.CatalogValidationError, match="gps_"):
        catalog_pkg.validate_package_data(pkg)


def test_load_zip_rejects_checksum_mismatch(tmp_path: Path):
    pkg = _sample_public_package()
    zip_path = tmp_path / "bad_sha.tblight.zip"
    catalog_pkg.write_package(pkg, zip_path)

    tampered = tmp_path / "tampered.tblight.zip"
    with zipfile.ZipFile(zip_path, "r") as src, zipfile.ZipFile(tampered, "w") as dst:
        for info in src.infolist():
            raw = src.read(info)
            if info.filename == "manifest.json":
                m = json.loads(raw.decode("utf-8"))
                m["sha256"] = "0" * 64
                raw = json.dumps(m).encode("utf-8")
            dst.writestr(info.filename, raw)

    with pytest.raises(catalog_pkg.CatalogValidationError, match="checksum mismatch"):
        catalog_pkg.load_package(tampered)


def test_load_zip_rejects_path_traversal_and_unexpected_files(tmp_path: Path):
    traversal_zip = tmp_path / "traversal.tblight.zip"
    with zipfile.ZipFile(traversal_zip, "w") as zf:
        zf.writestr("../evil.json", "{}")
    with pytest.raises(catalog_pkg.CatalogValidationError, match="Unsafe path"):
        catalog_pkg.load_package(traversal_zip)

    pkg = _sample_public_package()
    payload = catalog_pkg.serialize_package_json(pkg)
    manifest = {
        "format_version": 1,
        "app": "tourenbuch-light",
        "profile": "public",
        "payload_file": "catalog.tblight.json",
        "sha256": hashlib.sha256(payload).hexdigest(),
    }
    extra_zip = tmp_path / "extra.tblight.zip"
    with zipfile.ZipFile(extra_zip, "w") as zf:
        zf.writestr("manifest.json", json.dumps(manifest))
        zf.writestr("catalog.tblight.json", payload)
        zf.writestr("unexpected.txt", "junk")
    with pytest.raises(catalog_pkg.CatalogValidationError, match="unexpected file"):
        catalog_pkg.load_package(extra_zip)


def test_load_rejects_oversized_zip_payload(tmp_path: Path):
    pkg = _sample_public_package()
    zip_path = tmp_path / "big.tblight.zip"
    catalog_pkg.write_package(pkg, zip_path)

    with pytest.raises(catalog_pkg.CatalogSizeError, match="maximum allowed size"):
        catalog_pkg.load_package(zip_path, max_bytes=200)


def _create_populated_db(db_path: Path) -> Path:
    init_db.init_database(
        db_path,
        owner=("Ada", "Lovelace", "Ada"),
    )
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA foreign_keys = ON")
    try:
        # Region under Deutschland (ID=34, NKZ='D')
        con.execute(
            """
            INSERT INTO REGIONEN (ID, REGION, NAME2, LAND_ID, NOTIZ, POSNR, B)
            VALUES (1, 'Sächsische Schweiz', 'Elbsandstein', 34, 'Region private note', 1, 'T')
            """
        )
        con.execute(
            """
            INSERT INTO GEBIETE (ID, REGION_ID, GEBIET, NAME2, SKALA, GESTEIN, NOTIZ, X, B, POSNR, Q)
            VALUES (10, 1, 'Rathen', 'Kurort Rathen', 1, 1, 'Area personal note', 'T', 'T', 1, 3)
            """
        )
        con.execute(
            """
            INSERT INTO GIPFELGRUPPEN (ID, GEBIET_ID, GRUPPE, NOTIZ, B, QGR, KINDFGR)
            VALUES (100, 10, 'Basteigruppe', 'Group note', 'T', 2, 1)
            """
        )
        # Public summit with GPS + notes + GUID
        con.execute(
            """
            INSERT INTO GIPFEL (
                ID, GIP_GUID, GEBIET_ID, GIPFEL, NAME2, QG, SPERRDATAB, SPERRDATBIS,
                KINDF, B, X, NOTIZ, POSNR, TYP, STATUS, GRUPPE_ID, H, PRIVAT, GPS_B, GPS_L
            ) VALUES (
                1000, 'GIP-SECRET-GUID', 10, 'Mönch', 'Steinerner Mönch', 2, NULL, NULL,
                1, 'T', 'T', 'My summit note', 1, 1, 0, 100, 45, 'F', 50.9621, 14.0753
            )
            """
        )
        # Private summit (must cascade-exclude its routes, MSL, VA..VS)
        con.execute(
            """
            INSERT INTO GIPFEL (
                ID, GIP_GUID, GEBIET_ID, GIPFEL, GEBIET_ID, PRIVAT, POSNR, TYP
            ) VALUES (1001, 'GIP-PRIV', 10, 'Geheimer Turm', 10, 'T', 2, 1)
            """
            if False
            else """
            INSERT INTO GIPFEL (
                ID, GIP_GUID, GEBIET_ID, GIPFEL, NOTIZ, POSNR, TYP, PRIVAT
            ) VALUES (
                1001, 'GIP-PRIV-GUID', 10, 'Geheimer Turm', 'Secret crag', 2, 1, 'T'
            )
            """
        )
        # Public routes on Mönch
        con.execute(
            """
            INSERT INTO WEGE (
                ID, WEG_GUID, GIPFEL_ID, WEG, NAME2, QW, SI, B, GRDX, GRDXOU, GRDXRP,
                GRDSP, GRDO, GRDX_HEINI, GRDX_KKF, W_HEINI, W_KKF, NOTIZ, CRUX, TIPP,
                BESCHREIBUNG, TYP, STATUS, X, EB_TEXT, EBEG, POSNR, NR, AUSRICHTUNG,
                PRIVAT, KEY_TT, KEY_BDB, VAR_ZU
            ) VALUES (
                5001, 'WEG-GUID-1', 1000, 'Alter Weg', NULL, 2, 1, 'T', 4, NULL, NULL,
                NULL, NULL, 5, 5, 1, 2, 'My route note', 'Crux step', 'Bring sling',
                'Guidebook description', 0, 0, 'T', 'O. Ufer 1874', 1874, 1, 1, 5,
                'F', 2002, 1001, NULL
            )
            """
        )
        # Private route on Mönch
        con.execute(
            """
            INSERT INTO WEGE (
                ID, WEG_GUID, GIPFEL_ID, WEG, GRDX, POSNR, TYP, PRIVAT
            ) VALUES (5002, 'WEG-GUID-PRIV', 1000, 'Geheime Variante', 7, 2, 0, 'T')
            """
        )
        # Public route whose VAR_ZU points to Alter Weg (valid)
        con.execute(
            """
            INSERT INTO WEGE (
                ID, WEG_GUID, GIPFEL_ID, WEG, GRDX, POSNR, TYP, PRIVAT, VAR_ZU
            ) VALUES (5003, 'WEG-GUID-3', 1000, 'Direkte Variante', 6, 3, 0, 'F', 5001)
            """
        )
        # Public route whose VAR_ZU points to the private route (dangling -> must clear)
        con.execute(
            """
            INSERT INTO WEGE (
                ID, WEG_GUID, GIPFEL_ID, WEG, GRDX, POSNR, TYP, PRIVAT, VAR_ZU
            ) VALUES (5004, 'WEG-GUID-4', 1000, 'Dangling Variante', 7, 4, 10, 'F', 5002)
            """
        )
        # Route under private summit (must never be exported)
        con.execute(
            """
            INSERT INTO WEGE (
                ID, WEG_GUID, GIPFEL_ID, WEG, GRDX, POSNR, TYP, PRIVAT
            ) VALUES (5005, 'WEG-GUID-5', 1001, 'Secret Summit Route', 5, 1, 0, 'F')
            """
        )
        # Attributes on Alter Weg & Secret Summit Route
        con.execute("INSERT INTO VC (ID, WEG_ID, C, POSNR) VALUES (1, 5001, 1, 1)")
        con.execute("INSERT INTO VC (ID, WEG_ID, C, POSNR) VALUES (2, 5001, 2, 2)")
        con.execute("INSERT INTO VS (ID, WEG_ID, S, POSNR) VALUES (1, 5001, 1, 1)")
        con.execute("INSERT INTO VC (ID, WEG_ID, C, POSNR) VALUES (3, 5005, 1, 1)")
        # Single MSL on Alter Weg, duplicate legacy MSL on Dangling Variante
        con.execute(
            """
            INSERT INTO MSL (
                ID, WEG_ID, NSL, L, TZ, TK, TA, EINSTUFUNG,
                GRDXUIAA, GRDXAUIAA, GRDAUIAA, SICHERUNG, ABSTIEG, ZUSTIEG, EINSTIEG
            ) VALUES (
                1, 5001, 2, 45, '0.25', '0.5', '0.25', 'leicht',
                7, 6, 0, 'Ring', 'Abseilen', 'Pfad', 'Riss'
            )
            """
        )
        con.execute("INSERT INTO MSL (ID, WEG_ID, NSL, L) VALUES (2, 5004, 3, 90)")
        con.execute("INSERT INTO MSL (ID, WEG_ID, NSL, L) VALUES (3, 5004, 4, 110)")
        # Personal ascent (must NEVER appear in export)
        con.execute(
            "INSERT INTO BEGEHUNGEN (ID, WEG_ID, DATUM, NOTIZ) VALUES (1, 5001, '2026-06-01', 'Great climb with Ada')"
        )
        con.execute(
            "INSERT INTO SEILSCHAFT (ID, BEGEHUNG_ID, PERSON_ID, ART, STIL) VALUES (1, 1, 1, 1, 3)"
        )
        con.commit()
    finally:
        con.close()
    return db_path


def test_export_public_profile_sanitizes_private_guids_notes_and_guidebook(tmp_path: Path):
    db_path = _create_populated_db(tmp_path / "src.sqlite")
    out_zip = tmp_path / "elbsandstein.tblight.zip"

    info = catalog_pkg.export_catalog(
        db_path,
        out_zip,
        regions=["Sächsische Schweiz"],
        profile="public",
        source="local-test",
        attribution="Test Attribution",
    )

    assert info["format"] == "zip"
    assert info["profile"] == "public"
    assert info["counts"] == {
        "countries": 1,
        "regions": 1,
        "areas": 1,
        "summit_groups": 1,
        "summits": 1,
        "routes": 3,
        "msl": 1,
    }
    assert any("VAR_ZU" in w for w in info["warnings"])
    assert any("2 MSL rows" in w for w in info["warnings"])

    data, meta = catalog_pkg.load_package(out_zip, expected_profile="public")
    raw_text = catalog_pkg.serialize_package_json(data).decode("utf-8")

    # Zero leaks of personal/private/GUID/guidebook/notes data
    for forbidden in (
        "Ada",
        "Lovelace",
        "Great climb",
        "Geheimer Turm",
        "Geheime Variante",
        "Secret Summit Route",
        "GIP-SECRET-GUID",
        "WEG-GUID-1",
        "Region private note",
        "Area personal note",
        "My summit note",
        "My route note",
        "Guidebook description",
        "Crux step",
        "Bring sling",
        "O. Ufer",
        "GRDX_HEINI",
        "GRDX_KKF",
        "Abseilen",
    ):
        assert forbidden not in raw_text

    assert meta["counts"]["routes"] == 3
    routes = data["countries"][0]["regions"][0]["areas"][0]["summits"][0]["routes"]
    assert [r["name"] for r in routes] == [
        "Alter Weg",
        "Direkte Variante",
        "Dangling Variante",
    ]
    assert routes[0]["attributes"] == {
        "character": ["Wand", "Riss"],
        "protection_types": ["Ring"],
    }
    assert routes[0]["msl"]["aid_grade"] == 0
    assert "protection_notes" not in routes[0]["msl"]
    assert routes[1]["variant_of"] == "Alter Weg"
    assert routes[2]["variant_of"] is None
    assert routes[2]["msl"] is None


def test_export_share_profile_keeps_non_private_notes_still_excludes_private(tmp_path: Path):
    db_path = _create_populated_db(tmp_path / "src.sqlite")
    out_json = tmp_path / "rathen.tblight.json"

    catalog_pkg.export_catalog(
        db_path,
        out_json,
        areas=["Rathen"],
        summits=["Mönch"],
        profile="share",
        include_timestamp=False,
    )
    data, meta = catalog_pkg.load_package(out_json)
    assert meta["profile"] == "share"
    assert data["created_at"] is None
    summit = data["countries"][0]["regions"][0]["areas"][0]["summits"][0]
    assert summit["notes"] == "My summit note"
    alter_weg = summit["routes"][0]
    assert alter_weg["notes"] == "My route note"
    assert alter_weg["description"] == "Guidebook description"
    assert alter_weg["crux"] == "Crux step"
    assert alter_weg["tip"] == "Bring sling"
    assert alter_weg["first_ascent_text"] == "O. Ufer 1874"
    assert alter_weg["msl"]["descent_notes"] == "Abseilen"

    raw_text = out_json.read_text(encoding="utf-8")
    assert "Geheimer Turm" not in raw_text
    assert "Geheime Variante" not in raw_text
    assert "WEG-GUID" not in raw_text
    assert "Great climb" not in raw_text

