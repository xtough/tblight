"""Tests for versioned JSON catalog package format, validation, export, and additive import."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

import pytest

import catalog_pkg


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
