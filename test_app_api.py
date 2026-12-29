"""Isolated unit tests for the FastAPI backend (app.py) — zero Firebird/TB6.sqlite dependency."""

import sqlite3
from pathlib import Path
from typing import Optional

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import app as backend


CONSTRAINED_SCHEMA = """
CREATE TABLE "LAND" ("ID" INTEGER PRIMARY KEY, "NKZ" TEXT, "LAND" TEXT);
CREATE TABLE "REGIONEN" (
    "ID" INTEGER PRIMARY KEY,
    "LAND_ID" INTEGER,
    "REGION" TEXT,
    "NAME2" TEXT,
    "NOTIZ" TEXT,
    FOREIGN KEY ("LAND_ID") REFERENCES "LAND" ("ID") ON DELETE RESTRICT
);
CREATE TABLE "GESTEINE" ("ID" INTEGER PRIMARY KEY, "GESTEIN" TEXT);
CREATE TABLE "SKALEN" ("ID" INTEGER PRIMARY KEY, "SKALA" TEXT, "AKZ" TEXT);
CREATE TABLE "GEBIETE" (
    "ID" INTEGER PRIMARY KEY,
    "REGION_ID" INTEGER NOT NULL,
    "GEBIET" TEXT NOT NULL,
    "NAME2" TEXT,
    "SKALA" INTEGER,
    "GESTEIN" INTEGER,
    "NOTIZ" TEXT,
    "X" TEXT NOT NULL DEFAULT 'F',
    "B" TEXT NOT NULL DEFAULT 'F',
    FOREIGN KEY ("REGION_ID") REFERENCES "REGIONEN" ("ID") ON DELETE RESTRICT,
    FOREIGN KEY ("GESTEIN") REFERENCES "GESTEINE" ("ID") ON DELETE RESTRICT
);
CREATE TABLE "GIPFELGRUPPEN" (
    "ID" INTEGER PRIMARY KEY,
    "GEBIET_ID" INTEGER NOT NULL,
    "GRUPPE" TEXT NOT NULL,
    "NOTIZ" TEXT,
    FOREIGN KEY ("GEBIET_ID") REFERENCES "GEBIETE" ("ID") ON DELETE RESTRICT
);
CREATE TABLE "GIPFELTYPEN" ("ID" INTEGER PRIMARY KEY, "TYP" TEXT, "INFO" TEXT, "SYMBOL" BLOB, "GIF" TEXT);
CREATE TABLE "WEGETYPEN" ("ID" INTEGER PRIMARY KEY, "WEGTYP" TEXT);
CREATE TABLE "GRADE" ("GRDX" INTEGER PRIMARY KEY, "GRD" TEXT, "GRDR" TEXT);
CREATE TABLE "PERSONEN" (
    "ID" INTEGER PRIMARY KEY,
    "NAME" TEXT,
    "VORNAME" TEXT,
    "SPITZNAME" TEXT,
    "GEB" TEXT,
    "GEST" TEXT,
    "NOTIZ" TEXT,
    "PRIOR" INTEGER,
    "X" TEXT NOT NULL DEFAULT 'F'
);
CREATE TABLE "BEGART" ("ID" INTEGER PRIMARY KEY, "ART" TEXT, "TEXT" TEXT, "V" TEXT);
CREATE TABLE "BEGSTIL" ("ID" INTEGER PRIMARY KEY, "STIL" TEXT, "TEXT" TEXT, "BEWERTUNG" INTEGER, "ORIGINAL" TEXT);
CREATE TABLE "NUTZER" (
    "ID" INTEGER PRIMARY KEY,
    "PERSON" INTEGER NOT NULL,
    "AVATAR" TEXT NOT NULL DEFAULT 'F',
    FOREIGN KEY ("PERSON") REFERENCES "PERSONEN" ("ID") ON DELETE RESTRICT
);

CREATE TABLE "GIPFEL" (
    "ID" INTEGER PRIMARY KEY,
    "GIP_GUID" TEXT,
    "GEBIET_ID" INTEGER NOT NULL,
    "GRUPPE_ID" INTEGER,
    "GIPFEL" TEXT NOT NULL,
    "NAME2" TEXT,
    "QG" INTEGER,
    "NOTIZ" TEXT,
    "TYP" INTEGER,
    "H" INTEGER,
    "GPS_B" REAL,
    "GPS_L" REAL,
    "B" TEXT NOT NULL DEFAULT 'F',
    "X" TEXT NOT NULL DEFAULT 'F',
    "PRIVAT" TEXT NOT NULL DEFAULT 'F',
    "INDATE" TEXT,
    "LASTUPDATE" TEXT,
    FOREIGN KEY ("GEBIET_ID") REFERENCES "GEBIETE" ("ID") ON DELETE RESTRICT,
    FOREIGN KEY ("GRUPPE_ID") REFERENCES "GIPFELGRUPPEN" ("ID") ON DELETE RESTRICT,
    FOREIGN KEY ("TYP") REFERENCES "GIPFELTYPEN" ("ID") ON DELETE RESTRICT
);

CREATE TABLE "WEGE" (
    "ID" INTEGER PRIMARY KEY,
    "WEG_GUID" TEXT,
    "GIPFEL_ID" INTEGER NOT NULL,
    "WEG" TEXT NOT NULL,
    "NAME2" TEXT,
    "QW" INTEGER,
    "SI" INTEGER,
    "GRDX" INTEGER,
    "GRDXOU" INTEGER,
    "GRDXRP" INTEGER,
    "GRDSP" INTEGER,
    "GRDO" TEXT,
    "GRDX_HEINI" INTEGER,
    "GRDXOU_HEINI" INTEGER,
    "GRDXRP_HEINI" INTEGER,
    "GRDSP_HEINI" INTEGER,
    "GRDX_KKF" INTEGER,
    "GRDXOU_KKF" INTEGER,
    "GRDXRP_KKF" INTEGER,
    "GRDSP_KKF" INTEGER,
    "NOTIZ" TEXT,
    "CRUX" TEXT,
    "TIPP" TEXT,
    "BESCHREIBUNG" TEXT,
    "TYP" INTEGER,
    "STATUS" INTEGER,
    "W_KKF" INTEGER,
    "W_HEINI" INTEGER,
    "VAR_ZU" INTEGER,
    "EB_TEXT" TEXT,
    "EBEG" INTEGER,
    "NR" INTEGER,
    "AUSRICHTUNG" INTEGER,
    "POSNR" INTEGER,
    "KEY_TT" INTEGER,
    "B" TEXT NOT NULL DEFAULT 'F',
    "X" TEXT NOT NULL DEFAULT 'F',
    "A_HEINI" TEXT NOT NULL DEFAULT 'F',
    "A_KKF" TEXT NOT NULL DEFAULT 'F',
    "PRIVAT" TEXT NOT NULL DEFAULT 'F',
    "INDATE" TEXT,
    "LASTUPDATE" TEXT,
    FOREIGN KEY ("GIPFEL_ID") REFERENCES "GIPFEL" ("ID") ON DELETE RESTRICT,
    FOREIGN KEY ("TYP") REFERENCES "WEGETYPEN" ("ID") ON DELETE RESTRICT,
    FOREIGN KEY ("VAR_ZU") REFERENCES "WEGE" ("ID") ON DELETE RESTRICT
);

CREATE TABLE "BEGEHUNGEN" (
    "ID" INTEGER PRIMARY KEY,
    "BEG_GUID" TEXT,
    "WEG_ID" INTEGER NOT NULL,
    "DATUM" TEXT,
    "NOTIZ" TEXT,
    "POSNR" INTEGER,
    "X" TEXT NOT NULL DEFAULT 'F',
    "DU" TEXT NOT NULL DEFAULT 'F',
    "INDATE" TEXT,
    "LASTUPDATE" TEXT,
    FOREIGN KEY ("WEG_ID") REFERENCES "WEGE" ("ID") ON DELETE RESTRICT
);

CREATE TABLE "TAGESNOTIZ" (
    "ID" INTEGER PRIMARY KEY,
    "DATUM" TEXT NOT NULL,
    "NUTZER" INTEGER NOT NULL,
    "NOTIZ" TEXT,
    "TITEL" TEXT,
    "DRUCKEN" TEXT NOT NULL DEFAULT 'F',
    "PRIVAT" TEXT NOT NULL DEFAULT 'F',
    FOREIGN KEY ("NUTZER") REFERENCES "NUTZER" ("ID") ON DELETE RESTRICT
);

CREATE TABLE "SEILSCHAFT" (
    "ID" INTEGER PRIMARY KEY,
    "BEGEHUNG_ID" INTEGER NOT NULL,
    "PERSON_ID" INTEGER NOT NULL,
    "ART" INTEGER NOT NULL,
    "STIL" INTEGER,
    "VERSUCH" TEXT NOT NULL DEFAULT 'F',
    "V" TEXT NOT NULL DEFAULT 'F',
    "POSNR" INTEGER,
    "NOTIZ" TEXT,
    "GRDXBEG" INTEGER,
    FOREIGN KEY ("BEGEHUNG_ID") REFERENCES "BEGEHUNGEN" ("ID") ON DELETE RESTRICT,
    FOREIGN KEY ("PERSON_ID") REFERENCES "PERSONEN" ("ID") ON DELETE RESTRICT,
    FOREIGN KEY ("ART") REFERENCES "BEGART" ("ID") ON DELETE RESTRICT,
    FOREIGN KEY ("STIL") REFERENCES "BEGSTIL" ("ID") ON DELETE RESTRICT,
    FOREIGN KEY ("GRDXBEG") REFERENCES "GRADE" ("GRDX") ON DELETE RESTRICT
);

CREATE TABLE "C" ("ID" INTEGER PRIMARY KEY, "CHARAKTER" TEXT);
CREATE TABLE "S" ("ID" INTEGER PRIMARY KEY, "SIART" TEXT);
CREATE TABLE "A" ("ID" INTEGER PRIMARY KEY, "ANFORDERUNG" TEXT);
CREATE TABLE "N" ("ID" INTEGER PRIMARY KEY, "NEIGUNG" TEXT);
CREATE TABLE "VC" (
    "ID" INTEGER PRIMARY KEY,
    "WEG_ID" INTEGER NOT NULL,
    "C" INTEGER NOT NULL,
    FOREIGN KEY ("WEG_ID") REFERENCES "WEGE" ("ID") ON DELETE RESTRICT,
    FOREIGN KEY ("C") REFERENCES "C" ("ID") ON DELETE RESTRICT
);
CREATE TABLE "VS" (
    "ID" INTEGER PRIMARY KEY,
    "WEG_ID" INTEGER NOT NULL,
    "S" INTEGER NOT NULL,
    FOREIGN KEY ("WEG_ID") REFERENCES "WEGE" ("ID") ON DELETE RESTRICT,
    FOREIGN KEY ("S") REFERENCES "S" ("ID") ON DELETE RESTRICT
);
CREATE TABLE "VA" (
    "ID" INTEGER PRIMARY KEY,
    "WEG_ID" INTEGER NOT NULL,
    "A" INTEGER NOT NULL,
    FOREIGN KEY ("WEG_ID") REFERENCES "WEGE" ("ID") ON DELETE RESTRICT,
    FOREIGN KEY ("A") REFERENCES "A" ("ID") ON DELETE RESTRICT
);
CREATE TABLE "VN" (
    "ID" INTEGER PRIMARY KEY,
    "WEG_ID" INTEGER NOT NULL,
    "N" INTEGER NOT NULL,
    FOREIGN KEY ("WEG_ID") REFERENCES "WEGE" ("ID") ON DELETE RESTRICT,
    FOREIGN KEY ("N") REFERENCES "N" ("ID") ON DELETE RESTRICT
);
CREATE TABLE "GRDSPRUNG" ("ID" INTEGER PRIMARY KEY, "GRDSP" INTEGER, "TEXT" TEXT);
CREATE TABLE "SI" ("ID" INTEGER PRIMARY KEY, "AKZ" TEXT NOT NULL, "TEXT" TEXT);
CREATE TABLE "AUSRICHTUNG" ("ID" INTEGER PRIMARY KEY, "HR" TEXT NOT NULL, "HRTEXT" TEXT, "AUSRICHTUNG" TEXT);
CREATE TABLE "STATUS" ("ID" INTEGER PRIMARY KEY, "STATUS" TEXT);
CREATE TABLE "WERTUNGHEINI" ("ID" INTEGER PRIMARY KEY, "WHEINI" TEXT, "AZ" TEXT NOT NULL DEFAULT 'F');
CREATE TABLE "WERTUNGKKF" ("ID" INTEGER PRIMARY KEY, "WKKF" TEXT, "AZ" TEXT NOT NULL DEFAULT 'F', "WERTUNG" INTEGER, "K" TEXT NOT NULL DEFAULT 'F');
CREATE TABLE "LAGE" ("ID" INTEGER PRIMARY KEY, "LAGE" TEXT NOT NULL);
CREATE TABLE "E" ("ID" INTEGER PRIMARY KEY, "EIGNUNG" TEXT NOT NULL);
CREATE TABLE "INFO" ("ID" INTEGER PRIMARY KEY, "INFO" TEXT NOT NULL);
CREATE TABLE "VL" (
    "ID" INTEGER PRIMARY KEY,
    "WEG_ID" INTEGER NOT NULL,
    "L" INTEGER NOT NULL,
    FOREIGN KEY ("WEG_ID") REFERENCES "WEGE" ("ID") ON DELETE RESTRICT,
    FOREIGN KEY ("L") REFERENCES "LAGE" ("ID") ON DELETE RESTRICT
);
CREATE TABLE "VE" (
    "ID" INTEGER PRIMARY KEY,
    "WEG_ID" INTEGER NOT NULL,
    "E" INTEGER NOT NULL,
    FOREIGN KEY ("WEG_ID") REFERENCES "WEGE" ("ID") ON DELETE RESTRICT,
    FOREIGN KEY ("E") REFERENCES "E" ("ID") ON DELETE RESTRICT
);
CREATE TABLE "VI" (
    "ID" INTEGER PRIMARY KEY,
    "WEG_ID" INTEGER NOT NULL,
    "I" INTEGER NOT NULL,
    FOREIGN KEY ("WEG_ID") REFERENCES "WEGE" ("ID") ON DELETE RESTRICT,
    FOREIGN KEY ("I") REFERENCES "INFO" ("ID") ON DELETE RESTRICT
);
"""

SEED_SQL = """
INSERT INTO "LAND" (ID, NKZ, LAND) VALUES (1, 'D', 'Deutschland');
INSERT INTO "REGIONEN" (ID, LAND_ID, REGION, NAME2) VALUES (1, 1, 'Sachsen', NULL);
INSERT INTO "GESTEINE" (ID, GESTEIN) VALUES (1, 'Sandstein');
INSERT INTO "SKALEN" (ID, SKALA, AKZ) VALUES (1, 'sächsisch', 'sächs.'), (4, 'UIAA', 'UIAA'), (11, NULL, NULL);
INSERT INTO "GEBIETE" (ID, REGION_ID, GEBIET, SKALA, GESTEIN) VALUES (10, 1, 'Elbsandstein', 1, 1);
INSERT INTO "GIPFELTYPEN" (ID, TYP, INFO, SYMBOL, GIF) VALUES (1, 'Gipfel', 'Klettergipfel', X'89504E47', 'g.gif');
INSERT INTO "WEGETYPEN" (ID, WEGTYP) VALUES (1, 'Kletterweg'), (2, 'Boulder');
INSERT INTO "GRADE" (GRDX, GRD, GRDR) VALUES (0, NULL, NULL), (5, 'V', 'V'), (7, 'VIIa', 'VIIa'), (8, 'VIIb', 'VIIb');
INSERT INTO "PERSONEN" (ID, NAME, VORNAME, SPITZNAME) VALUES (1, 'Mustermann', 'Max', 'Maxi'), (2, 'Musterfrau', 'Erika', NULL);
INSERT INTO "BEGART" (ID, ART, TEXT, V) VALUES (1, 'V', 'Vorstieg', 'T'), (2, 'N', 'Nachstieg', 'F');
INSERT INTO "BEGSTIL" (ID, STIL, TEXT, BEWERTUNG, ORIGINAL) VALUES (1, 'RP', 'Rotpunkt', 10, 'T'), (2, 'OS', 'Onsight', 12, 'T');
INSERT INTO "C" (ID, CHARAKTER) VALUES (1, 'Riss');
INSERT INTO "S" (ID, SIART) VALUES (1, 'Ring');
INSERT INTO "A" (ID, ANFORDERUNG) VALUES (1, 'Ausdauer');
INSERT INTO "N" (ID, NEIGUNG) VALUES (1, 'senkrecht');
INSERT INTO "GRDSPRUNG" (ID, GRDSP, TEXT) VALUES (0, NULL, NULL), (1, 1, '1'), (2, 2, '2'), (3, 3, '3');
INSERT INTO "SI" (ID, AKZ, TEXT) VALUES (-2, '!', 'ungesichert'), (0, '±', 'durchschnittlich gesichert'), (2, '++', 'sehr gut gesichert');
INSERT INTO "AUSRICHTUNG" (ID, HR, HRTEXT, AUSRICHTUNG) VALUES (4, 'SW', 'Südwesten', 'südwestlich'), (6, 'SO', 'Südosten', 'südöstlich');
INSERT INTO "STATUS" (ID, STATUS) VALUES (0, 'keine'), (2, 'zeitweilig'), (3, 'Sperrung');
INSERT INTO "WERTUNGHEINI" (ID, WHEINI, AZ) VALUES (0, NULL, 'F'), (1, '*', 'F'), (2, '**', 'F');
INSERT INTO "WERTUNGKKF" (ID, WKKF, AZ, WERTUNG, K) VALUES (2, '*', 'F', 2, 'F'), (14, '° *', 'F', 3, 'T');
INSERT INTO "LAGE" (ID, LAGE) VALUES (1, 'sonnig'), (2, 'schattig');
INSERT INTO "E" (ID, EIGNUNG) VALUES (1, 'Anfänger'), (2, 'Kinder');
INSERT INTO "INFO" (ID, INFO) VALUES (1, 'sandig'), (3, 'brüchig');
INSERT INTO "GIPFEL" (ID, GEBIET_ID, GIPFEL, TYP, H) VALUES (100, 10, 'Falkenstein', 1, 381);
INSERT INTO "WEGE" (ID, GIPFEL_ID, WEG, GRDX, TYP) VALUES (1000, 100, 'Alter Weg', 5, 1);
INSERT INTO "BEGEHUNGEN" (ID, BEG_GUID, WEG_ID, DATUM, NOTIZ) VALUES (5000, 'ABCD1234', 1000, '2026-08-15', 'Klassiker');
INSERT INTO "SEILSCHAFT" (ID, BEGEHUNG_ID, PERSON_ID, ART, STIL, POSNR) VALUES (9000, 5000, 1, 1, 1, 1);
INSERT INTO "NUTZER" (ID, PERSON) VALUES (1, 1);
"""

# Owner (person 1) plus records that are not the owner's: a historical first ascent
# by the partner only, and an ascent without any rope team. 5004 is an owner attempt;
# on 5005 only the partner's entry is an attempt, so it is a successful owner ascent.
MIXED_SQL = """
INSERT INTO "GIPFEL" (ID, GEBIET_ID, GIPFEL, TYP, H) VALUES (101, 10, 'Teufelsturm', 1, 300);
INSERT INTO "WEGE" (ID, GIPFEL_ID, WEG, GRDX, TYP) VALUES (1001, 101, 'Talweg', 7, 1);
INSERT INTO "BEGEHUNGEN" (ID, WEG_ID, DATUM) VALUES
    (5001, 1001, '1886-05-01'),
    (5002, 1001, '1900-06-01'),
    (5003, 1001, '2025-07-01'),
    (5004, 1001, '2024-03-01'),
    (5005, 1001, '2023-06-01');
INSERT INTO "SEILSCHAFT" (ID, BEGEHUNG_ID, PERSON_ID, ART, STIL, POSNR, VERSUCH) VALUES
    (9001, 5001, 2, 1, NULL, 1, 'F'),
    (9002, 5003, 1, 2, 2, 1, 'F'),
    (9003, 5003, 2, 1, 2, 2, 'F'),
    (9004, 5004, 1, 1, NULL, 1, 'T'),
    (9005, 5004, 2, 2, NULL, 2, 'F'),
    (9006, 5005, 1, 1, 1, 1, 'F'),
    (9007, 5005, 2, 2, NULL, 2, 'T');
"""


def _create_db(path: Path, constrained: bool = True) -> Path:
    con = sqlite3.connect(path)
    try:
        if constrained:
            con.executescript(CONSTRAINED_SCHEMA)
            con.executescript(SEED_SQL)
        else:
            # Legacy un-constrained schema (bare columns, no PK/FK)
            con.executescript(
                """
                CREATE TABLE "LAND" ("ID" INTEGER, "LAND" TEXT);
                CREATE TABLE "REGIONEN" ("ID" INTEGER, "LAND_ID" INTEGER, "REGION" TEXT, "NAME2" TEXT);
                CREATE TABLE "GESTEINE" ("ID" INTEGER, "GESTEIN" TEXT);
                CREATE TABLE "GEBIETE" ("ID" INTEGER, "REGION_ID" INTEGER, "GEBIET" TEXT, "NAME2" TEXT, "GESTEIN" INTEGER, "NOTIZ" TEXT);
                CREATE TABLE "GIPFELTYPEN" ("ID" INTEGER, "TYP" TEXT, "INFO" TEXT, "SYMBOL" BLOB, "GIF" TEXT);
                CREATE TABLE "WEGETYPEN" ("ID" INTEGER, "WEGTYP" TEXT);
                CREATE TABLE "GRADE" ("GRDX" INTEGER, "GRD" TEXT, "GRDR" TEXT);
                CREATE TABLE "PERSONEN" ("ID" INTEGER, "NAME" TEXT, "VORNAME" TEXT, "SPITZNAME" TEXT);
                CREATE TABLE "BEGART" ("ID" INTEGER, "ART" TEXT, "TEXT" TEXT, "V" TEXT);
                CREATE TABLE "BEGSTIL" ("ID" INTEGER, "STIL" TEXT, "TEXT" TEXT, "BEWERTUNG" INTEGER, "ORIGINAL" TEXT);
                CREATE TABLE "GIPFEL" ("ID" INTEGER, "GEBIET_ID" INTEGER, "GIPFEL" TEXT, "NAME2" TEXT, "H" INTEGER, "GPS_B" REAL, "GPS_L" REAL, "TYP" INTEGER);
                CREATE TABLE "WEGE" ("ID" INTEGER, "GIPFEL_ID" INTEGER, "WEG" TEXT, "GRDX" INTEGER);
                CREATE TABLE "BEGEHUNGEN" ("ID" INTEGER, "WEG_ID" INTEGER, "DATUM" TEXT, "NOTIZ" TEXT);
                CREATE TABLE "SEILSCHAFT" ("ID" INTEGER, "BEGEHUNG_ID" INTEGER, "PERSON_ID" INTEGER, "ART" INTEGER, "STIL" INTEGER);
                INSERT INTO "REGIONEN" (ID, LAND_ID, REGION) VALUES (1, 1, 'Sachsen');
                INSERT INTO "GEBIETE" (ID, REGION_ID, GEBIET) VALUES (10, 1, 'Elbsandstein');
                INSERT INTO "GIPFEL" (ID, GEBIET_ID, GIPFEL) VALUES (100, 10, 'Falkenstein');
                """
            )
        con.commit()
    finally:
        con.close()
    return path


def _use_db(db_file: Path):
    prev = getattr(backend.app.state, "db_path", None)
    backend.app.state.db_path = db_file
    backend.app.state._integrity_cache = {}
    with TestClient(backend.app) as c:
        yield c
    backend.app.state.db_path = prev
    backend.app.state._integrity_cache = {}


@pytest.fixture
def client(tmp_path):
    yield from _use_db(_create_db(tmp_path / "test_tb6.sqlite", constrained=True))


@pytest.fixture
def legacy_client(tmp_path):
    yield from _use_db(_create_db(tmp_path / "legacy_tb6.sqlite", constrained=False))


def _create_mixed_db(path: Path, extra_sql: Optional[str] = None) -> Path:
    """Seed DB plus non-owner records; extra_sql runs last (e.g. to alter the owner setup)."""
    _create_db(path, constrained=True)
    con = sqlite3.connect(path)
    try:
        con.executescript(MIXED_SQL)
        if extra_sql is not None:
            con.executescript(extra_sql)
        con.commit()
    finally:
        con.close()
    return path


@pytest.fixture
def mixed_client(tmp_path):
    yield from _use_db(_create_mixed_db(tmp_path / "mixed_tb6.sqlite"))


@pytest.fixture
def ownerless_client(tmp_path):
    yield from _use_db(
        _create_mixed_db(tmp_path / "ownerless_tb6.sqlite", 'DROP TABLE "NUTZER";')
    )


# ── Task Group 4: Isolation, Startup PRAGMA Guard & Lookup Endpoints ─────────


def test_app_has_no_migration_import():
    import sys
    # app.py must stay decoupled from migrate_to_sqlite
    assert "migrate_to_sqlite" not in backend.__dict__


def test_configurable_db_isolation_and_write_db_transaction_rollback(client):
    r = client.get("/api/gipfel")
    assert r.status_code == 200
    assert r.json()["total"] == 1
    assert r.json()["items"][0]["GIPFEL"] == "Falkenstein"

    # Verify write_db enforces FKs and rolls back on exception
    with pytest.raises(sqlite3.IntegrityError):
        with backend.write_db() as con:
            con.execute('INSERT INTO "GIPFEL" (GEBIET_ID, GIPFEL) VALUES (10, "TempSummit")')
            con.execute('INSERT INTO "GIPFEL" (GEBIET_ID, GIPFEL) VALUES (9999, "BadFK")')

    assert client.get("/api/gipfel").json()["total"] == 1


def test_legacy_unconstrained_db_blocks_writes_but_allows_reads(legacy_client):
    # Reads continue working normally
    r = legacy_client.get("/api/gipfel")
    assert r.status_code == 200
    assert r.json()["total"] == 1

    # Startup PRAGMA check cached failure -> write_db raises 503
    with pytest.raises(HTTPException) as exc_info:
        with backend.write_db():
            pass
    assert exc_info.value.status_code == 503
    assert "integrity constraints" in exc_info.value.detail


def test_new_lookup_endpoints(client):
    begart = client.get("/api/begart")
    assert begart.status_code == 200
    assert [row["ART"] for row in begart.json()] == ["V", "N"]

    begstil = client.get("/api/begstil")
    assert begstil.status_code == 200
    assert [row["STIL"] for row in begstil.json()] == ["RP", "OS"]

    gtypen = client.get("/api/gipfeltypen")
    assert gtypen.status_code == 200
    assert gtypen.json() == [{"ID": 1, "TYP": "Gipfel", "INFO": "Klettergipfel", "GIF": "g.gif"}]

    wtypen = client.get("/api/wegetypen")
    assert wtypen.status_code == 200
    assert [row["WEGTYP"] for row in wtypen.json()] == ["Kletterweg", "Boulder"]


# ── Task Group 5: Write API Create & Update Endpoints ────────────────────────


def test_legacy_unconstrained_db_returns_503_on_http_post(legacy_client):
    r = legacy_client.post("/api/gipfel", json={"GIPFEL": "Bloßstock", "GEBIET_ID": 10})
    assert r.status_code == 503
    assert "integrity constraints" in r.json()["detail"]


def test_gipfel_create_update_and_validation(client):
    # Create valid Gipfel
    r = client.post(
        "/api/gipfel",
        json={"GIPFEL": "Bloßstock", "GEBIET_ID": 10, "H": 340, "TYP": 1, "NOTIZ": "Schöner Turm"},
    )
    assert r.status_code == 201
    created = r.json()
    assert created["ID"] > 100
    assert created["GIPFEL"] == "Bloßstock"
    assert created["GEBIET"] == "Elbsandstein"
    assert created["PRIVAT"] == "F"
    assert created["INDATE"] is not None

    # Update existing Gipfel
    r_upd = client.put(
        f"/api/gipfel/{created['ID']}",
        json={"GIPFEL": "Bloßstock (neu)", "GEBIET_ID": 10, "H": 345, "TYP": 1, "PRIVAT": "T"},
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["GIPFEL"] == "Bloßstock (neu)"
    assert r_upd.json()["H"] == 345
    assert r_upd.json()["PRIVAT"] == "T"

    # Update non-existent Gipfel -> 404
    assert client.put("/api/gipfel/99999", json={"GIPFEL": "Ghost", "GEBIET_ID": 10}).status_code == 404

    # Invalid GEBIET_ID -> 422, DB unchanged
    before = client.get("/api/gipfel").json()["total"]
    assert client.post("/api/gipfel", json={"GIPFEL": "BadArea", "GEBIET_ID": 9999}).status_code == 422
    assert client.post("/api/gipfel", json={"GIPFEL": "   ", "GEBIET_ID": 10}).status_code == 422
    assert client.get("/api/gipfel").json()["total"] == before


def test_wege_create_update_and_validation(client):
    # Create valid Weg
    r = client.post(
        "/api/wege",
        json={"WEG": "Westkante", "GIPFEL_ID": 100, "GRDX": 7, "TYP": 1, "QW": 2, "CRUX": "Oben"},
    )
    assert r.status_code == 201
    created = r.json()
    assert created["ID"] > 1000
    assert created["WEG"] == "Westkante"
    assert created["GRAD_TEXT"] == "VIIa"

    # Update existing Weg
    r_upd = client.put(
        f"/api/wege/{created['ID']}",
        json={"WEG": "Westkante direkt", "GIPFEL_ID": 100, "GRDX": 8, "TYP": 1, "VAR_ZU": 1000},
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["WEG"] == "Westkante direkt"
    assert r_upd.json()["GRAD_TEXT"] == "VIIb"
    assert r_upd.json()["VAR_ZU"] == 1000

    # Non-existent -> 404
    assert client.put("/api/wege/99999", json={"WEG": "Ghost", "GIPFEL_ID": 100}).status_code == 404

    # Self-referential VAR_ZU -> 422
    assert (
        client.put(
            f"/api/wege/{created['ID']}",
            json={"WEG": "Westkante direkt", "GIPFEL_ID": 100, "VAR_ZU": created["ID"]},
        ).status_code
        == 422
    )

    # Invalid GIPFEL_ID or invalid GRDX -> 422, DB unchanged
    before = client.get("/api/wege").json()["total"]
    assert client.post("/api/wege", json={"WEG": "BadSummit", "GIPFEL_ID": 9999}).status_code == 422
    assert client.post("/api/wege", json={"WEG": "BadGrade", "GIPFEL_ID": 100, "GRDX": 999}).status_code == 422
    assert client.get("/api/wege").json()["total"] == before


def test_begehungen_atomic_create_update_and_rollback(client):
    # Create Begehung with two Seilschaft entries
    r = client.post(
        "/api/begehungen",
        json={
            "WEG_ID": 1000,
            "DATUM": "2026-09-21",
            "NOTIZ": "Perfektes Wetter",
            "seilschaft": [
                {"PERSON_ID": 1, "ART": 1, "STIL": 1, "GRDXBEG": 5, "NOTIZ": "Vorstieg"},
                {"PERSON_ID": 2, "ART": 2, "STIL": 2},
            ],
        },
    )
    assert r.status_code == 201
    created = r.json()
    assert created["ID"] > 5000
    assert len(created["BEG_GUID"]) == 32
    assert created["DATUM"] == "2026-09-21"
    assert len(created["seilschaft"]) == 2
    assert [s["PERSON_ID"] for s in created["seilschaft"]] == [1, 2]
    assert [s["STIL"] for s in created["seilschaft"]] == ["RP", "OS"]

    # Rollback on invalid Seilschaft FK leaves zero orphaned BEGEHUNGEN
    before_total = client.get("/api/begehungen").json()["total"]
    r_bad = client.post(
        "/api/begehungen",
        json={
            "WEG_ID": 1000,
            "DATUM": "2026-09-22",
            "seilschaft": [
                {"PERSON_ID": 1, "ART": 1, "STIL": 1},
                {"PERSON_ID": 9999, "ART": 1, "STIL": 1},  # invalid PERSON_ID
            ],
        },
    )
    assert r_bad.status_code == 422
    assert client.get("/api/begehungen").json()["total"] == before_total

    # Update Begehung replaces Seilschaft atomically
    r_upd = client.put(
        f"/api/begehungen/{created['ID']}",
        json={
            "WEG_ID": 1000,
            "DATUM": "2026-09-23",
            "NOTIZ": "Korrigiertes Datum",
            "seilschaft": [{"PERSON_ID": 2, "ART": 1, "STIL": 2}],
        },
    )
    assert r_upd.status_code == 200
    updated = r_upd.json()
    assert updated["DATUM"] == "2026-09-23"
    assert len(updated["seilschaft"]) == 1
    assert updated["seilschaft"][0]["PERSON_ID"] == 2

    # Rollback on failed PUT preserves prior Seilschaft
    r_upd_bad = client.put(
        f"/api/begehungen/{created['ID']}",
        json={
            "WEG_ID": 1000,
            "DATUM": "2026-09-24",
            "seilschaft": [{"PERSON_ID": 2, "ART": 999, "STIL": 2}],
        },
    )
    assert r_upd_bad.status_code == 422
    still = client.get(f"/api/begehungen/{created['ID']}").json()
    assert still["DATUM"] == "2026-09-23"
    assert len(still["seilschaft"]) == 1

    # Invalid dates -> 422
    for bad_date in ("2026/09/21", "2026-02-30", "21-09-2026", ""):
        assert (
            client.post("/api/begehungen", json={"WEG_ID": 1000, "DATUM": bad_date}).status_code
            == 422
        )

    # Non-existent PUT -> 404
    assert (
        client.put("/api/begehungen/99999", json={"WEG_ID": 1000, "DATUM": "2026-09-21"}).status_code
        == 404
    )


# ── Task Group 6: Safe Two-Step Delete Endpoints ─────────────────────────────


def test_delete_clean_records_without_dependents_and_404(client):
    # Create leaf Gipfel, Weg, and Begehung (without Seilschaft)
    g = client.post("/api/gipfel", json={"GIPFEL": "LeafGipfel", "GEBIET_ID": 10}).json()
    w = client.post("/api/wege", json={"WEG": "LeafWeg", "GIPFEL_ID": g["ID"]}).json()
    b = client.post("/api/begehungen", json={"WEG_ID": w["ID"], "DATUM": "2026-09-20"}).json()

    # Delete leaf Begehung -> 200 without force
    r_b = client.delete(f"/api/begehungen/{b['ID']}")
    assert r_b.status_code == 200
    assert r_b.json()["deleted"] == {"BEGEHUNGEN": 1}

    # Now Weg has no dependents -> 200 without force
    r_w = client.delete(f"/api/wege/{w['ID']}")
    assert r_w.status_code == 200
    assert r_w.json()["deleted"] == {"WEGE": 1}

    # Now Gipfel has no dependents -> 200 without force
    r_g = client.delete(f"/api/gipfel/{g['ID']}")
    assert r_g.status_code == 200
    assert r_g.json()["deleted"] == {"GIPFEL": 1}

    # Non-existent IDs -> 404
    assert client.delete("/api/begehungen/99999").status_code == 404
    assert client.delete("/api/wege/99999").status_code == 404
    assert client.delete("/api/gipfel/99999").status_code == 404


def test_delete_begehung_warns_on_seilschaft_then_cascades(client):
    r_warn = client.delete("/api/begehungen/5000")
    assert r_warn.status_code == 409
    assert r_warn.json()["detail"]["dependents"] == {"SEILSCHAFT": 1}
    # Record still intact
    assert client.get("/api/begehungen/5000").json()["ID"] == 5000

    r_force = client.delete("/api/begehungen/5000?force=true")
    assert r_force.status_code == 200
    assert r_force.json()["deleted"] == {"SEILSCHAFT": 1, "BEGEHUNGEN": 1}
    assert client.get("/api/begehungen/5000").json() == {}


def test_delete_weg_warns_on_children_and_var_zu_then_cascades(client):
    # Add VC tag and a variant route pointing VAR_ZU -> 1000
    with backend.write_db() as con:
        con.execute('INSERT INTO "VC" (WEG_ID, C) VALUES (1000, 1)')
    var_weg = client.post(
        "/api/wege",
        json={"WEG": "Alter Weg Variante", "GIPFEL_ID": 100, "GRDX": 5, "VAR_ZU": 1000},
    ).json()

    r_warn = client.delete("/api/wege/1000")
    assert r_warn.status_code == 409
    deps = r_warn.json()["detail"]["dependents"]
    assert deps == {"BEGEHUNGEN": 1, "SEILSCHAFT": 1, "VC": 1, "WEGE_VAR_ZU": 1}
    assert client.get("/api/wege/1000").json()["ID"] == 1000

    r_force = client.delete("/api/wege/1000?force=true")
    assert r_force.status_code == 200
    deleted = r_force.json()["deleted"]
    assert deleted["WEGE"] == 1
    assert deleted["BEGEHUNGEN"] == 1
    assert deleted["SEILSCHAFT"] == 1
    assert deleted["VC"] == 1
    assert deleted["WEGE_VAR_ZU_CLEARED"] == 1
    assert client.get("/api/wege/1000").json() == {}
    # Variant route itself remains intact with VAR_ZU cleared
    assert client.get(f"/api/wege/{var_weg['ID']}").json()["VAR_ZU"] is None


def test_delete_gipfel_warns_full_subtree_and_cascades_with_intra_summit_variant(client):
    # Add VC tag and an intra-summit variant route on Gipfel 100
    with backend.write_db() as con:
        con.execute('INSERT INTO "VC" (WEG_ID, C) VALUES (1000, 1)')
    client.post(
        "/api/wege",
        json={"WEG": "Variante auf gleichem Gipfel", "GIPFEL_ID": 100, "GRDX": 5, "VAR_ZU": 1000},
    )

    r_warn = client.delete("/api/gipfel/100")
    assert r_warn.status_code == 409
    deps = r_warn.json()["detail"]["dependents"]
    assert deps == {"WEGE": 2, "BEGEHUNGEN": 1, "SEILSCHAFT": 1, "VC": 1}
    # Nothing deleted yet
    assert client.get("/api/gipfel").json()["total"] == 1
    assert client.get("/api/wege").json()["total"] == 2
    assert client.get("/api/begehungen").json()["total"] == 1

    r_force = client.delete("/api/gipfel/100?force=true")
    assert r_force.status_code == 200
    deleted = r_force.json()["deleted"]
    assert deleted == {"SEILSCHAFT": 1, "BEGEHUNGEN": 1, "VC": 1, "WEGE": 2, "GIPFEL": 1}
    assert client.get("/api/gipfel").json()["total"] == 0
    assert client.get("/api/wege").json()["total"] == 0
    assert client.get("/api/begehungen").json()["total"] == 0


# ── Logbook owner ────────────────────────────────────────────────────────────


def _owner_con(sql: str) -> sqlite3.Connection:
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.executescript(sql)
    return con


OWNER_BASE_SQL = """
CREATE TABLE PERSONEN (ID INTEGER PRIMARY KEY, NAME TEXT, VORNAME TEXT, SPITZNAME TEXT);
INSERT INTO PERSONEN VALUES (1, 'Mustermann', 'Max', 'Maxi'), (2, 'Musterfrau', 'Erika', NULL);
"""
NUTZER_TABLE_SQL = "CREATE TABLE NUTZER (ID INTEGER PRIMARY KEY, PERSON INTEGER NOT NULL);"


def test_resolve_owner_single_record():
    con = _owner_con(OWNER_BASE_SQL + NUTZER_TABLE_SQL + "INSERT INTO NUTZER VALUES (1, 2);")
    assert backend.resolve_owner(con) == {
        "ID": 2, "VORNAME": "Erika", "NAME": "Musterfrau", "SPITZNAME": None,
    }


def test_resolve_owner_uses_lowest_nutzer_id():
    con = _owner_con(
        OWNER_BASE_SQL + NUTZER_TABLE_SQL + "INSERT INTO NUTZER VALUES (2, 2), (1, 1);"
    )
    assert backend.resolve_owner(con)["ID"] == 1


@pytest.mark.parametrize(
    "extra_sql",
    [
        "",  # NUTZER table missing
        NUTZER_TABLE_SQL,  # empty
        NUTZER_TABLE_SQL + "INSERT INTO NUTZER VALUES (1, 99), (2, 1);",  # dangling person
    ],
    ids=["missing-table", "empty", "dangling-person"],
)
def test_resolve_owner_fallback_cases(extra_sql):
    assert backend.resolve_owner(_owner_con(OWNER_BASE_SQL + extra_sql)) is None


def test_owner_ascent_filter():
    assert backend.owner_ascent_filter(None) == ("1 = 1", [])
    assert backend.owner_ascent_filter(None, successful_only=True) == ("1 = 1", [])
    sql, params = backend.owner_ascent_filter(7, id_column="s.BEGEHUNG_ID")
    assert sql.startswith("s.BEGEHUNG_ID IN") and params == [7]
    assert "VERSUCH" not in sql
    sql, _ = backend.owner_ascent_filter(7, successful_only=True)
    assert "VERSUCH = 'F'" in sql


def test_owner_endpoint(client):
    r = client.get("/api/owner")
    assert r.status_code == 200
    assert r.json() == {
        "owner": {"ID": 1, "VORNAME": "Max", "NAME": "Mustermann", "SPITZNAME": "Maxi"}
    }


def test_owner_endpoint_without_owner(ownerless_client):
    r = ownerless_client.get("/api/owner")
    assert r.status_code == 200
    assert r.json() == {"owner": None}


# ── Owner-scoped views ───────────────────────────────────────────────────────


def test_stats_count_only_owner_ascents(mixed_client):
    stats = mixed_client.get("/api/stats").json()
    # 5000 (lead), 5003 (follow) and 5005 (lead) count; 5004 is an owner attempt
    assert stats["summary"] == {
        "N_BEGEHUNGEN": 3, "N_LEAD": 2, "N_FOLLOW": 1, "N_ATTEMPTS": 1,
        "N_WEGE": 2, "N_GIPFEL": 2, "N_GEBIETE": 1,
        "ERSTE": "2023-06-01", "LETZTE": "2026-08-15",
    }
    assert stats["per_year"] == [
        {"JAHR": "2023", "N": 1, "N_LEAD": 1, "N_FOLLOW": 0},
        {"JAHR": "2025", "N": 1, "N_LEAD": 0, "N_FOLLOW": 1},
        {"JAHR": "2026", "N": 1, "N_LEAD": 1, "N_FOLLOW": 0},
    ]
    assert stats["grade_dist"] == [
        {"GRAD": "V", "N": 1, "N_LEAD": 1, "N_FOLLOW": 0},
        {"GRAD": "VIIa", "N": 2, "N_LEAD": 1, "N_FOLLOW": 1},
    ]
    assert stats["areas_visited"] == [
        {"GEBIET": "Elbsandstein", "N_BEGEHUNGEN": 3, "N_GIPFEL": 2}
    ]


def test_stats_top_partners_exclude_owner_and_foreign_ascents(mixed_client):
    # Erika: 5001 (foreign) and 5004 (owner attempt) don't count; 5003 and 5005 do,
    # even though her own entry on 5005 is an attempt.
    assert mixed_client.get("/api/stats").json()["top_partners"] == [
        {"NAME": "Erika Musterfrau", "N": 2}
    ]


def test_begehungen_list_only_owner_ascents(mixed_client):
    r = mixed_client.get("/api/begehungen").json()
    assert r["total"] == 4
    assert [(b["ID"], b["VERSUCH"]) for b in r["items"]] == [
        (5000, False), (5003, False), (5004, True), (5005, False),
    ]


def test_owner_attempt_filter():
    assert backend.owner_attempt_filter(None) == ("1 = 0", [])
    sql, params = backend.owner_attempt_filter(7)
    assert sql.startswith("b.ID IN") and "VERSUCH = 'T'" in sql and params == [7]


def test_begehungen_person_and_year_filters_stay_owner_scoped(mixed_client):
    # Erika (2) is on 5001 (foreign first ascent) and on owner ascents 5003, 5004, 5005.
    r = mixed_client.get("/api/begehungen", params={"person_id": 2}).json()
    assert r["total"] == 3 and [b["ID"] for b in r["items"]] == [5003, 5004, 5005]
    assert mixed_client.get("/api/begehungen", params={"year": 1886}).json()["total"] == 0
    r = mixed_client.get("/api/begehungen", params={"person_id": 2, "year": 2025}).json()
    assert [b["ID"] for b in r["items"]] == [5003]


def test_foreign_begehung_detail_stays_reachable(mixed_client):
    assert mixed_client.get("/api/begehungen/5001").json()["ID"] == 5001


def test_ascent_counts_only_successful_owner_ascents(mixed_client):
    personen = {p["ID"]: p["N_BEGEHUNGEN"] for p in mixed_client.get("/api/personen").json()}
    assert personen == {1: 3, 2: 2}

    gipfel = {g["ID"]: g["N_BEGEHUNGEN"] for g in mixed_client.get("/api/gipfel").json()["items"]}
    assert gipfel == {100: 1, 101: 2}
    filtered = mixed_client.get("/api/gipfel", params={"gebiet_id": 10, "search": "Teufel"}).json()
    assert [(g["ID"], g["N_BEGEHUNGEN"]) for g in filtered["items"]] == [(101, 2)]

    detail = mixed_client.get("/api/gipfel/101").json()
    assert [(w["ID"], w["N_BEGEHUNGEN"]) for w in detail["wege"]] == [(1001, 2)]

    wege = mixed_client.get("/api/wege", params={"gebiet_id": 10, "search": "Talweg"}).json()
    assert wege["total"] == 1
    assert [(w["ID"], w["N_BEGEHUNGEN"]) for w in wege["items"]] == [(1001, 2)]


def _schema_snapshot() -> list[tuple]:
    con = sqlite3.connect(backend.get_db_path())
    try:
        return con.execute("SELECT type, name, sql FROM sqlite_master ORDER BY name").fetchall()
    finally:
        con.close()


def test_weg_detail_lists_all_ascents_with_computed_eigene_flag(mixed_client):
    before = _schema_snapshot()
    begehungen = mixed_client.get("/api/wege/1001").json()["begehungen"]
    assert [(b["ID"], b["EIGENE"]) for b in begehungen] == [
        (5003, True), (5004, True), (5005, True), (5002, False), (5001, False),
    ]
    # EIGENE and the list's VERSUCH flag are computed per request, never persisted
    mixed_client.get("/api/begehungen")
    after = _schema_snapshot()
    assert after == before
    assert not any("EIGENE" in (sql or "") for _, _, sql in after)


def test_without_owner_every_endpoint_is_unscoped(ownerless_client):
    # No owner: every ascent counts, attempts included.
    c = ownerless_client
    stats = c.get("/api/stats").json()
    assert stats["summary"]["N_BEGEHUNGEN"] == 6
    assert stats["summary"]["ERSTE"] == "1886-05-01"
    assert sorted((p["NAME"], p["N"]) for p in stats["top_partners"]) == [
        ("Erika Musterfrau", 4), ("Max Mustermann", 4),
    ]
    assert c.get("/api/begehungen").json()["total"] == 6
    assert not any(b["VERSUCH"] for b in c.get("/api/begehungen").json()["items"])
    assert {p["ID"]: p["N_BEGEHUNGEN"] for p in c.get("/api/personen").json()} == {1: 4, 2: 4}
    assert {g["ID"]: g["N_BEGEHUNGEN"] for g in c.get("/api/gipfel").json()["items"]} == {
        100: 1, 101: 5,
    }
    assert [w["N_BEGEHUNGEN"] for w in c.get("/api/gipfel/101").json()["wege"]] == [5]
    assert {w["ID"]: w["N_BEGEHUNGEN"] for w in c.get("/api/wege").json()["items"]} == {
        1000: 1, 1001: 5,
    }
    assert all(b["EIGENE"] for b in c.get("/api/wege/1001").json()["begehungen"])



# ── Frontend serving (SPA fallback, missing build, preflight) ────────────────


@pytest.fixture
def frontend_dist(tmp_path, client):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><div id=root></div>", encoding="utf-8")
    (dist / "assets" / "index-abc123.js").write_text("console.log(1)", encoding="utf-8")
    (dist / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    prev = getattr(backend.app.state, "frontend_dist", None)
    backend.app.state.frontend_dist = dist
    yield dist
    backend.app.state.frontend_dist = prev


def test_root_and_client_routes_return_app_shell(client, frontend_dist):
    for path in ("/", "/wege", "/wege?gebiet=12&page=3", "/gebiete/12?gipfel=88"):
        r = client.get(path)
        assert r.status_code == 200, path
        assert '<div id=root>' in r.text
        assert r.headers["cache-control"] == "no-cache"


def test_existing_dist_files_are_served(client, frontend_dist):
    asset = client.get("/assets/index-abc123.js")
    assert asset.status_code == 200
    assert asset.text == "console.log(1)"
    assert "immutable" in asset.headers["cache-control"]
    assert client.get("/favicon.svg").text == "<svg/>"


def test_unknown_api_path_returns_json_404_not_app_shell(client, frontend_dist):
    for method in ("get", "post", "delete"):
        r = getattr(client, method)("/api/does-not-exist")
        assert r.status_code == 404, method
        assert r.json() == {"detail": "Not Found"}


def test_missing_asset_returns_404_not_app_shell(client, frontend_dist):
    for path in ("/assets/missing.js", "/foo/..%2Fassets/missing.js"):
        r = client.get(path)
        assert r.status_code == 404, path
        assert "<div id=root>" not in r.text
    with pytest.raises(HTTPException) as exc:
        backend.frontend("foo/../assets/missing.js")
    assert exc.value.status_code == 404


def test_path_traversal_outside_dist_is_rejected(client, frontend_dist, tmp_path):
    sibling = tmp_path / "dist-secret"
    sibling.mkdir()
    secret = sibling / "secret.txt"
    secret.write_text("top-secret", encoding="utf-8")

    for path in (
        "/..%2F..%2Fapp.py",
        "http://testserver//etc/passwd",
        "/%2Fetc/passwd",
        "/..%2Fdist-secret%2Fsecret.txt",
        "/wege%00.js",
    ):
        r = client.get(path)
        assert r.status_code == 404, path
        assert "top-secret" not in r.text

    for raw_path in ("/etc/passwd", str(secret), "../dist-secret/secret.txt", "wege\x00.js"):
        with pytest.raises(HTTPException) as exc:
            backend.frontend(raw_path)
        assert exc.value.status_code == 404, raw_path


def test_symlink_escaping_dist_is_rejected(client, frontend_dist, tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("outside-secret", encoding="utf-8")
    link = frontend_dist / "leak.txt"
    try:
        link.symlink_to(outside)
    except OSError:
        pytest.skip("Symlink creation requires elevated privileges on this OS")

    r = client.get("/leak.txt")
    assert r.status_code == 404
    assert "outside-secret" not in r.text


def test_missing_build_returns_503_while_api_keeps_working(client, tmp_path):
    prev = getattr(backend.app.state, "frontend_dist", None)
    backend.app.state.frontend_dist = tmp_path / "no-dist"
    try:
        r = client.get("/wege")
        assert r.status_code == 503
        assert "npm run build" in r.text
        assert client.get("/api/regionen").status_code == 200
    finally:
        backend.app.state.frontend_dist = prev


def test_frontend_build_problem_reports_missing_index(tmp_path):
    problem = backend.frontend_build_problem(tmp_path)
    assert problem is not None
    assert "index.html" in problem and "setup_env" in problem
    (tmp_path / "index.html").write_text("x", encoding="utf-8")
    assert backend.frontend_build_problem(tmp_path) is None


def test_preflight_exits_nonzero_without_build_unless_api_only(tmp_path, monkeypatch, capsys):
    dummy_db = tmp_path / "present.sqlite"
    dummy_db.write_bytes(b"")
    monkeypatch.setattr(backend.app.state, "db_path", dummy_db, raising=False)
    monkeypatch.setattr(backend.app.state, "frontend_dist", None, raising=False)
    monkeypatch.setattr(backend, "DEFAULT_FRONTEND_DIST", tmp_path / "no-dist")
    started = []
    import uvicorn

    monkeypatch.setattr(uvicorn, "run", lambda *a, **k: started.append((a, k)))

    assert backend.main([]) == 1
    assert "Frontend build not found" in capsys.readouterr().err
    assert started == []

    assert backend.main(["--api-only"]) == 0
    assert len(started) == 1


# ── Route detail grade texts, original scale, hierarchy & lazy tree ──────────


def test_weg_detail_resolves_saxon_grades_and_original_scale(client):
    # Existing route without GRDXOU / GRDXRP returns None for both texts
    base = client.get("/api/wege/1000").json()
    assert base["GRAD_TEXT"] == "V"
    assert base["GRAD_OU_TEXT"] is None
    assert base["GRAD_RP_TEXT"] is None
    assert base["SKALA"] == "sächsisch"
    assert base["SKALA_AKZ"] == "sächs."

    # POST and PUT with GRDXOU and GRDXRP return resolved grade texts
    created = client.post(
        "/api/wege",
        json={"WEG": "Südwand", "GIPFEL_ID": 100, "GRDX": 5, "GRDXOU": 7, "GRDXRP": 8, "TYP": 1},
    )
    assert created.status_code == 201
    c_body = created.json()
    assert c_body["GRAD_TEXT"] == "V"
    assert c_body["GRAD_OU_TEXT"] == "VIIa"
    assert c_body["GRAD_RP_TEXT"] == "VIIb"

    fetched = client.get(f"/api/wege/{c_body['ID']}").json()
    assert fetched["GRAD_OU_TEXT"] == "VIIa"
    assert fetched["GRAD_RP_TEXT"] == "VIIb"

    # Update setting GRDXOU=0, GRDXRP=0 (TB6's unset sentinel -> GRADE(0, NULL, NULL))
    updated = client.put(
        f"/api/wege/{c_body['ID']}",
        json={"WEG": "Südwand", "GIPFEL_ID": 100, "GRDX": 7, "GRDXOU": 0, "GRDXRP": 0, "TYP": 1},
    )
    assert updated.status_code == 200
    u_body = updated.json()
    assert u_body["GRAD_TEXT"] == "VIIa"
    assert u_body["GRAD_OU_TEXT"] is None
    assert u_body["GRAD_RP_TEXT"] is None

    # Routes with GRDO in a UIAA area vs unnamed/missing scale areas
    con = sqlite3.connect(backend.get_db_path())
    try:
        con.executescript(
            """
            INSERT INTO "GEBIETE" (ID, REGION_ID, GEBIET, SKALA, GESTEIN) VALUES
                (11, 1, 'Frankenjura', 4, 1),
                (12, 1, 'Ohne Skala', NULL, 1),
                (13, 1, 'Unbenannte Skala', 11, 1);
            INSERT INTO "GIPFEL" (ID, GEBIET_ID, GIPFEL, TYP) VALUES
                (110, 11, 'Walberla', 1),
                (120, 12, 'Fels A', 1),
                (130, 13, 'Fels B', 1);
            INSERT INTO "WEGE" (ID, GIPFEL_ID, WEG, GRDX, GRDO, TYP) VALUES
                (1100, 110, 'Riss', 7, '6-', 1),
                (1200, 120, 'Kante', 5, '4+', 1),
                (1300, 130, 'Wand', 8, '6+', 1);
            """
        )
        con.commit()
    finally:
        con.close()

    uiaa = client.get("/api/wege/1100").json()
    assert uiaa["GRDO"] == "6-"
    assert uiaa["SKALA"] == "UIAA"
    assert uiaa["SKALA_AKZ"] == "UIAA"

    no_scale = client.get("/api/wege/1200").json()
    assert no_scale["GRDO"] == "4+"
    assert no_scale["SKALA"] is None
    assert no_scale["SKALA_AKZ"] is None

    unnamed_scale = client.get("/api/wege/1300").json()
    assert unnamed_scale["GRDO"] == "6+"
    assert unnamed_scale["SKALA"] is None
    assert unnamed_scale["SKALA_AKZ"] is None


def _seed_hierarchy_db():
    con = sqlite3.connect(backend.get_db_path())
    try:
        con.executescript(
            """
            INSERT INTO "LAND" (ID, NKZ, LAND) VALUES
                (2, 'CZ', 'Tschechische Republik'),
                (3, 'AFG', 'Afghanistan');
            INSERT INTO "REGIONEN" (ID, LAND_ID, REGION) VALUES
                (2, 1, 'Franken'),
                (3, 2, 'Adersbach');
            INSERT INTO "GEBIETE" (ID, REGION_ID, GEBIET, SKALA, GESTEIN) VALUES
                (20, 2, 'Nördlicher Frankenjura', 4, 1),
                (30, 3, 'Felsenstadt', 11, 1);
            INSERT INTO "GIPFELGRUPPEN" (ID, GEBIET_ID, GRUPPE) VALUES
                (50, 10, 'Hirschgrund');
            INSERT INTO "GIPFEL" (ID, GEBIET_ID, GRUPPE_ID, GIPFEL, TYP) VALUES
                (101, 10, 50, 'Honigstein', 1),
                (200, 20, NULL, 'Walberla', 1),
                (300, 30, NULL, 'Bürgermeister', 1);
            INSERT INTO "WEGE" (ID, GIPFEL_ID, WEG, GRDX, QW, TYP) VALUES
                (1001, 101, 'Südkante', 8, 2, 1),
                (2000, 200, 'Frankenriss', 7, 1, 1),
                (3000, 300, 'Talseite', 5, -1, 1);
            INSERT INTO "VC" (ID, WEG_ID, C) VALUES (1, 1001, 1);
            INSERT INTO "VS" (ID, WEG_ID, S) VALUES (1, 1001, 1);
            """
        )
        con.commit()
    finally:
        con.close()


def test_hierarchy_lookups_and_wege_filters(client):
    _seed_hierarchy_db()

    # Empty countries remain available for parent selection and population.
    laender = client.get("/api/laender").json()
    assert [(l["ID"], l["LAND"], l["NKZ"]) for l in laender] == [
        (3, "Afghanistan", "AFG"),
        (1, "Deutschland", "D"),
        (2, "Tschechische Republik", "CZ"),
    ]

    # /api/regionen returns LAND_ID and supports land_id filter
    all_reg = client.get("/api/regionen").json()
    assert all("LAND_ID" in r for r in all_reg)
    de_reg = client.get("/api/regionen", params={"land_id": 1}).json()
    assert [r["ID"] for r in de_reg] == [2, 1]  # Franken, Sachsen

    # /api/gebiete returns LAND_ID/LAND and supports land_id + region_id filters
    cz_geb = client.get("/api/gebiete", params={"land_id": 2}).json()
    assert [(g["ID"], g["LAND_ID"], g["LAND"]) for g in cz_geb] == [(30, 2, "Tschechische Republik")]

    # /api/wege filters by land_id, region_id, gruppe_id and orders by hierarchy
    all_wege = client.get("/api/wege").json()
    assert [w["ID"] for w in all_wege["items"]] == [2000, 1001, 1000, 3000]
    assert all_wege["items"][1]["GRUPPE"] == "Hirschgrund"
    assert all_wege["items"][2]["GRUPPE"] is None

    by_land = client.get("/api/wege", params={"land_id": 2}).json()
    assert [w["ID"] for w in by_land["items"]] == [3000]

    by_region = client.get("/api/wege", params={"region_id": 2}).json()
    assert [w["ID"] for w in by_region["items"]] == [2000]

    by_group = client.get("/api/wege", params={"gruppe_id": 50}).json()
    assert [w["ID"] for w in by_group["items"]] == [1001]


def test_wege_tree_lazy_levels_and_pruning(client):
    _seed_hierarchy_db()

    # Unfiltered root includes empty countries so the hierarchy can be populated.
    root = client.get("/api/wege/tree").json()
    assert root == {
        "level": "land",
        "items": [
            {"ID": 3, "LAND": "Afghanistan", "N_WEGE": 0},
            {"ID": 1, "LAND": "Deutschland", "N_WEGE": 3},
            {"ID": 2, "LAND": "Tschechische Republik", "N_WEGE": 1},
        ],
    }

    # Grade filter prunes non-matching countries (Tschechische Republik only has GRDX=5)
    pruned = client.get("/api/wege/tree", params={"level": "land", "grdx_min": 7}).json()
    assert pruned == {"level": "land", "items": [{"ID": 1, "LAND": "Deutschland", "N_WEGE": 2}]}

    # level=region under Deutschland
    regs = client.get("/api/wege/tree", params={"level": "region", "parent_id": 1}).json()
    assert regs == {
        "level": "region",
        "items": [
            {"ID": 2, "REGION": "Franken", "N_WEGE": 1},
            {"ID": 1, "REGION": "Sachsen", "N_WEGE": 2},
        ],
    }

    # level=gebiet under Sachsen
    gebs = client.get("/api/wege/tree", params={"level": "gebiet", "parent_id": 1}).json()
    assert gebs == {
        "level": "gebiet",
        "items": [{"ID": 10, "GEBIET": "Elbsandstein", "N_WEGE": 2}],
    }

    # level=gebiet_children separates Gipfelgruppen and ungrouped summits
    children = client.get("/api/wege/tree", params={"level": "gebiet_children", "parent_id": 10}).json()
    assert children == {
        "level": "gebiet_children",
        "gruppen": [{"ID": 50, "GRUPPE": "Hirschgrund", "N_GIPFEL": 1, "N_WEGE": 1}],
        "gipfel": [{"ID": 100, "GIPFEL": "Falkenstein", "NAME2": None, "N_WEGE": 1}],
    }

    # level=gruppe_gipfel returns grouped summits
    grp_summits = client.get("/api/wege/tree", params={"level": "gruppe_gipfel", "parent_id": 50}).json()
    assert grp_summits == {
        "level": "gruppe_gipfel",
        "items": [{"ID": 101, "GIPFEL": "Honigstein", "NAME2": None, "N_WEGE": 1}],
    }

    # level=wege returns routes with grade, quality, tags, and owner ascent count
    wege = client.get("/api/wege/tree", params={"level": "wege", "parent_id": 101}).json()
    assert wege["level"] == "wege"
    assert len(wege["items"]) == 1
    w = wege["items"][0]
    assert (w["ID"], w["WEG"], w["GRAD_TEXT"], w["QW"], w["CHARAKTER"], w["SICHERUNG"], w["N_BEGEHUNGEN"]) == (
        1001, "Südkante", "VIIb", 2, "Riss", "Ring", 0,
    )

    # Search filter matches Gipfelgruppe name too
    by_grp_search = client.get("/api/wege/tree", params={"level": "land", "search": "Hirsch"}).json()
    assert by_grp_search == {"level": "land", "items": [{"ID": 1, "LAND": "Deutschland", "N_WEGE": 1}]}

    # Validation errors -> 422
    assert client.get("/api/wege/tree", params={"level": "bogus"}).status_code == 422
    assert client.get("/api/wege/tree", params={"level": "region"}).status_code == 422


def test_only_mine_filter_includes_attempts_and_prunes_tree(client):
    _seed_hierarchy_db()
    # Seeded state:
    # - Weg 1000 (Falkenstein, DE/Sachsen/Elbsandstein): has owner successful ascent 5000 (from SEED_SQL)
    # - Weg 1001 (Honigstein, group 50, DE/Sachsen/Elbsandstein): add owner attempt-only ascent (VERSUCH='T')
    # - Weg 2000 (Walberla, DE/Franken/Nördlicher Frankenjura): add third-party-only ascent (person 2)
    # - Weg 3000 (Bürgermeister, CZ/Adersbach/Felsenstadt): no ascents at all
    con = sqlite3.connect(backend.get_db_path())
    try:
        con.executescript(
            """
            INSERT INTO "BEGEHUNGEN" (ID, WEG_ID, DATUM) VALUES
                (6001, 1001, '2025-05-01'),
                (6002, 2000, '1920-07-04');
            INSERT INTO "SEILSCHAFT" (ID, BEGEHUNG_ID, PERSON_ID, ART, STIL, VERSUCH, V) VALUES
                (6101, 6001, 1, 1, 1, 'T', 'T'),
                (6102, 6002, 2, 1, 1, 'F', 'T');
            """
        )
        con.commit()
    finally:
        con.close()

    # Flat list: only_mine includes 1000 (successful) and 1001 (attempt-only), excludes 2000 & 3000
    mine_list = client.get("/api/wege", params={"only_mine": "true"}).json()
    assert mine_list["total"] == 2
    assert [(w["ID"], w["N_BEGEHUNGEN"]) for w in mine_list["items"]] == [(1001, 0), (1000, 1)]

    # Tree root: CZ pruned completely, DE has N_WEGE == 2 matching flat list total
    tree_land = client.get("/api/wege/tree", params={"level": "land", "only_mine": "true"}).json()
    assert tree_land == {"level": "land", "items": [{"ID": 1, "LAND": "Deutschland", "N_WEGE": 2}]}
    assert sum(i["N_WEGE"] for i in tree_land["items"]) == mine_list["total"]

    # Tree region: Franken (only third-party ascent) is pruned; Sachsen stays
    tree_reg = client.get("/api/wege/tree", params={"level": "region", "parent_id": 1, "only_mine": "true"}).json()
    assert tree_reg == {"level": "region", "items": [{"ID": 1, "REGION": "Sachsen", "N_WEGE": 2}]}

    # Tree gebiet_children & wege: attempt-only route 1001 stays visible with N_BEGEHUNGEN == 0
    tree_children = client.get(
        "/api/wege/tree", params={"level": "gebiet_children", "parent_id": 10, "only_mine": "true"}
    ).json()
    assert [g["ID"] for g in tree_children["gruppen"]] == [50]
    assert [g["ID"] for g in tree_children["gipfel"]] == [100]

    tree_wege = client.get(
        "/api/wege/tree", params={"level": "wege", "parent_id": 101, "only_mine": "true"}
    ).json()
    assert [(w["ID"], w["N_BEGEHUNGEN"]) for w in tree_wege["items"]] == [(1001, 0)]


def test_only_mine_falls_back_to_unscoped_without_owner(ownerless_client):
    # Without NUTZER, only_mine=true behaves as unscoped (returns all routes)
    all_list = ownerless_client.get("/api/wege").json()
    mine_list = ownerless_client.get("/api/wege", params={"only_mine": "true"}).json()
    assert mine_list["total"] == all_list["total"]
    tree_all = ownerless_client.get("/api/wege/tree", params={"level": "land"}).json()
    tree_mine = ownerless_client.get("/api/wege/tree", params={"level": "land", "only_mine": "true"}).json()
    assert tree_mine == tree_all


@pytest.mark.parametrize("lookup", ["present", "missing_column", "missing_table"])
def test_hierarchy_metadata_preserves_ratings_ids_and_children(client, lookup):
    _seed_hierarchy_db()
    with sqlite3.connect(backend.get_db_path()) as con:
        con.executescript("""
            ALTER TABLE REGIONEN ADD COLUMN B TEXT;
            ALTER TABLE GEBIETE ADD COLUMN Q INTEGER;
            ALTER TABLE GIPFELGRUPPEN ADD COLUMN QGR INTEGER;
            ALTER TABLE GIPFELGRUPPEN ADD COLUMN KINDFGR INTEGER;
            ALTER TABLE GIPFELGRUPPEN ADD COLUMN B TEXT;
            UPDATE REGIONEN SET B = 'T' WHERE ID = 1;
            UPDATE GEBIETE SET Q = 0, B = 'T' WHERE ID = 10;
            UPDATE GIPFELGRUPPEN SET QGR = 2, KINDFGR = 0, B = 'T' WHERE ID = 50;
        """)
        if lookup == "present":
            con.executescript("CREATE TABLE Q (ID INTEGER PRIMARY KEY, K_HINT TEXT); INSERT INTO Q VALUES (0, 'Kinder möglich');")
        elif lookup == "missing_column":
            con.execute("CREATE TABLE Q (ID INTEGER PRIMARY KEY)")
    region = client.get("/api/regionen/1").json()
    area = client.get("/api/gebiete/10").json()
    group = client.get("/api/gipfelgruppen/50").json()
    assert region["B"] == area["B"] == group["B"] == "T"
    assert (area["Q"], area["GESTEIN_ID"], area["SKALA_ID"]) == (0, 1, 1)
    assert (area["GESTEIN"], area["SKALA"]) == ("Sandstein", "sächsisch")
    assert (group["QGR"], group["KINDFGR"]) == (2, 0)
    assert group["KINDFGR_HINT"] == ("Kinder möglich" if lookup == "present" else None)
    assert region["gebiete"][0]["ID"] == 10
    assert area["gruppen"][0]["ID"] == 50
    assert group["gipfel"][0]["ID"] == 101
    assert (group["LAND_ID"], group["REGION_ID"], group["GEBIET_ID"]) == (1, 1, 10)


def test_hierarchy_metadata_missing_optional_columns(client):
    _seed_hierarchy_db()
    assert client.get("/api/regionen/1").json()["B"] is None
    assert client.get("/api/gebiete/10").json()["Q"] is None
    group = client.get("/api/gipfelgruppen/50").json()
    assert all(group[field] is None for field in ("QGR", "KINDFGR", "KINDFGR_HINT", "B"))


@pytest.mark.parametrize("status, expected", [(0, None), (2, "zeitweilig"), (99, None)])
def test_gipfel_metadata_raw_closures_and_zero_values(client, status, expected):
    with sqlite3.connect(backend.get_db_path()) as con:
        con.executescript("""
            ALTER TABLE GIPFEL ADD COLUMN KINDF INTEGER;
            ALTER TABLE GIPFEL ADD COLUMN STATUS INTEGER;
            ALTER TABLE GIPFEL ADD COLUMN SPERRDATAB INTEGER;
            ALTER TABLE GIPFEL ADD COLUMN SPERRDATBIS INTEGER;
            CREATE TABLE Q (ID INTEGER PRIMARY KEY, K_HINT TEXT);
            INSERT INTO Q VALUES (0, 'Kinder möglich');
        """)
        con.execute("""UPDATE GIPFEL SET NAME2 = 'Zweiter Name', QG = 0, KINDF = 0,
                    STATUS = ?, SPERRDATAB = 46, SPERRDATBIS = 45, GPS_B = 0, GPS_L = 14,
                    B = 'T', X = 'T', PRIVAT = 'T' WHERE ID = 100""", (status,))
    response = client.get("/api/gipfel/100")
    assert response.status_code == 200
    g = response.json()
    assert (g["KINDF"], g["KINDF_HINT"], g["QG"]) == (0, "Kinder möglich", 0)
    assert (g["STATUS"], g["STATUS_TEXT"], g["SPERRDATAB"], g["SPERRDATBIS"]) == (status, expected, 46, 45)
    assert (g["NAME2"], g["TYP"], g["GIPFELTYP"], g["GPS_B"], g["GPS_L"]) == ("Zweiter Name", 1, "Gipfel", 0, 14)
    assert (g["B"], g["X"], g["PRIVAT"]) == ("T", "T", "T")
    assert g["wege"][0]["ID"] == 1000


@pytest.mark.parametrize("lookup", ["missing_table", "missing_column"])
def test_gipfel_metadata_missing_lookup(client, lookup):
    with sqlite3.connect(backend.get_db_path()) as con:
        con.executescript("""
            ALTER TABLE GIPFEL ADD COLUMN KINDF INTEGER;
            ALTER TABLE GIPFEL ADD COLUMN STATUS INTEGER;
            UPDATE GIPFEL SET KINDF = 0, STATUS = 2 WHERE ID = 100;
            DROP TABLE STATUS;
        """)
        if lookup == "missing_column":
            con.execute("CREATE TABLE STATUS (ID INTEGER PRIMARY KEY)")
            con.execute("CREATE TABLE Q (ID INTEGER PRIMARY KEY)")
    g = client.get("/api/gipfel/100").json()
    assert (g["KINDF"], g["STATUS"]) == (0, 2)
    assert g["KINDF_HINT"] is None and g["STATUS_TEXT"] is None


def test_gipfel_metadata_missing_optional_columns(client):
    g = client.get("/api/gipfel/100").json()
    assert all(g[field] is None for field in ("KINDF", "KINDF_HINT", "STATUS", "STATUS_TEXT", "SPERRDATAB", "SPERRDATBIS"))
    assert client.get("/api/gipfel/999999").json() == {}


@pytest.mark.parametrize("gez", [None, 0, 17])
def test_begehung_detail_historical_metadata_and_participant_notes(client, gez):
    with sqlite3.connect(backend.get_db_path()) as con:
        con.executescript("""
            ALTER TABLE BEGEHUNGEN ADD COLUMN GEZ INTEGER;
            ALTER TABLE BEGEHUNGEN ADD COLUMN DU_TEXT TEXT;
            UPDATE SEILSCHAFT SET NOTIZ = 'Partnernotiz' WHERE ID = 9000;
        """)
        con.execute("UPDATE BEGEHUNGEN SET GEZ = ?, DU = 'T', DU_TEXT = 'Sommer 1917' WHERE ID = 5000", (gez,))
    b = client.get("/api/begehungen/5000").json()
    assert (b["GEZ"], b["DU"], b["DU_TEXT"], b["DATUM"]) == (gez, "T", "Sommer 1917", "2026-08-15")
    assert b["seilschaft"][0]["NOTIZ"] == "Partnernotiz"
    assert b["seilschaft"][0]["ART"] == "V"


@pytest.mark.parametrize("missing_grdo", [False, True])
def test_begehungen_original_grade_preserves_filters_and_orders(mixed_client, missing_grdo):
    with sqlite3.connect(backend.get_db_path()) as con:
        if missing_grdo:
            con.execute("ALTER TABLE WEGE DROP COLUMN GRDO")
        else:
            con.execute("UPDATE WEGE SET GRDO = '4-'")
        con.execute("UPDATE BEGEHUNGEN SET DATUM = '2026-08-15', POSNR = 1 WHERE ID = 5003")
        con.execute("UPDATE BEGEHUNGEN SET POSNR = 2 WHERE ID = 5000")
    flat = mixed_client.get("/api/begehungen", params={"person_id": 1, "year": 2026}).json()
    assert flat["total"] == 2
    assert [b["ID"] for b in flat["items"]] == [5003, 5000]
    day = mixed_client.get("/api/begehungen/zeit/2026/8/15", params={"person_id": 1}).json()
    assert [b["ID"] for b in day["items"]] == [5003, 5000]
    assert all(b["GRDO"] == (None if missing_grdo else "4-") for b in flat["items"] + day["items"])
    assert mixed_client.get("/api/begehungen/5000").json()["GEZ"] is None
    assert mixed_client.get("/api/begehungen/5000").json()["DU_TEXT"] is None
    assert mixed_client.get("/api/begehungen/999999").json() == {}


def test_owner_ascent_counters_global_live_history(mixed_client):
    def counters(beg_id):
        b = mixed_client.get(f"/api/begehungen/{beg_id}").json()
        return b["OWNER_BEG_NR"], b["OWNER_VORSTIEG_NR"]

    assert counters(5005) == (1, 1)  # partner's attempt does not change owner's success
    assert counters(5004) == (None, None)  # owner's attempt
    assert counters(5003) == (2, 1)  # successful follow, not a second lead
    assert counters(5000) == (3, 2)
    assert counters(5001) == counters(5002) == (None, None)
    with sqlite3.connect(backend.get_db_path()) as con:
        con.executescript("""
            UPDATE BEGEHUNGEN SET DATUM = '2026-08-15', POSNR = 1 WHERE ID = 5003;
            UPDATE BEGEHUNGEN SET POSNR = 1 WHERE ID = 5000;
            INSERT INTO SEILSCHAFT (ID, BEGEHUNG_ID, PERSON_ID, ART, VERSUCH)
                VALUES (9999, 5000, 1, 1, 'F');
        """)
    assert counters(5000) == (2, 2)  # tie breaks by ascent ID, duplicate owner counted once
    assert counters(5003) == (3, 2)
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute("UPDATE BEGEHUNGEN SET POSNR = NULL WHERE ID = 5000")
        con.execute("UPDATE SEILSCHAFT SET ART = 2 WHERE BEGEHUNG_ID = 5005 AND PERSON_ID = 1")
    assert counters(5003) == (2, 0)
    assert counters(5000) == (3, 1)  # null position last, live role change affects earlier lead count
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute("ALTER TABLE BEGEHUNGEN DROP COLUMN POSNR")
    assert counters(5000) == (2, 1)  # missing position column uses ID
    assert counters(5003) == (3, 1)


@pytest.mark.parametrize("datum", [None, "", "um 1940", "2026-02-30", "2026-13-01", "0000-01-01"])
def test_owner_counters_exclude_invalid_or_undated_ascents(client, datum):
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute("UPDATE BEGEHUNGEN SET DATUM = ? WHERE ID = 5000", (datum,))
    b = client.get("/api/begehungen/5000").json()
    assert b["OWNER_BEG_NR"] is None and b["OWNER_VORSTIEG_NR"] is None


def test_owner_counters_ownerless(ownerless_client):
    b = ownerless_client.get("/api/begehungen/5000").json()
    assert b["OWNER_BEG_NR"] is None and b["OWNER_VORSTIEG_NR"] is None


def test_owner_counters_follow_before_any_lead(client):
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute("UPDATE SEILSCHAFT SET ART = 2 WHERE PERSON_ID = 1")
    b = client.get("/api/begehungen/5000").json()
    assert (b["OWNER_BEG_NR"], b["OWNER_VORSTIEG_NR"]) == (1, 0)


def test_gipfel_owner_progress_repeats_day_order_and_undated(mixed_client):
    def progress(gipfel_id):
        g = mixed_client.get(f"/api/gipfel/{gipfel_id}").json()
        return g["OWNER_GIPFEL_NR"], g["OWNER_N_BEGEHUNGEN"]

    assert progress(101) == (1, 2)
    assert progress(100) == (2, 1)
    with sqlite3.connect(backend.get_db_path()) as con:
        con.executescript("""
            UPDATE BEGEHUNGEN SET DATUM = '2023-06-01', POSNR = 1 WHERE ID = 5000;
            UPDATE BEGEHUNGEN SET POSNR = 2 WHERE ID = 5005;
            INSERT INTO SEILSCHAFT (ID, BEGEHUNG_ID, PERSON_ID, ART, VERSUCH)
                VALUES (9999, 5000, 1, 1, 'F');
        """)
    assert progress(100) == (1, 1)  # same-day discovery uses position and deduplicates owner entries
    assert progress(101) == (2, 2)  # repeat success never creates another summit ordinal
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute("UPDATE BEGEHUNGEN SET DATUM = NULL WHERE ID IN (5005, 5003)")
    assert progress(101) == (None, 2)  # undated successes still count
    assert progress(100) == (1, 1)
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute("UPDATE SEILSCHAFT SET VERSUCH = 'T' WHERE BEGEHUNG_ID = 5000 AND PERSON_ID = 1")
    assert progress(100) == (None, 0)


def test_gipfel_owner_progress_ownerless(ownerless_client):
    g = ownerless_client.get("/api/gipfel/100").json()
    assert g["OWNER_GIPFEL_NR"] is None and g["OWNER_N_BEGEHUNGEN"] is None


def test_hierarchy_detail_endpoints_and_ancestors(client):
    _seed_hierarchy_db()
    con = sqlite3.connect(backend.get_db_path())
    try:
        con.execute("UPDATE REGIONEN SET NOTIZ = 'Sandsteinregion' WHERE ID = 1")
        con.execute("UPDATE GIPFELGRUPPEN SET NOTIZ = 'Schattig' WHERE ID = 50")
        # Add an owner attempt + a third-party ascent on Weg 1001; neither should inflate N_BEGEHUNGEN
        con.executescript(
            """
            INSERT INTO "BEGEHUNGEN" (ID, WEG_ID, DATUM) VALUES
                (6010, 1001, '2025-06-01'),
                (6011, 1001, '1910-08-01');
            INSERT INTO "SEILSCHAFT" (ID, BEGEHUNG_ID, PERSON_ID, ART, STIL, VERSUCH, V) VALUES
                (6110, 6010, 1, 1, 1, 'T', 'T'),
                (6111, 6011, 2, 1, 1, 'F', 'T');
            """
        )
        con.commit()
    finally:
        con.close()

    # Land detail
    land = client.get("/api/laender/1").json()
    assert (land["ID"], land["LAND"], land["NKZ"]) == (1, "Deutschland", "D")
    assert (land["N_REGIONEN"], land["N_GEBIETE"], land["N_GIPFEL"], land["N_WEGE"], land["N_BEGEHUNGEN"]) == (
        2, 2, 3, 3, 1,
    )
    assert [(r["ID"], r["REGION"], r["N_GEBIETE"], r["N_WEGE"]) for r in land["regionen"]] == [
        (2, "Franken", 1, 1),
        (1, "Sachsen", 1, 2),
    ]

    # Region detail
    reg = client.get("/api/regionen/1").json()
    assert (reg["ID"], reg["REGION"], reg["NOTIZ"], reg["LAND_ID"], reg["LAND"]) == (
        1, "Sachsen", "Sandsteinregion", 1, "Deutschland",
    )
    assert (reg["N_GEBIETE"], reg["N_GIPFEL"], reg["N_WEGE"], reg["N_BEGEHUNGEN"]) == (1, 2, 2, 1)
    assert [(g["ID"], g["GEBIET"], g["N_GIPFEL"], g["N_WEGE"]) for g in reg["gebiete"]] == [
        (10, "Elbsandstein", 2, 2),
    ]

    # Gebiet detail (separates gruppen and ungrouped gipfel)
    geb = client.get("/api/gebiete/10").json()
    assert (geb["ID"], geb["GEBIET"], geb["GESTEIN"], geb["SKALA"], geb["REGION_ID"], geb["LAND_ID"], geb["LAND"]) == (
        10, "Elbsandstein", "Sandstein", "sächsisch", 1, 1, "Deutschland",
    )
    assert (geb["N_GRUPPEN"], geb["N_GIPFEL"], geb["N_WEGE"], geb["N_BEGEHUNGEN"]) == (1, 2, 2, 1)
    assert [(gr["ID"], gr["GRUPPE"], gr["N_GIPFEL"], gr["N_WEGE"]) for gr in geb["gruppen"]] == [
        (50, "Hirschgrund", 1, 1),
    ]
    assert [(gp["ID"], gp["GIPFEL"], gp["N_WEGE"], gp["N_BEGEHUNGEN"]) for gp in geb["gipfel"]] == [
        (100, "Falkenstein", 1, 1),
    ]

    # Gipfelgruppe detail
    grp = client.get("/api/gipfelgruppen/50").json()
    assert (
        grp["ID"], grp["GRUPPE"], grp["NOTIZ"],
        grp["GEBIET_ID"], grp["GEBIET"], grp["REGION_ID"], grp["REGION"], grp["LAND_ID"], grp["LAND"],
    ) == (50, "Hirschgrund", "Schattig", 10, "Elbsandstein", 1, "Sachsen", 1, "Deutschland")
    assert (grp["N_GIPFEL"], grp["N_WEGE"], grp["N_BEGEHUNGEN"]) == (1, 1, 0)
    assert [(gp["ID"], gp["GIPFEL"], gp["N_WEGE"], gp["N_BEGEHUNGEN"]) for gp in grp["gipfel"]] == [
        (101, "Honigstein", 1, 0),
    ]

    # Gipfel & Weg detail include full ancestor metadata for breadcrumb reconstruction
    g_grouped = client.get("/api/gipfel/101").json()
    assert (
        g_grouped["LAND_ID"], g_grouped["LAND"], g_grouped["REGION_ID"], g_grouped["REGION"],
        g_grouped["GEBIET_ID"], g_grouped["GEBIET"], g_grouped["GRUPPE_ID"], g_grouped["GRUPPE"],
    ) == (1, "Deutschland", 1, "Sachsen", 10, "Elbsandstein", 50, "Hirschgrund")
    assert g_grouped["wege"][0]["QW"] == 2

    g_ungrouped = client.get("/api/gipfel/100").json()
    assert g_ungrouped["GRUPPE_ID"] is None and g_ungrouped["GRUPPE"] is None

    w_grouped = client.get("/api/wege/1001").json()
    assert (
        w_grouped["LAND_ID"], w_grouped["LAND"], w_grouped["REGION_ID"], w_grouped["REGION"],
        w_grouped["GEBIET_ID"], w_grouped["GEBIET"], w_grouped["GRUPPE_ID"], w_grouped["GRUPPE"],
    ) == (1, "Deutschland", 1, "Sachsen", 10, "Elbsandstein", 50, "Hirschgrund")

    # Missing IDs return {}
    for url in ("/api/laender/99999", "/api/regionen/99999", "/api/gebiete/99999", "/api/gipfelgruppen/99999"):
        r = client.get(url)
        assert r.status_code == 200 and r.json() == {}, url


def test_openapi_title_is_tourenbuch_light(client):
    r = client.get("/openapi.json")
    assert r.status_code == 200
    assert r.json()["info"]["title"] == "Tourenbuch light"


def test_app_help_exits_zero_and_documents_db_env(capsys):
    with pytest.raises(SystemExit) as exc:
        backend.main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "usage: app.py" in out
    assert "--api-only" in out
    assert "--host" in out
    assert "--port" in out
    assert "--no-reload" in out
    assert "TB_DB_PATH" in out


def test_app_cli_host_port_and_no_reload_options(tmp_path: Path, monkeypatch):
    dummy_db = tmp_path / "present.sqlite"
    dummy_db.write_bytes(b"")
    monkeypatch.setattr(backend.app.state, "db_path", dummy_db, raising=False)

    calls: list[tuple[tuple, dict]] = []
    import uvicorn

    monkeypatch.setattr(uvicorn, "run", lambda *a, **k: calls.append((a, k)))

    assert backend.main(["--api-only"]) == 0
    assert calls[-1] == (("app:app",), {"host": "0.0.0.0", "port": 8000, "reload": True})

    assert backend.main(["--api-only", "--host", "127.0.0.1", "--port", "8123", "--no-reload"]) == 0
    assert calls[-1] == ((backend.app,), {"host": "127.0.0.1", "port": 8123, "reload": False})

    backend.run_server(host="127.0.0.1", port=9001, reload=False)
    assert calls[-1] == ((backend.app,), {"host": "127.0.0.1", "port": 9001, "reload": False})


def test_missing_db_returns_503_on_read_and_write_without_creating_file(tmp_path: Path):
    missing_db = tmp_path / "does_not_exist.sqlite"
    prev_db = getattr(backend.app.state, "db_path", None)
    backend.app.state.db_path = missing_db
    backend.app.state._integrity_cache = {}
    try:
        with TestClient(backend.app) as c:
            for url in ("/api/stats", "/api/wege"):
                r = c.get(url)
                assert r.status_code == 503
                assert "init_db.py" in r.json()["detail"]
                assert str(missing_db) in r.json()["detail"]

            w = c.post("/api/gipfel", json={"GEBIET_ID": 10, "GIPFEL": "Falkenstein"})
            assert w.status_code == 503
            assert "init_db.py" in w.json()["detail"]
            assert str(missing_db) in w.json()["detail"]

        assert not missing_db.exists()
    finally:
        backend.app.state.db_path = prev_db
        backend.app.state._integrity_cache = {}


def test_read_request_supports_database_path_with_spaces(tmp_path: Path):
    spaced_dir = tmp_path / "my climbing folder"
    spaced_dir.mkdir(parents=True)
    db_path = spaced_dir / "TB6 test db.sqlite"
    con = sqlite3.connect(db_path)
    try:
        con.executescript(CONSTRAINED_SCHEMA)
        con.execute('INSERT INTO "GRADE" ("GRDX", "GRD", "GRDR") VALUES (1, \'1\', \'I\')')
        con.commit()
    finally:
        con.close()

    prev_db = getattr(backend.app.state, "db_path", None)
    backend.app.state.db_path = db_path
    backend.app.state._integrity_cache = {}
    try:
        with TestClient(backend.app) as c:
            r = c.get("/api/grade_lookup")
            assert r.status_code == 200
            assert r.json() == [{"GRDX": 1, "GRD": "1", "GRDR": "I"}]
    finally:
        backend.app.state.db_path = prev_db
        backend.app.state._integrity_cache = {}


@pytest.mark.parametrize("argv", [[], ["--api-only"]])
def test_app_main_fails_fast_when_database_missing_without_creating_file(
    tmp_path: Path, argv: list[str], capsys
):
    missing_db = tmp_path / "missing_startup.sqlite"
    prev_db = getattr(backend.app.state, "db_path", None)
    backend.app.state.db_path = missing_db
    try:
        rc = backend.main(argv)
        assert rc == 1
        err = capsys.readouterr().err
        assert "init_db.py" in err
        assert str(missing_db) in err
        assert not missing_db.exists()
    finally:
        backend.app.state.db_path = prev_db


# ── Database Backup & Restore API ────────────────────────────────────────────


def test_backup_status_present_and_missing(tmp_path: Path):
    missing_db = tmp_path / "missing.sqlite"
    prev_db = getattr(backend.app.state, "db_path", None)
    backend.app.state.db_path = missing_db
    backend.app.state._integrity_cache = {}
    try:
        with TestClient(backend.app) as c:
            r = c.get("/api/backup/status")
            assert r.status_code == 200
            data = r.json()
            assert data["exists"] is False
            assert data["filename"] == "missing.sqlite"
            assert data["previous"]["exists"] is False
            assert not missing_db.exists()

        _create_db(missing_db, constrained=True)
        with TestClient(backend.app) as c:
            r = c.get("/api/backup/status")
            assert r.status_code == 200
            data = r.json()
            assert data["exists"] is True
            assert data["writable_schema"] is True
            assert data["size_bytes"] > 0
            assert data["modified_at"].endswith("Z")
            assert data["counts"] == {"gebiete": 1, "gipfel": 1, "wege": 1, "begehungen": 1}
            assert data["previous"]["exists"] is False
    finally:
        backend.app.state.db_path = prev_db
        backend.app.state._integrity_cache = {}


def test_backup_download_zip_sqlite_and_errors(client, tmp_path: Path):
    import hashlib
    import io
    import json
    import zipfile

    # Default format: zip with manifest.json
    r_zip = client.get("/api/backup")
    assert r_zip.status_code == 200
    assert r_zip.headers["cache-control"] == "no-store"
    assert ".sqlite.zip" in r_zip.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(r_zip.content), "r") as zf:
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        db_bytes = zf.read(manifest["database_file"])
        assert manifest["sha256"] == hashlib.sha256(db_bytes).hexdigest()
        assert manifest["counts"] == {"gebiete": 1, "gipfel": 1, "wege": 1, "begehungen": 1}

    # Explicit raw sqlite format
    r_sql = client.get("/api/backup", params={"format": "sqlite"})
    assert r_sql.status_code == 200
    assert r_sql.headers["cache-control"] == "no-store"
    assert ".sqlite" in r_sql.headers["content-disposition"]
    assert ".sqlite.zip" not in r_sql.headers["content-disposition"]
    assert r_sql.content[:16] == b"SQLite format 3\x00"

    # Invalid format -> 422
    assert client.get("/api/backup", params={"format": "tar"}).status_code == 422

    # Missing database -> 503 without creating file
    missing_db = tmp_path / "absent.sqlite"
    prev_db = getattr(backend.app.state, "db_path", None)
    backend.app.state.db_path = missing_db
    try:
        r_missing = client.get("/api/backup")
        assert r_missing.status_code == 503
        assert not missing_db.exists()
    finally:
        backend.app.state.db_path = prev_db


def test_backup_restore_zip_and_raw_sqlite_with_previous_snapshot(client, tmp_path: Path):
    import backup_db

    # Build a distinct valid backup DB with a renamed area
    alt_db = _create_db(tmp_path / "alt.sqlite", constrained=True)
    con = sqlite3.connect(alt_db)
    con.execute("UPDATE GEBIETE SET GEBIET = 'Frankenjura' WHERE ID = 10")
    con.commit()
    con.close()

    alt_zip = tmp_path / "alt.sqlite.zip"
    backup_db.create_backup(alt_db, alt_zip, fmt="zip")

    # Restore zipped backup
    r = client.post(
        "/api/backup/restore",
        content=alt_zip.read_bytes(),
        headers={"Content-Type": "application/zip"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["restored"] is True
    assert body["input_format"] == "zip"
    assert body["manifest_verified"] is True
    assert body["previous_backup_created"] is True
    assert body["previous_backup_filename"].endswith(".previous")
    assert body["counts"] == {"gebiete": 1, "gipfel": 1, "wege": 1, "begehungen": 1}

    # Active DB now serves the restored area, and .previous holds the original area
    gebiete = client.get("/api/gebiete").json()
    assert gebiete[0]["GEBIET"] == "Frankenjura"

    status = client.get("/api/backup/status").json()
    assert status["previous"]["exists"] is True
    assert status["previous"]["size_bytes"] > 0

    # Restore raw .sqlite back from .previous
    prev_file = backup_db.previous_backup_path(backend.get_db_path())
    r2 = client.post(
        "/api/backup/restore",
        content=prev_file.read_bytes(),
        headers={"Content-Type": "application/octet-stream"},
    )
    assert r2.status_code == 200
    assert r2.json()["input_format"] == "sqlite"
    assert client.get("/api/gebiete").json()[0]["GEBIET"] == "Elbsandstein"


def test_backup_restore_rejects_invalid_empty_oversized_and_concurrent(
    client, tmp_path: Path, monkeypatch
):
    import json
    import zipfile
    import backup_db

    # Empty upload -> 400
    assert client.post("/api/backup/restore", content=b"").status_code == 400

    # Non-SQLite garbage -> 422
    r_bad = client.post("/api/backup/restore", content=b"not a database")
    assert r_bad.status_code == 422
    assert "Unsupported backup format" in r_bad.json()["detail"]

    # Bad manifest checksum -> 422
    valid_zip = tmp_path / "valid.sqlite.zip"
    backup_db.create_backup(backend.get_db_path(), valid_zip, fmt="zip")
    tampered_zip = tmp_path / "tampered.sqlite.zip"
    with zipfile.ZipFile(valid_zip, "r") as zin, zipfile.ZipFile(tampered_zip, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "manifest.json":
                m = json.loads(data.decode("utf-8"))
                m["sha256"] = "a" * 64
                data = json.dumps(m).encode("utf-8")
            zout.writestr(item, data)
    r_chk = client.post("/api/backup/restore", content=tampered_zip.read_bytes())
    assert r_chk.status_code == 422
    assert "SHA-256" in r_chk.json()["detail"]

    # Unconstrained legacy DB -> 422
    legacy_db = _create_db(tmp_path / "legacy_upload.sqlite", constrained=False)
    r_leg = client.post("/api/backup/restore", content=legacy_db.read_bytes())
    assert r_leg.status_code == 422
    assert "integrity constraints" in r_leg.json()["detail"]

    # Oversized upload -> 413
    monkeypatch.setenv("TB_MAX_BACKUP_BYTES", "1024")
    r_big = client.post("/api/backup/restore", content=b"x" * 2048)
    assert r_big.status_code == 413

    # Active DB untouched and no .previous created by failed attempts
    assert client.get("/api/gebiete").json()[0]["GEBIET"] == "Elbsandstein"
    assert not backup_db.previous_backup_path(backend.get_db_path()).exists()

    # Concurrent restore lock -> 409
    assert backend._RESTORE_LOCK.acquire(blocking=False)
    try:
        r_busy = client.post("/api/backup/restore", content=b"anything")
        assert r_busy.status_code == 409
    finally:
        backend._RESTORE_LOCK.release()


def test_backup_restore_resets_cached_integrity_state_for_immediate_writes(tmp_path: Path):
    active = _create_db(tmp_path / "TB6.sqlite", constrained=False)
    good = _create_db(tmp_path / "good.sqlite", constrained=True)

    prev_db = getattr(backend.app.state, "db_path", None)
    backend.app.state.db_path = active
    backend.app.state._integrity_cache = {}
    try:
        with TestClient(backend.app) as c:
            # First write against unconstrained DB fails with 503 and caches False
            r_blocked = c.post("/api/gipfel", json={"GEBIET_ID": 10, "GIPFEL": "Blocked"})
            assert r_blocked.status_code == 503

            # Restore a valid constrained backup via API
            r_restore = c.post("/api/backup/restore", content=good.read_bytes())
            assert r_restore.status_code == 200

            # Subsequent write immediately re-evaluates schema and succeeds without restart
            r_ok = c.post("/api/gipfel", json={"GEBIET_ID": 10, "GIPFEL": "Bloßstock"})
            assert r_ok.status_code == 201
            assert r_ok.json()["GIPFEL"] == "Bloßstock"
    finally:
        backend.app.state.db_path = prev_db
        backend.app.state._integrity_cache = {}


# ── Owner Role Classification & Lead/Follow Statistics (#13) ────────────────


def test_owner_role_cte_classifies_begart_v_and_ownerless_fallback(tmp_path: Path):
    db_path = _create_db(tmp_path / "roles.sqlite")
    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    try:
        con.executescript(
            """
            INSERT INTO "BEGART" (ID, ART, TEXT, V) VALUES
                (0, 'Teilnahme', 'Teilnahme', 'F'),
                (5, 'g.F.', 'geteilte Führung', 'T');
            INSERT INTO "BEGEHUNGEN" (ID, WEG_ID, DATUM) VALUES
                (5010, 1000, '2024-05-01'),
                (5011, 1000, '2024-05-02'),
                (5012, 1000, '2024-05-03'),
                (5013, 1000, '1890-01-01');
            -- 5010: g.F. (V='T' in BEGART, even if SEILSCHAFT.V is 'F') -> lead
            -- 5011: Teilnahme (V='F' in BEGART) -> follow
            -- 5012: lead attempt (VERSUCH='T') -> attempt
            -- 5013: third-party only -> other
            INSERT INTO "SEILSCHAFT" (ID, BEGEHUNG_ID, PERSON_ID, ART, STIL, VERSUCH, V) VALUES
                (9010, 5010, 1, 5, 1, 'F', 'F'),
                (9011, 5011, 1, 0, 1, 'F', 'F'),
                (9012, 5012, 1, 5, NULL, 'T', 'T'),
                (9013, 5013, 2, 1, NULL, 'F', 'T');
            """
        )

        # With owner (person 1): 5000 (lead), 5010 (g.F. -> lead), 5011 (Teilnahme -> follow),
        # 5012 (attempt), 5013 (other)
        cte, params = backend.owner_role_cte(1)
        counts = dict(
            con.execute(
                f"""
                WITH {cte}
                SELECT {backend.OWNER_ROLE_COUNT_COLS}
                FROM BEGEHUNGEN b
                LEFT JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
                """,
                params,
            ).fetchone()
        )
        assert counts == {
            "N_TOTAL": 5,
            "N_LEAD": 2,
            "N_FOLLOW": 1,
            "N_ATTEMPTS": 1,
            "N_OTHER": 1,
        }
        assert (
            counts["N_LEAD"] + counts["N_FOLLOW"] + counts["N_ATTEMPTS"] + counts["N_OTHER"]
            == counts["N_TOTAL"]
        )

        roles = {
            r["ID"]: r["ROLE"]
            for r in con.execute(
                f"""
                WITH {cte}
                SELECT b.ID, {backend.OWNER_ROLE_CASE} AS ROLE
                FROM BEGEHUNGEN b
                LEFT JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
                """,
                params,
            ).fetchall()
        }
        assert roles == {
            5000: "lead",
            5010: "lead",
            5011: "follow",
            5012: "attempt",
            5013: "other",
        }

        # Owner-less fallback: all ascents classified as 'other'
        no_cte, no_params = backend.owner_role_cte(None)
        no_owner_counts = dict(
            con.execute(
                f"""
                WITH {no_cte}
                SELECT {backend.OWNER_ROLE_COUNT_COLS}
                FROM BEGEHUNGEN b
                LEFT JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
                """,
                no_params,
            ).fetchone()
        )
        assert no_owner_counts == {
            "N_TOTAL": 5,
            "N_LEAD": 0,
            "N_FOLLOW": 0,
            "N_ATTEMPTS": 0,
            "N_OTHER": 5,
        }
    finally:
        con.close()


def test_stats_ownerless_keeps_unscoped_totals_with_zero_role_split(ownerless_client):
    stats = ownerless_client.get("/api/stats").json()
    assert stats["summary"]["N_BEGEHUNGEN"] == 6
    assert stats["summary"]["N_LEAD"] == 0
    assert stats["summary"]["N_FOLLOW"] == 0
    assert stats["summary"]["N_ATTEMPTS"] == 0
    assert all(r["N_LEAD"] == 0 and r["N_FOLLOW"] == 0 for r in stats["per_year"])
    assert all(r["N_LEAD"] == 0 and r["N_FOLLOW"] == 0 for r in stats["grade_dist"])


# ── Temporal Begehungen Read Endpoints & List Toggle (#4) ───────────────────


def test_begehungen_list_only_mine_toggle_and_owner_role(mixed_client):
    # Default: only_mine=true (4 owner ascents, all EIGENE=True)
    own = mixed_client.get("/api/begehungen").json()
    assert own["total"] == 4
    assert [(b["ID"], b["EIGENE"], b["OWNER_ROLE"], b["VERSUCH"]) for b in own["items"]] == [
        (5000, True, "lead", False),
        (5003, True, "follow", False),
        (5004, True, "attempt", True),
        (5005, True, "lead", False),
    ]

    # only_mine=false includes the 2 non-owner ascents (1900, 1886)
    all_rows = mixed_client.get("/api/begehungen", params={"only_mine": "false"}).json()
    assert all_rows["total"] == 6
    assert [(b["ID"], b["EIGENE"], b["OWNER_ROLE"]) for b in all_rows["items"]] == [
        (5000, True, "lead"),
        (5003, True, "follow"),
        (5004, True, "attempt"),
        (5005, True, "lead"),
        (5002, False, "other"),
        (5001, False, "other"),
    ]

    # Combined person_id + year with only_mine=false surfaces historical partner record
    erika_1886 = mixed_client.get(
        "/api/begehungen", params={"person_id": 2, "year": 1886, "only_mine": "false"}
    ).json()
    assert erika_1886["total"] == 1
    assert erika_1886["items"][0]["ID"] == 5001
    assert erika_1886["items"][0]["EIGENE"] is False


def test_begehungen_tree_levels_counts_pruning_and_validation(mixed_client):
    # Add a TAGESNOTIZ on 2025-07-01 (day with 1 owner follow ascent 5003)
    con = sqlite3.connect(backend.get_db_path())
    try:
        con.execute(
            'INSERT INTO "TAGESNOTIZ" (ID, DATUM, NUTZER, TITEL, NOTIZ) VALUES (1, ?, 1, ?, ?)',
            ("2025-07-01", "Sommertag", "Top Bedingungen"),
        )
        con.commit()
    finally:
        con.close()

    # Year level (owner-only default)
    r_year = mixed_client.get("/api/begehungen/tree", params={"level": "year"})
    assert r_year.status_code == 200
    years = r_year.json()["items"]
    assert [y["YEAR"] for y in years] == [2026, 2025, 2024, 2023]
    for y in years:
        assert y["N_LEAD"] + y["N_FOLLOW"] + y["N_ATTEMPTS"] + y["N_OTHER"] == y["N_TOTAL"]
        assert y["N_OTHER"] == 0
    by_year = {y["YEAR"]: y for y in years}
    assert by_year[2025]["N_FOLLOW"] == 1 and by_year[2025]["N_NOTIZEN"] == 1
    assert by_year[2024]["N_ATTEMPTS"] == 1

    # Year level with only_mine=false includes 1900 and 1886 with N_OTHER=1
    r_all = mixed_client.get("/api/begehungen/tree", params={"level": "year", "only_mine": "false"})
    assert r_all.status_code == 200
    all_years = {y["YEAR"]: y for y in r_all.json()["items"]}
    assert sorted(all_years.keys(), reverse=True) == [2026, 2025, 2024, 2023, 1900, 1886]
    assert all_years[1886]["N_OTHER"] == 1 and all_years[1886]["N_TOTAL"] == 1

    # Person filter prunes 2026 (owner solo without Erika)
    r_person = mixed_client.get("/api/begehungen/tree", params={"level": "year", "person_id": 2})
    assert [y["YEAR"] for y in r_person.json()["items"]] == [2025, 2024, 2023]

    # Month level
    r_month = mixed_client.get("/api/begehungen/tree", params={"level": "month", "year": 2025})
    assert r_month.status_code == 200
    assert r_month.json()["items"] == [
        {
            "YEAR": 2025,
            "MONTH": 7,
            "N_TOTAL": 1,
            "N_LEAD": 0,
            "N_FOLLOW": 1,
            "N_ATTEMPTS": 0,
            "N_OTHER": 0,
            "N_TAGE": 1,
            "N_NOTIZEN": 1,
        }
    ]

    # Day level
    r_day = mixed_client.get("/api/begehungen/tree", params={"level": "day", "year": 2025, "month": 7})
    assert r_day.status_code == 200
    assert r_day.json()["items"][0]["DATUM"] == "2025-07-01"
    assert r_day.json()["items"][0]["N_NOTIZEN"] == 1
    assert r_day.json()["items"][0]["GEBIETE"] == "Elbsandstein"

    # Validation errors & route ordering (tree not shadowed by /{beg_id})
    assert mixed_client.get("/api/begehungen/tree", params={"level": "decade"}).status_code == 422
    assert mixed_client.get("/api/begehungen/tree", params={"level": "month"}).status_code == 422
    assert mixed_client.get("/api/begehungen/tree", params={"level": "day", "year": 2025}).status_code == 422
    assert mixed_client.get("/api/begehungen/5000").json()["ID"] == 5000


def test_begehungen_zeit_year_month_day_posnr_order_and_validation(mixed_client):
    con = sqlite3.connect(backend.get_db_path())
    try:
        # Insert 3 ascents on the same day with explicit POSNR + one NULL POSNR to verify ordering:
        # 5022 (POSNR=1), 5020 (POSNR=3), 5021 (POSNR=2), 5023 (POSNR=NULL)
        con.executescript(
            """
            INSERT INTO "BEGEHUNGEN" (ID, WEG_ID, DATUM, POSNR) VALUES
                (5020, 1001, '2025-07-10', 3),
                (5021, 1000, '2025-07-10', 2),
                (5022, 1001, '2025-07-10', 1),
                (5023, 1000, '2025-07-10', NULL);
            INSERT INTO "SEILSCHAFT" (ID, BEGEHUNG_ID, PERSON_ID, ART, STIL, VERSUCH) VALUES
                (9020, 5020, 1, 1, 1, 'F'),
                (9021, 5021, 1, 2, 1, 'F'),
                (9022, 5022, 1, 1, 2, 'T'),
                (9023, 5023, 1, 1, 1, 'F');
            INSERT INTO "TAGESNOTIZ" (ID, DATUM, NUTZER, TITEL, NOTIZ, PRIVAT) VALUES
                (10, '2025-07-10', 1, 'Gipfeltag', 'Vier Wege bei bestem Wetter', 'F');
            """
        )
        con.commit()
    finally:
        con.close()

    # Year detail returns summary, active months, and per-day heatmap entries
    ry = mixed_client.get("/api/begehungen/zeit/2025")
    assert ry.status_code == 200
    ydata = ry.json()
    assert ydata["YEAR"] == 2025
    assert ydata["summary"]["N_TOTAL"] == 5
    assert ydata["summary"]["N_LEAD"] == 2
    assert ydata["summary"]["N_FOLLOW"] == 2
    assert ydata["summary"]["N_ATTEMPTS"] == 1
    assert ydata["summary"]["N_TAGE"] == 2
    assert ydata["summary"]["N_NOTIZEN"] == 1
    assert [d["DATUM"] for d in ydata["days"]] == ["2025-07-01", "2025-07-10"]
    assert ydata["days"][1]["N_TOTAL"] == 4 and ydata["days"][1]["N_NOTIZEN"] == 1

    # Month detail
    rm = mixed_client.get("/api/begehungen/zeit/2025/7")
    assert rm.status_code == 200
    mdata = rm.json()
    assert [d["DATUM"] for d in mdata["days"]] == ["2025-07-10", "2025-07-01"]
    assert mdata["days"][0]["N_NOTIZEN"] == 1

    # Day detail: POSNR ascending with NULLs last, plus TAGESNOTIZ
    rd = mixed_client.get("/api/begehungen/zeit/2025/07/10")
    assert rd.status_code == 200
    ddata = rd.json()
    assert ddata["DATUM"] == "2025-07-10"
    assert [item["ID"] for item in ddata["items"]] == [5022, 5021, 5020, 5023]
    assert [item["POSNR"] for item in ddata["items"]] == [1, 2, 3, None]
    assert [item["OWNER_ROLE"] for item in ddata["items"]] == ["attempt", "follow", "lead", "lead"]
    assert len(ddata["tagesnotizen"]) == 1
    assert ddata["tagesnotizen"][0]["TITEL"] == "Gipfeltag"

    # Invalid dates -> HTTP 422
    assert mixed_client.get("/api/begehungen/zeit/0").status_code == 422
    assert mixed_client.get("/api/begehungen/zeit/2024/13").status_code == 422
    assert mixed_client.get("/api/begehungen/zeit/2024/02/31").status_code == 422
    assert mixed_client.get("/api/begehungen/zeit/2025/02/29").status_code == 422
    # Leap day 2024-02-29 is valid -> HTTP 200 with 0 items
    r_leap = mixed_client.get("/api/begehungen/zeit/2024/02/29")
    assert r_leap.status_code == 200 and r_leap.json()["items"] == []


# ── Tagesnotiz Write Endpoints ───────────────────────────────────────────────


def test_tagesnotiz_crud_happy_path_and_temporal_visibility(client):
    # Create
    r_create = client.post(
        "/api/tagesnotizen",
        json={"DATUM": "2026-08-15", "TITEL": "Saisonhöhepunkt", "NOTIZ": "Sonniger Tag\nGuter Fels", "PRIVAT": "T"},
    )
    assert r_create.status_code == 201
    created = r_create.json()
    assert created["DATUM"] == "2026-08-15"
    assert created["NUTZER"] == 1
    assert created["TITEL"] == "Saisonhöhepunkt"
    assert created["NOTIZ"] == "Sonniger Tag\nGuter Fels"
    assert created["PRIVAT"] == "T"
    assert created["DRUCKEN"] == "F"
    nid = created["ID"]

    # Visible in day detail and tree counts immediately
    day = client.get("/api/begehungen/zeit/2026/08/15").json()
    assert len(day["tagesnotizen"]) == 1 and day["tagesnotizen"][0]["ID"] == nid
    assert day["summary"]["N_NOTIZEN"] == 1
    tree_y = client.get("/api/begehungen/tree", params={"level": "year"}).json()["items"]
    assert tree_y[0]["N_NOTIZEN"] == 1

    # Update
    r_upd = client.put(
        f"/api/tagesnotizen/{nid}",
        json={"TITEL": "Geändert", "NOTIZ": "Aktualisierte Notiz", "PRIVAT": "F"},
    )
    assert r_upd.status_code == 200
    updated = r_upd.json()
    assert updated["TITEL"] == "Geändert"
    assert updated["NOTIZ"] == "Aktualisierte Notiz"
    assert updated["PRIVAT"] == "F"
    assert updated["DATUM"] == "2026-08-15"

    # Delete
    r_del = client.delete(f"/api/tagesnotizen/{nid}")
    assert r_del.status_code == 200
    assert r_del.json() == {"deleted": {"TAGESNOTIZ": 1}}
    assert client.get("/api/begehungen/zeit/2026/08/15").json()["tagesnotizen"] == []


def test_tagesnotiz_validation_404_422_and_ownerless(client, ownerless_client):
    # Invalid date
    assert client.post("/api/tagesnotizen", json={"DATUM": "2026-02-30", "TITEL": "x"}).status_code == 422
    assert client.post("/api/tagesnotizen", json={"DATUM": "15.08.2026", "TITEL": "x"}).status_code == 422
    # Empty content (both TITEL and NOTIZ missing/whitespace)
    assert client.post("/api/tagesnotizen", json={"DATUM": "2026-08-15", "TITEL": "  ", "NOTIZ": ""}).status_code == 422
    # Invalid PRIVAT flag
    assert client.post("/api/tagesnotizen", json={"DATUM": "2026-08-15", "TITEL": "x", "PRIVAT": "Y"}).status_code == 422
    # Non-existent ID on PUT / DELETE -> 404
    assert client.put("/api/tagesnotizen/99999", json={"TITEL": "x"}).status_code == 404
    assert client.delete("/api/tagesnotizen/99999").status_code == 404
    # Missing NUTZER -> 422
    r_no_owner = ownerless_client.post("/api/tagesnotizen", json={"DATUM": "2026-08-15", "TITEL": "Ohne Nutzer"})
    assert r_no_owner.status_code == 422


def test_tagesnotiz_rejects_unconstrained_schema_with_503(legacy_client, tmp_path: Path):
    assert legacy_client.post(
        "/api/tagesnotizen", json={"DATUM": "2026-08-15", "TITEL": "x"}
    ).status_code == 503

    # Core tables constrained, but TAGESNOTIZ table missing FK constraint -> 503
    db_path = _create_db(tmp_path / "no_tn_fk.sqlite", constrained=True)
    con = sqlite3.connect(db_path)
    try:
        con.executescript(
            """
            DROP TABLE "TAGESNOTIZ";
            CREATE TABLE "TAGESNOTIZ" ("ID" INTEGER, "DATUM" TEXT, "NUTZER" INTEGER, "TITEL" TEXT, "NOTIZ" TEXT, "PRIVAT" TEXT, "DRUCKEN" TEXT);
            """
        )
    finally:
        con.close()

    prev_db = getattr(backend.app.state, "db_path", None)
    backend.app.state.db_path = db_path
    backend.app.state._integrity_cache = {}
    try:
        with TestClient(backend.app) as c:
            assert c.post("/api/tagesnotizen", json={"DATUM": "2026-08-15", "TITEL": "x"}).status_code == 503
            assert c.delete("/api/tagesnotizen/1").status_code == 503
    finally:
        backend.app.state.db_path = prev_db
        backend.app.state._integrity_cache = {}


# ── OpenAPI Contract & Schema Completeness ───────────────────────────────────


def test_openapi_every_api_endpoint_publishes_explicit_response_schema():
    schema = backend.app.openapi()
    assert schema["openapi"].startswith("3.1")

    api_paths = {p: ops for p, ops in schema["paths"].items() if p.startswith("/api/")}
    assert len(api_paths) >= 31

    for path, operations in api_paths.items():
        for method, op in operations.items():
            if method.lower() not in {"get", "post", "put", "delete", "patch"}:
                continue
            responses = op["responses"]
            success_status = next((s for s in ("200", "201") if s in responses), None)
            assert success_status is not None, f"{method.upper()} {path} missing 200/201 response"
            content = responses[success_status].get("content", {})

            if path == "/api/backup" and method.lower() == "get":
                assert "application/json" not in content
                assert "application/zip" in content
                assert "application/vnd.sqlite3" in content
                assert content["application/zip"]["schema"] == {"type": "string", "format": "binary"}
                assert content["application/vnd.sqlite3"]["schema"] == {"type": "string", "format": "binary"}
                continue

            assert "application/json" in content, f"{method.upper()} {path} missing application/json"
            body_schema = content["application/json"].get("schema")
            assert body_schema and body_schema != {}, (
                f"{method.upper()} {path} has empty untyped response schema"
            )


def test_openapi_tree_endpoints_publish_enums_and_discriminators():
    schema = backend.app.openapi()

    for path, expected_levels in (
        ("/api/wege/tree", ["land", "region", "gebiet", "gebiet_children", "gruppe_gipfel", "wege"]),
        ("/api/begehungen/tree", ["year", "month", "day"]),
    ):
        op = schema["paths"][path]["get"]
        level_param = next(p for p in op["parameters"] if p["name"] == "level")
        assert level_param["schema"]["enum"] == expected_levels
        resp_schema = op["responses"]["200"]["content"]["application/json"]["schema"]
        assert resp_schema["discriminator"]["propertyName"] == "level"
        assert set(resp_schema["discriminator"]["mapping"].keys()) == set(expected_levels)


def test_missing_detail_records_still_return_http_200_empty_object(client):
    for url in (
        "/api/laender/99999",
        "/api/regionen/99999",
        "/api/gebiete/99999",
        "/api/gipfelgruppen/99999",
        "/api/gipfel/99999",
        "/api/wege/99999",
        "/api/begehungen/99999",
        "/api/personen/99999",
    ):
        r = client.get(url)
        assert r.status_code == 200 and r.json() == {}, url


def test_export_openapi_script_works_without_database_or_server(tmp_path: Path):
    import json
    import os
    import subprocess
    import sys

    out_file = tmp_path / "nested" / "openapi.generated.json"
    missing_db = tmp_path / "does_not_exist.sqlite"
    env = {**os.environ, "TB_DB_PATH": str(missing_db)}
    script = Path(__file__).resolve().parent / "scripts" / "export_openapi.py"

    help_res = subprocess.run(
        [sys.executable, str(script), "--help"],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert help_res.returncode == 0
    assert "OpenAPI" in help_res.stdout

    res = subprocess.run(
        [sys.executable, str(script), str(out_file)],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert res.returncode == 0, res.stderr
    assert out_file.is_file()
    assert not missing_db.exists()

    doc = json.loads(out_file.read_text(encoding="utf-8"))
    assert doc["openapi"].startswith("3.1")
    assert "/api/wege" in doc["paths"]
    assert "/api/backup" in doc["paths"]


# ── Personen Read & Detail Endpoints (#33) ───────────────────────────────────


def test_get_personen_enriched_flags_and_last_datum(mixed_client):
    r = mixed_client.get("/api/personen")
    assert r.status_code == 200
    by_id = {p["ID"]: p for p in r.json()}

    assert by_id[1]["N_BEGEHUNGEN"] == 3
    assert by_id[1]["LAST_DATUM"] == "2026-08-15"
    assert by_id[1]["IS_OWNER"] is True
    assert by_id[1]["IS_SEILPARTNER"] is False
    assert by_id[1]["IS_NUTZER"] is True

    assert by_id[2]["N_BEGEHUNGEN"] == 2
    assert by_id[2]["LAST_DATUM"] == "2025-07-01"
    assert by_id[2]["IS_OWNER"] is False
    assert by_id[2]["IS_SEILPARTNER"] is True
    assert by_id[2]["IS_NUTZER"] is False


def test_get_person_detail_partner_owner_zero_and_missing(mixed_client, tmp_path):
    # Add a third person with zero ascents and full metadata directly in DB
    db_path = backend.get_db_path()
    con = sqlite3.connect(db_path)
    con.execute(
        "INSERT INTO PERSONEN (ID, NAME, VORNAME, SPITZNAME, GEB, GEST, NOTIZ, PRIOR) "
        "VALUES (3, 'Neu', 'Alex', 'Al', '1990-05-12', NULL, 'Kletterfreund', 5)"
    )
    con.commit()
    con.close()

    # Partner (ID=2): shares 2 successful ascents + 1 owner attempt? Let's verify counts & order
    r_partner = mixed_client.get("/api/personen/2")
    assert r_partner.status_code == 200
    d2 = r_partner.json()
    assert d2["ID"] == 2
    assert d2["IS_OWNER"] is False
    assert d2["IS_SEILPARTNER"] is True
    assert d2["IS_NUTZER"] is False
    assert d2["summary"]["N_BEGEHUNGEN"] == 2
    assert d2["summary"]["N_LEAD"] + d2["summary"]["N_FOLLOW"] == 2
    assert d2["summary"]["ERSTE"] is not None
    assert d2["summary"]["LETZTE"] == "2025-07-01"
    assert d2["summary"]["MAX_GRDX"] is not None
    assert d2["summary"]["MAX_GRAD_TEXT"] is not None
    assert len(d2["summary"]["top_areas"]) >= 1
    assert len(d2["begehungen"]) >= 2
    dates = [b["DATUM"] for b in d2["begehungen"]]
    assert dates == sorted(dates, reverse=True)

    # Owner (ID=1): own ascents + attempt
    r_owner = mixed_client.get("/api/personen/1")
    assert r_owner.status_code == 200
    d1 = r_owner.json()
    assert d1["IS_OWNER"] is True
    assert d1["IS_SEILPARTNER"] is False
    assert d1["IS_NUTZER"] is True
    assert d1["summary"]["N_BEGEHUNGEN"] == 3
    assert d1["summary"]["N_ATTEMPTS"] == 1

    # Zero-ascent person (ID=3): metadata returned cleanly, empty ascents
    r_zero = mixed_client.get("/api/personen/3")
    assert r_zero.status_code == 200
    d3 = r_zero.json()
    assert d3["GEB"] == "1990-05-12"
    assert d3["NOTIZ"] == "Kletterfreund"
    assert d3["PRIOR"] == 5
    assert d3["IS_SEILPARTNER"] is False
    assert d3["summary"]["N_BEGEHUNGEN"] == 0
    assert d3["summary"]["top_areas"] == []
    assert d3["begehungen"] == []

    # Missing person -> HTTP 200 {}
    r_miss = mixed_client.get("/api/personen/99999")
    assert r_miss.status_code == 200
    assert r_miss.json() == {}


def test_get_personen_and_detail_minimal_schema_without_nutzer(tmp_path, monkeypatch):
    db_path = tmp_path / "minimal_personen.sqlite"
    con = sqlite3.connect(db_path)
    con.executescript(
        """
        CREATE TABLE LAND (ID INTEGER PRIMARY KEY, NKZ TEXT, LAND TEXT);
        CREATE TABLE REGIONEN (ID INTEGER PRIMARY KEY, REGION TEXT, LAND_ID INTEGER);
        CREATE TABLE GEBIETE (ID INTEGER PRIMARY KEY, REGION_ID INTEGER, GEBIET TEXT);
        CREATE TABLE GIPFEL (ID INTEGER PRIMARY KEY, GEBIET_ID INTEGER, GIPFEL TEXT);
        CREATE TABLE GRADE (GRDX INTEGER PRIMARY KEY, GRD TEXT, GRDR TEXT);
        CREATE TABLE WEGE (ID INTEGER PRIMARY KEY, GIPFEL_ID INTEGER, WEG TEXT, GRDX INTEGER);
        CREATE TABLE PERSONEN (ID INTEGER PRIMARY KEY, NAME TEXT, VORNAME TEXT, SPITZNAME TEXT);
        CREATE TABLE BEGART (ID INTEGER PRIMARY KEY, ART TEXT, TEXT TEXT, V TEXT);
        CREATE TABLE BEGSTIL (ID INTEGER PRIMARY KEY, STIL TEXT, TEXT TEXT, BEWERTUNG INTEGER, ORIGINAL TEXT);
        CREATE TABLE BEGEHUNGEN (ID INTEGER PRIMARY KEY, WEG_ID INTEGER, DATUM TEXT, NOTIZ TEXT, POSNR INTEGER);
        CREATE TABLE SEILSCHAFT (ID INTEGER PRIMARY KEY, BEGEHUNG_ID INTEGER, PERSON_ID INTEGER, ART INTEGER, STIL INTEGER, VERSUCH TEXT, V TEXT, POSNR INTEGER, NOTIZ TEXT, GRDXBEG INTEGER);
        INSERT INTO LAND VALUES (1, 'D', 'Deutschland');
        INSERT INTO REGIONEN VALUES (1, 'Elbsandstein', 1);
        INSERT INTO GEBIETE VALUES (1, 1, 'Rathen');
        INSERT INTO GIPFEL VALUES (1, 1, 'Mönch');
        INSERT INTO GRADE VALUES (7, 'VIIa', 'VIIa');
        INSERT INTO WEGE VALUES (1, 1, 'Alter Weg', 7);
        INSERT INTO PERSONEN VALUES (1, 'Berg', 'Anna', NULL);
        INSERT INTO BEGART VALUES (1, 'Vorstieg', 'Vorstieg', 'T');
        INSERT INTO BEGSTIL VALUES (1, 'af', 'alles frei', 1, 'T');
        INSERT INTO BEGEHUNGEN VALUES (1, 1, '2025-07-01', NULL, 1);
        INSERT INTO SEILSCHAFT VALUES (1, 1, 1, 1, 1, 'F', 'T', 1, NULL, 7);
        """
    )
    con.close()
    monkeypatch.setenv("TB_DB_PATH", str(db_path))
    with TestClient(backend.app) as c:
        r_list = c.get("/api/personen")
        assert r_list.status_code == 200
        items = r_list.json()
        assert len(items) == 1
        assert items[0]["IS_OWNER"] is False
        assert items[0]["IS_SEILPARTNER"] is False
        assert items[0]["IS_NUTZER"] is False
        assert items[0]["LAST_DATUM"] == "2025-07-01"

        r_det = c.get("/api/personen/1")
        assert r_det.status_code == 200
        d = r_det.json()
        assert d["GEB"] is None and d["GEST"] is None and d["NOTIZ"] is None and d["PRIOR"] is None
        assert d["summary"]["N_BEGEHUNGEN"] == 1
        assert len(d["begehungen"]) == 1


# ── Personen Write API (#33) ─────────────────────────────────────────────────


def test_personen_create_update_and_validation(client):
    # Full metadata create
    r = client.post(
        "/api/personen",
        json={
            "VORNAME": "  Lena ",
            "NAME": " Weber ",
            "SPITZNAME": " Leni ",
            "GEB": "1992-08-14",
            "GEST": "   ",
            "NOTIZ": " Starke Vorsteigerin ",
            "PRIOR": 10,
        },
    )
    assert r.status_code == 201, r.text
    created = r.json()
    pid = created["ID"]
    assert created["VORNAME"] == "Lena"
    assert created["NAME"] == "Weber"
    assert created["SPITZNAME"] == "Leni"
    assert created["GEB"] == "1992-08-14"
    assert created["GEST"] is None
    assert created["NOTIZ"] == "Starke Vorsteigerin"
    assert created["PRIOR"] == 10
    assert created["summary"]["N_BEGEHUNGEN"] == 0

    # First-name-only create & last-name-only create
    r_first = client.post("/api/personen", json={"VORNAME": "Dirk"})
    assert r_first.status_code == 201
    assert r_first.json()["NAME"] is None and r_first.json()["VORNAME"] == "Dirk"

    r_last = client.post("/api/personen", json={"NAME": "Schulz", "VORNAME": ""})
    assert r_last.status_code == 201
    assert r_last.json()["NAME"] == "Schulz" and r_last.json()["VORNAME"] is None

    # Validation: both NAME and VORNAME empty -> 422
    assert client.post("/api/personen", json={"NAME": "  ", "VORNAME": ""}).status_code == 422
    assert client.post("/api/personen", json={"SPITZNAME": "Solo"}).status_code == 422

    # Validation: invalid GEB / GEST -> 422
    assert client.post("/api/personen", json={"NAME": "Test", "GEB": "14.08.1992"}).status_code == 422
    assert client.post("/api/personen", json={"NAME": "Test", "GEST": "2020-02-31"}).status_code == 422

    # Update existing
    r_upd = client.put(
        f"/api/personen/{pid}",
        json={
            "VORNAME": "Lena",
            "NAME": "Weber-Klein",
            "SPITZNAME": "",
            "GEB": "1992-08-14",
            "GEST": "2025-01-02",
            "NOTIZ": "Updated",
            "PRIOR": 2,
        },
    )
    assert r_upd.status_code == 200
    updated = r_upd.json()
    assert updated["NAME"] == "Weber-Klein"
    assert updated["SPITZNAME"] is None
    assert updated["GEST"] == "2025-01-02"
    assert updated["NOTIZ"] == "Updated"
    assert updated["PRIOR"] == 2

    # Update validation & 404
    assert client.put(f"/api/personen/{pid}", json={"NAME": "", "VORNAME": ""}).status_code == 422
    assert client.put("/api/personen/99999", json={"NAME": "Ghost"}).status_code == 404


def test_personen_delete_unreferenced_nutzer_guard_and_two_step_seilschaft(mixed_client):
    # Create unreferenced person and delete cleanly
    r_new = mixed_client.post("/api/personen", json={"VORNAME": "Temp", "NAME": "User"})
    assert r_new.status_code == 201
    temp_id = r_new.json()["ID"]

    r_del = mixed_client.delete(f"/api/personen/{temp_id}")
    assert r_del.status_code == 200
    assert r_del.json() == {"deleted": {"PERSONEN": 1}}
    assert mixed_client.delete(f"/api/personen/{temp_id}").status_code == 404

    # NUTZER-linked person (ID=1) MUST be refused even with force=true
    r_nutzer = mixed_client.delete("/api/personen/1")
    assert r_nutzer.status_code == 409
    assert r_nutzer.json()["detail"]["dependents"]["NUTZER"] == 1

    r_nutzer_force = mixed_client.delete("/api/personen/1?force=true")
    assert r_nutzer_force.status_code == 409
    assert r_nutzer_force.json()["detail"]["dependents"]["NUTZER"] == 1
    assert mixed_client.get("/api/personen/1").json()["ID"] == 1

    # Non-NUTZER partner (ID=2) referenced by SEILSCHAFT: 409 warning first, then force=true
    con = sqlite3.connect(backend.get_db_path())
    beg_count_before = con.execute("SELECT COUNT(*) FROM BEGEHUNGEN").fetchone()[0]
    owner_seil_before = con.execute("SELECT COUNT(*) FROM SEILSCHAFT WHERE PERSON_ID = 1").fetchone()[0]
    partner_seil_before = con.execute("SELECT COUNT(*) FROM SEILSCHAFT WHERE PERSON_ID = 2").fetchone()[0]
    con.close()
    assert partner_seil_before > 0

    r_warn = mixed_client.delete("/api/personen/2")
    assert r_warn.status_code == 409
    assert r_warn.json()["detail"]["dependents"] == {"SEILSCHAFT": partner_seil_before}

    r_force = mixed_client.delete("/api/personen/2?force=true")
    assert r_force.status_code == 200
    assert r_force.json() == {
        "deleted": {"SEILSCHAFT": partner_seil_before, "PERSONEN": 1}
    }
    assert mixed_client.get("/api/personen/2").json() == {}

    # BEGEHUNGEN and owner's SEILSCHAFT rows remain intact
    con = sqlite3.connect(backend.get_db_path())
    assert con.execute("SELECT COUNT(*) FROM BEGEHUNGEN").fetchone()[0] == beg_count_before
    assert con.execute("SELECT COUNT(*) FROM SEILSCHAFT WHERE PERSON_ID = 1").fetchone()[0] == owner_seil_before
    assert con.execute("SELECT COUNT(*) FROM SEILSCHAFT WHERE PERSON_ID = 2").fetchone()[0] == 0
    con.close()


def test_personen_writes_reject_unconstrained_personen_table_with_503(legacy_client, tmp_path):
    # Entire legacy DB unconstrained -> 503
    assert legacy_client.post("/api/personen", json={"NAME": "Blocked"}).status_code == 503
    assert legacy_client.put("/api/personen/1", json={"NAME": "Blocked"}).status_code == 503
    assert legacy_client.delete("/api/personen/1").status_code == 503

    # Core writable tables are valid, but PERSONEN lacks a primary key -> 503
    db_path = _create_db(tmp_path / "no_pk_personen.sqlite", constrained=True)
    con = sqlite3.connect(db_path)
    try:
        con.executescript(
            """
            PRAGMA foreign_keys = OFF;
            DROP TABLE "PERSONEN";
            CREATE TABLE "PERSONEN" ("ID" INTEGER, "NAME" TEXT, "VORNAME" TEXT, "SPITZNAME" TEXT);
            INSERT INTO "PERSONEN" VALUES (1, 'Mustermann', 'Max', 'Maxi');
            """
        )
    finally:
        con.close()

    prev_db = getattr(backend.app.state, "db_path", None)
    backend.app.state.db_path = db_path
    backend.app.state._integrity_cache = {}
    try:
        with TestClient(backend.app) as c:
            assert c.post("/api/personen", json={"NAME": "Blocked"}).status_code == 503
            assert c.put("/api/personen/1", json={"NAME": "Blocked"}).status_code == 503
            assert c.delete("/api/personen/1").status_code == 503
    finally:
        backend.app.state.db_path = prev_db
        backend.app.state._integrity_cache = {}


# ── WEGE Detail & Inline Route Metadata Parity (#30) ─────────────────────────


def test_weg_detail_full_tb6_metadata_and_variant_links(client):
    con = sqlite3.connect(backend.get_db_path())
    try:
        con.executescript(
            """
            INSERT INTO WEGE (
                ID, GIPFEL_ID, WEG, NAME2, QW, SI, GRDX, GRDXOU, GRDXRP, GRDSP, GRDO,
                AUSRICHTUNG, STATUS, NR, EB_TEXT, EBEG, KEY_TT,
                A_HEINI, W_HEINI, GRDX_HEINI, GRDXOU_HEINI, GRDXRP_HEINI, GRDSP_HEINI,
                A_KKF, W_KKF, GRDX_KKF, GRDXOU_KKF, GRDXRP_KKF, GRDSP_KKF,
                NOTIZ, B, X, PRIVAT, POSNR
            ) VALUES (
                501, 100, 'Talweg', 'Klassischer Talweg', 2, 0, 7, 8, 8, 2, '6+',
                4, 3, 12, '01.05.1905 O. Schuster', 1905, 4242,
                'T', 2, 7, 0, 8, 2,
                'F', 14, 7, 8, 0, 0,
                'Toller Sandstein, früh einsteigen', 'T', 'T', 'F', 1
            );
            INSERT INTO WEGE (
                ID, GIPFEL_ID, WEG, GRDX, GRDSP, GRDO, VAR_ZU, STATUS, W_HEINI, W_KKF, GRDX_HEINI, POSNR
            ) VALUES (
                502, 100, 'Direkte Talwegvariante', 8, 0, '7-', 501, 0, 0, 0, 0, 2
            );
            INSERT INTO VL (ID, WEG_ID, L) VALUES (1, 501, 1);
            INSERT INTO VE (ID, WEG_ID, E) VALUES (1, 501, 2);
            INSERT INTO VI (ID, WEG_ID, I) VALUES (1, 501, 1);
            """
        )
    finally:
        con.close()

    # Full parent route with SI=0 (valid!), GRDSP=2, STATUS=3, Heini + KKF Klassiker, tags, child variant
    r_parent = client.get("/api/wege/501")
    assert r_parent.status_code == 200
    d = r_parent.json()
    assert d["NAME2"] == "Klassischer Talweg"
    assert d["GRDSP"] == 2 and d["GRDSP_TEXT"] == "2"
    assert d["SI"] == 0 and d["SI_AKZ"] == "±" and d["SI_TEXT"] == "durchschnittlich gesichert"
    assert d["AUSRICHTUNG"] == 4 and d["AUSRICHTUNG_HR"] == "SW" and d["AUSRICHTUNG_TEXT"] == "Südwesten"
    assert d["STATUS"] == 3 and d["STATUS_TEXT"] == "Sperrung"
    assert d["NR"] == 12
    assert d["EB_TEXT"] == "01.05.1905 O. Schuster" and d["EBEG"] == 1905
    assert d["KEY_TT"] == 4242
    assert d["NOTIZ"] == "Toller Sandstein, früh einsteigen"
    assert d["B"] == "T" and d["X"] == "T" and d["PRIVAT"] == "F"
    assert d["A_HEINI"] == "T" and d["W_HEINI_TEXT"] == "**"
    assert d["GRAD_HEINI_TEXT"] == "VIIa" and d["GRAD_OU_HEINI_TEXT"] is None
    assert d["GRAD_RP_HEINI_TEXT"] == "VIIb" and d["GRDSP_HEINI_TEXT"] == "2"
    assert d["W_KKF_TEXT"] == "° *" and d["W_KKF_KLASSIKER"] is True
    assert d["GRAD_KKF_TEXT"] == "VIIa" and d["GRAD_OU_KKF_TEXT"] == "VIIb"
    assert d["GRAD_RP_KKF_TEXT"] is None and d["GRDSP_KKF_TEXT"] is None
    assert d["lage"] == [{"ID": 1, "POSNR": None, "LAGE": "sonnig"}]
    assert d["eignung"] == [{"ID": 2, "POSNR": None, "EIGNUNG": "Kinder"}]
    assert d["info"] == [{"ID": 1, "POSNR": None, "INFO": "sandig"}]
    assert d["parent_weg"] is None
    assert len(d["varianten"]) == 1
    assert d["varianten"][0]["ID"] == 502
    assert d["varianten"][0]["WEG"] == "Direkte Talwegvariante"
    assert d["varianten"][0]["GRDSP_TEXT"] is None
    assert d["varianten"][0]["GRDO"] == "7-"

    # Child variant with 0-sentinels (GRDSP=0, STATUS=0, W_HEINI=0, W_KKF=0, GRDX_HEINI=0)
    r_var = client.get("/api/wege/502")
    assert r_var.status_code == 200
    v = r_var.json()
    assert v["GRDSP_TEXT"] is None
    assert v["STATUS_TEXT"] is None
    assert v["W_HEINI_TEXT"] is None
    assert v["W_KKF_TEXT"] is None and v["W_KKF_KLASSIKER"] is False
    assert v["GRAD_HEINI_TEXT"] is None
    assert v["parent_weg"] is not None
    assert v["parent_weg"]["ID"] == 501 and v["parent_weg"]["WEG"] == "Talweg"
    assert v["parent_weg"]["GRDSP_TEXT"] == "2" and v["parent_weg"]["GRDO"] == "6+"
    assert v["varianten"] == []

    # Inline GRDSP_TEXT, GRDO, STATUS_TEXT on GET /api/wege, /api/wege/tree, and /api/gipfel/{id}
    list_by_id = {w["ID"]: w for w in client.get("/api/wege").json()["items"]}
    assert list_by_id[501]["GRDSP_TEXT"] == "2" and list_by_id[501]["GRDO"] == "6+"
    assert list_by_id[501]["STATUS_TEXT"] == "Sperrung"
    assert list_by_id[502]["GRDSP_TEXT"] is None and list_by_id[502]["STATUS_TEXT"] is None

    tree_by_id = {
        w["ID"]: w
        for w in client.get("/api/wege/tree?level=wege&parent_id=100").json()["items"]
    }
    assert tree_by_id[501]["GRDSP_TEXT"] == "2" and tree_by_id[501]["GRDO"] == "6+"
    assert tree_by_id[501]["STATUS_TEXT"] == "Sperrung"

    gipfel_wege = {w["ID"]: w for w in client.get("/api/gipfel/100").json()["wege"]}
    assert gipfel_wege[501]["GRDSP_TEXT"] == "2" and gipfel_wege[501]["GRDO"] == "6+"
    assert gipfel_wege[501]["STATUS_TEXT"] == "Sperrung"


def test_weg_detail_and_lists_survive_minimal_legacy_schema(tmp_path, monkeypatch):
    # Pre-#30 minimal DB without GRDSPRUNG, SI, AUSRICHTUNG, STATUS, WERTUNG*, VL/VE/VI, or new WEGE columns
    db_path = tmp_path / "minimal_wege.sqlite"
    con = sqlite3.connect(db_path)
    con.executescript(
        """
        CREATE TABLE LAND (ID INTEGER PRIMARY KEY, NKZ TEXT, LAND TEXT);
        CREATE TABLE REGIONEN (ID INTEGER PRIMARY KEY, REGION TEXT, LAND_ID INTEGER);
        CREATE TABLE SKALEN (ID INTEGER PRIMARY KEY, SKALA TEXT, AKZ TEXT);
        CREATE TABLE GEBIETE (ID INTEGER PRIMARY KEY, REGION_ID INTEGER, GEBIET TEXT, SKALA INTEGER);
        CREATE TABLE GIPFELGRUPPEN (ID INTEGER PRIMARY KEY, GEBIET_ID INTEGER, GRUPPE TEXT);
        CREATE TABLE GIPFEL (ID INTEGER PRIMARY KEY, GEBIET_ID INTEGER, GRUPPE_ID INTEGER, GIPFEL TEXT, NAME2 TEXT, H INTEGER, GPS_B REAL, GPS_L REAL, TYP INTEGER, NOTIZ TEXT);
        CREATE TABLE GIPFELTYPEN (ID INTEGER PRIMARY KEY, TYP TEXT);
        CREATE TABLE GRADE (GRDX INTEGER PRIMARY KEY, GRD TEXT, GRDR TEXT);
        CREATE TABLE WEGE (ID INTEGER PRIMARY KEY, GIPFEL_ID INTEGER, WEG TEXT, NAME2 TEXT, GRDX INTEGER, GRDXOU INTEGER, GRDXRP INTEGER, QW INTEGER, BESCHREIBUNG TEXT, CRUX TEXT, TIPP TEXT, NOTIZ TEXT);
        CREATE TABLE PERSONEN (ID INTEGER PRIMARY KEY, NAME TEXT, VORNAME TEXT, SPITZNAME TEXT);
        CREATE TABLE BEGART (ID INTEGER PRIMARY KEY, ART TEXT, TEXT TEXT, V TEXT);
        CREATE TABLE BEGSTIL (ID INTEGER PRIMARY KEY, STIL TEXT, TEXT TEXT, BEWERTUNG INTEGER, ORIGINAL TEXT);
        CREATE TABLE BEGEHUNGEN (ID INTEGER PRIMARY KEY, WEG_ID INTEGER, DATUM TEXT, NOTIZ TEXT, POSNR INTEGER);
        CREATE TABLE SEILSCHAFT (ID INTEGER PRIMARY KEY, BEGEHUNG_ID INTEGER, PERSON_ID INTEGER, ART INTEGER, STIL INTEGER, VERSUCH TEXT, V TEXT);
        CREATE TABLE "C" (ID INTEGER PRIMARY KEY, CHARAKTER TEXT);
        CREATE TABLE S (ID INTEGER PRIMARY KEY, SIART TEXT);
        CREATE TABLE A (ID INTEGER PRIMARY KEY, ANFORDERUNG TEXT);
        CREATE TABLE N (ID INTEGER PRIMARY KEY, NEIGUNG TEXT);
        CREATE TABLE VC (ID INTEGER PRIMARY KEY, WEG_ID INTEGER, C INTEGER);
        CREATE TABLE VS (ID INTEGER PRIMARY KEY, WEG_ID INTEGER, S INTEGER);
        CREATE TABLE VA (ID INTEGER PRIMARY KEY, WEG_ID INTEGER, A INTEGER);
        CREATE TABLE VN (ID INTEGER PRIMARY KEY, WEG_ID INTEGER, N INTEGER);
        INSERT INTO LAND VALUES (1, 'D', 'Deutschland');
        INSERT INTO REGIONEN VALUES (1, 'Sachsen', 1);
        INSERT INTO SKALEN VALUES (1, 'sächsisch', 'sächs.');
        INSERT INTO GEBIETE VALUES (1, 1, 'Rathen', 1);
        INSERT INTO GIPFEL VALUES (1, 1, NULL, 'Mönch', NULL, NULL, NULL, NULL, NULL, NULL);
        INSERT INTO GRADE VALUES (7, 'VIIa', 'VIIa');
        INSERT INTO WEGE VALUES (1, 1, 'Alter Weg', NULL, 7, NULL, NULL, 2, NULL, NULL, NULL, NULL);
        """
    )
    con.close()
    monkeypatch.setenv("TB_DB_PATH", str(db_path))
    with TestClient(backend.app) as c:
        r_list = c.get("/api/wege")
        assert r_list.status_code == 200
        items = r_list.json()["items"]
        assert items[0]["GRDSP_TEXT"] is None and items[0]["GRDO"] is None and items[0]["STATUS_TEXT"] is None

        r_tree = c.get("/api/wege/tree?level=wege&parent_id=1")
        assert r_tree.status_code == 200
        assert r_tree.json()["items"][0]["GRDSP_TEXT"] is None

        r_gip = c.get("/api/gipfel/1")
        assert r_gip.status_code == 200
        assert r_gip.json()["wege"][0]["GRDSP_TEXT"] is None

        r_det = c.get("/api/wege/1")
        assert r_det.status_code == 200
        d = r_det.json()
        assert d["GRDSP_TEXT"] is None and d["SI_AKZ"] is None and d["AUSRICHTUNG_HR"] is None
        assert d["lage"] == [] and d["eignung"] == [] and d["info"] == []
        assert d["parent_weg"] is None and d["varianten"] == []


def test_edit_ready_details_preserve_optional_metadata(client):
    with sqlite3.connect(backend.get_db_path()) as con:
        con.executescript('''
            ALTER TABLE LAND ADD COLUMN TYPISCH TEXT;
            ALTER TABLE REGIONEN ADD COLUMN POSNR INTEGER;
            ALTER TABLE GEBIETE ADD COLUMN POSNR INTEGER;
            ALTER TABLE GIPFEL ADD COLUMN POSNR INTEGER;
            UPDATE LAND SET TYPISCH = 'T' WHERE ID = 1;
            UPDATE REGIONEN SET POSNR = 7 WHERE ID = 1;
            UPDATE GEBIETE SET POSNR = 9, X = 'T' WHERE ID = 10;
            UPDATE GIPFEL SET POSNR = 11 WHERE ID = 100;
            UPDATE WEGE SET POSNR = 13 WHERE ID = 1000;
        ''')
    assert client.get('/api/laender/1').json()['TYPISCH'] == 'T'
    assert client.get('/api/regionen/1').json()['POSNR'] == 7
    area = client.get('/api/gebiete/10').json()
    assert area['POSNR'] == 9 and area['X'] == 'T'
    assert client.get('/api/gipfel/100').json()['POSNR'] == 11
    assert client.get('/api/wege/1000').json()['POSNR'] == 13
    member = client.get('/api/begehungen/5000').json()['seilschaft'][0]
    assert member['ART_ID'] == 1 and member['STIL_ID'] == 1
    assert member['ART'] and member['STIL']


@pytest.mark.parametrize('missing_lookup', [False, True])
def test_route_attributes_keep_ids_with_duplicate_or_missing_labels(client, missing_lookup):
    with sqlite3.connect(backend.get_db_path()) as con:
        con.executescript('''
            ALTER TABLE VC ADD COLUMN POSNR INTEGER;
            INSERT INTO C (ID, CHARAKTER) VALUES (71, 'same'), (72, 'same');
            INSERT INTO VC (ID, WEG_ID, C, POSNR) VALUES
                (71, 1000, 71, 2), (72, 1000, 72, 1);
        ''')
        if missing_lookup:
            con.execute('DROP TABLE C')
    refs = client.get('/api/wege/1000').json()['charakter']
    assert [(r['ID'], r['POSNR']) for r in refs] == [(72, 1), (71, 2)]
    assert [r['CHARAKTER'] for r in refs] == (['72', '71'] if missing_lookup else ['same', 'same'])


def test_edit_ready_missing_optional_columns_and_ids(client):
    assert client.get('/api/laender/1').json()['TYPISCH'] is None
    assert client.get('/api/regionen/1').json()['POSNR'] is None
    assert client.get('/api/gebiete/10').json()['POSNR'] is None
    assert client.get('/api/gipfel/100').json()['POSNR'] is None
    for resource in ('laender', 'regionen', 'gebiete', 'gipfelgruppen', 'gipfel', 'wege', 'begehungen'):
        response = client.get(f'/api/{resource}/999999')
        assert response.status_code == 200 and response.json() == {}


EDIT_LOOKUPS = {
    'gesteine': 'GESTEINE', 'skalen': 'SKALEN', 'q': 'Q', 'si': 'SI',
    'grdsprung': 'GRDSPRUNG', 'ausrichtung': 'AUSRICHTUNG', 'status': 'STATUS',
    'wertungheini': 'WERTUNGHEINI', 'wertungkkf': 'WERTUNGKKF',
    'a': 'A', 'c': 'C', 'e': 'E', 'info': 'INFO', 'lage': 'LAGE', 'n': 'N', 's': 'S',
}


@pytest.fixture
def canonical_client(tmp_path):
    db_path = tmp_path / 'canonical.sqlite'
    root = Path(__file__).parent
    with sqlite3.connect(db_path) as con:
        con.executescript((root / 'schema/schema.sql').read_text(encoding='utf-8'))
        con.executescript((root / 'schema/seed_reference.sql').read_text(encoding='utf-8'))
    yield from _use_db(db_path)


@pytest.mark.parametrize('endpoint,table', EDIT_LOOKUPS.items())
def test_edit_lookup_is_typed_ordered_and_binary_free(canonical_client, endpoint, table):
    response = canonical_client.get(f'/api/{endpoint}')
    assert response.status_code == 200
    data = response.json()
    assert data and [r['ID'] for r in data] == sorted(r['ID'] for r in data)
    assert all(not {'GIF', 'SYMBOL', 'G_SYMBOL', 'W_SYMBOL', 'K_SYMBOL'} & r.keys() for r in data)
    schema = backend.app.openapi()['paths'][f'/api/{endpoint}']['get']['responses']['200']
    assert '$ref' in schema['content']['application/json']['schema']['items']
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute(f'DROP TABLE "{table}"')
    missing = canonical_client.get(f'/api/{endpoint}')
    assert missing.status_code == 200 and missing.json() == []


def test_edit_lookups_keep_zero_and_group_parent_scope(client):
    assert 0 in [r['ID'] for r in client.get('/api/si').json()]
    with sqlite3.connect(backend.get_db_path()) as con:
        con.executescript('''
            INSERT INTO GIPFELGRUPPEN (ID, GEBIET_ID, GRUPPE) VALUES
                (71, 10, 'Empty group'), (72, 20, 'Other group');
        ''')
    response = client.get('/api/gipfelgruppen?gebiet_id=10')
    assert response.status_code == 200
    assert response.json() == [{'ID': 71, 'GEBIET_ID': 10, 'GRUPPE': 'Empty group'}]
    assert client.get('/api/gipfelgruppen?gebiet_id=999').json() == []
    assert len(client.get('/api/gipfelgruppen').json()) == 2


@pytest.mark.parametrize('missing', ['column', 'pk', 'fk'])
def test_affected_table_guard_rejects_missing_integrity(canonical_client, missing):
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('DROP TABLE REGIONEN')
        columns = 'ID INTEGER' + (' PRIMARY KEY' if missing != 'pk' else '')
        columns += ', LAND_ID INTEGER, REGION TEXT'
        if missing != 'column':
            columns += ', POSNR INTEGER'
        if missing != 'fk':
            columns += ', FOREIGN KEY (LAND_ID) REFERENCES LAND(ID) ON DELETE RESTRICT'
        con.execute(f'CREATE TABLE REGIONEN ({columns})')
        with pytest.raises(HTTPException) as error:
            backend._ensure_table_writable(con, 'REGIONEN', ('REGION', 'POSNR'), (('LAND_ID', 'LAND', 'ID'),))
        assert error.value.status_code == 503
        assert con.execute('SELECT COUNT(*) FROM REGIONEN').fetchone()[0] == 0
    # Supported unrelated reads remain operational.
    assert canonical_client.get('/api/si').status_code == 200


def test_affected_table_guard_is_scoped_to_the_requested_table(canonical_client):
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('DROP TABLE INFO')
        backend._ensure_table_writable(con, 'LAND', ('LAND', 'NKZ', 'TYPISCH'))
        backend._ensure_table_writable(con, 'REGIONEN', ('REGION', 'POSNR'), (('LAND_ID', 'LAND', 'ID'),))
        with pytest.raises(HTTPException) as error:
            backend._ensure_table_writable(con, 'DOES_NOT_EXIST', ('ID',))
        assert error.value.status_code == 503
    assert canonical_client.get('/api/info').json() == []


def test_affected_table_guard_preserves_minimal_reads_and_unrelated_writes(client):
    with sqlite3.connect(backend.get_db_path()) as con:
        with pytest.raises(HTTPException) as error:
            backend._ensure_table_writable(con, 'REGIONEN', ('REGION', 'POSNR', 'B'))
        assert error.value.status_code == 503
    assert client.get('/api/regionen/1').status_code == 200
    assert client.post('/api/personen', json={'NAME': 'Unrelated'}).status_code == 201


def test_upper_country_region_writes_round_trip(canonical_client):
    country = canonical_client.post('/api/laender', json={'LAND': ' Testland ', 'NKZ': ' TL ', 'TYPISCH': 'T'})
    assert country.status_code == 201
    land = country.json()
    assert land['LAND'] == 'Testland' and land['NKZ'] == 'TL' and land['TYPISCH'] == 'T'
    assert land['regionen'] == [] and land['N_WEGE'] == 0
    region = canonical_client.post('/api/regionen', json={
        'REGION': ' First ', 'LAND_ID': land['ID'], 'NAME2': ' Alternate ', 'NOTIZ': ' Note ', 'B': 'T',
    })
    assert region.status_code == 201
    data = region.json()
    assert data['REGION'] == 'First' and data['LAND_ID'] == land['ID'] and data['LAND'] == 'Testland'
    assert data['NAME2'] == 'Alternate' and data['NOTIZ'] == 'Note' and data['B'] == 'T'
    updated = canonical_client.put(f"/api/regionen/{data['ID']}", json={'REGION': 'Renamed'})
    assert updated.status_code == 200
    assert updated.json()['NAME2'] == 'Alternate' and updated.json()['B'] == 'T'
    cleared = canonical_client.put(f"/api/regionen/{data['ID']}", json={'REGION': 'Renamed', 'LAND_ID': None, 'NAME2': None})
    assert cleared.status_code == 200
    assert cleared.json()['LAND_ID'] is None and cleared.json()['NAME2'] is None
    renamed_land = canonical_client.put(f"/api/laender/{land['ID']}", json={'LAND': 'Renamed', 'NKZ': 'TL'})
    assert renamed_land.status_code == 200 and renamed_land.json()['TYPISCH'] == 'T'
    assert canonical_client.post('/api/regionen', json={'REGION': 'No country'}).json()['LAND_ID'] is None


@pytest.mark.parametrize('resource,payload', [
    ('laender', {'LAND': ' ', 'NKZ': 'TL'}), ('laender', {'LAND': 'Valid', 'NKZ': ' '}),
    ('laender', {'LAND': 'Valid', 'NKZ': 'TL', 'TYPISCH': 'X'}),
    ('regionen', {'REGION': ' '}), ('regionen', {'REGION': 'Valid', 'B': 'X'}),
    ('regionen', {'REGION': 'Valid', 'LAND_ID': 999999}),
])
def test_upper_country_region_invalid_writes_are_atomic(canonical_client, resource, payload):
    table = 'LAND' if resource == 'laender' else 'REGIONEN'
    with sqlite3.connect(backend.get_db_path()) as con:
        before = con.execute(f'SELECT * FROM {table}').fetchall()
    assert canonical_client.post(f'/api/{resource}', json=payload).status_code == 422
    with sqlite3.connect(backend.get_db_path()) as con:
        assert con.execute(f'SELECT * FROM {table}').fetchall() == before


def test_upper_country_region_missing_ids(canonical_client):
    assert canonical_client.put('/api/laender/99999', json={'LAND': 'Missing', 'NKZ': 'M'}).status_code == 404
    assert canonical_client.put('/api/regionen/99999', json={'REGION': 'Missing'}).status_code == 404


def test_upper_country_region_schema_errors(client):
    assert client.post('/api/laender', json={'LAND': 'Blocked', 'NKZ': 'B'}).status_code == 503
    assert client.post('/api/regionen', json={'REGION': 'Blocked'}).status_code == 503


def _canonical_region(client):
    country = client.post('/api/laender', json={'LAND': 'Testland', 'NKZ': 'TL'})
    assert country.status_code == 201
    region = client.post('/api/regionen', json={'REGION': 'Region', 'LAND_ID': country.json()['ID']})
    assert region.status_code == 201
    return region.json()


def test_upper_area_group_round_trip(canonical_client):
    region = _canonical_region(canonical_client)
    rock_id = canonical_client.get('/api/gesteine').json()[0]['ID']
    scale_id = canonical_client.get('/api/skalen').json()[0]['ID']
    response = canonical_client.post('/api/gebiete', json={
        'GEBIET': ' Area ', 'REGION_ID': region['ID'], 'NAME2': 'Alias', 'NOTIZ': 'Note',
        'GESTEIN': rock_id, 'SKALA': scale_id, 'Q': 0, 'B': 'T',
    })
    assert response.status_code == 201
    area = response.json()
    assert area['GESTEIN_ID'] == rock_id and area['SKALA_ID'] == scale_id
    assert area['Q'] == 0 and area['B'] == 'T' and area['GEBIET'] == 'Area'
    update = canonical_client.put(f"/api/gebiete/{area['ID']}", json={'GEBIET': 'Renamed', 'REGION_ID': region['ID']})
    assert update.status_code == 200
    assert update.json()['Q'] == 0 and update.json()['NAME2'] == 'Alias' and update.json()['B'] == 'T'
    group = canonical_client.post('/api/gipfelgruppen', json={
        'GRUPPE': ' Group ', 'GEBIET_ID': area['ID'], 'QGR': 0, 'KINDFGR': 0, 'B': 'T', 'NOTIZ': 'Group note',
    })
    assert group.status_code == 201
    data = group.json()
    assert data['QGR'] == 0 and data['KINDFGR'] == 0 and data['B'] == 'T'
    update = canonical_client.put(f"/api/gipfelgruppen/{data['ID']}", json={
        'GRUPPE': 'Renamed', 'GEBIET_ID': area['ID'], 'QGR': None, 'NOTIZ': None,
    })
    assert update.status_code == 200
    assert update.json()['QGR'] is None and update.json()['NOTIZ'] is None
    assert update.json()['KINDFGR'] == 0 and update.json()['B'] == 'T'
    assert canonical_client.put('/api/gebiete/99999', json={'GEBIET': 'Missing', 'REGION_ID': region['ID']}).status_code == 404
    assert canonical_client.put('/api/gipfelgruppen/99999', json={'GRUPPE': 'Missing', 'GEBIET_ID': area['ID']}).status_code == 404


@pytest.mark.parametrize('field,value', [('REGION_ID', 999999), ('GESTEIN', 999999), ('SKALA', 999999), ('Q', 999999), ('B', 'X'), ('GEBIET', ' ')])
def test_upper_area_invalid_references_leave_rows_unchanged(canonical_client, field, value):
    region = _canonical_region(canonical_client)
    payload = {'GEBIET': 'Area', 'REGION_ID': region['ID'], field: value}
    response = canonical_client.post('/api/gebiete', json=payload)
    assert response.status_code == 422
    with sqlite3.connect(backend.get_db_path()) as con:
        assert con.execute('SELECT COUNT(*) FROM GEBIETE').fetchone()[0] == 0


@pytest.mark.parametrize('field,value', [('GEBIET_ID', 999999), ('QGR', 999999), ('KINDFGR', 999999), ('B', 'X'), ('GRUPPE', ' ')])
def test_upper_group_invalid_references_leave_rows_unchanged(canonical_client, field, value):
    region = _canonical_region(canonical_client)
    area = canonical_client.post('/api/gebiete', json={'GEBIET': 'Area', 'REGION_ID': region['ID']}).json()
    response = canonical_client.post('/api/gipfelgruppen', json={'GRUPPE': 'Group', 'GEBIET_ID': area['ID'], field: value})
    assert response.status_code == 422
    with sqlite3.connect(backend.get_db_path()) as con:
        assert con.execute('SELECT COUNT(*) FROM GIPFELGRUPPEN').fetchone()[0] == 0


@pytest.mark.parametrize('fail_move', [False, True])
def test_upper_group_move_preserves_subtree_and_rolls_back(canonical_client, fail_move):
    region = _canonical_region(canonical_client)
    first = canonical_client.post('/api/gebiete', json={'GEBIET': 'First', 'REGION_ID': region['ID']}).json()
    second = canonical_client.post('/api/gebiete', json={'GEBIET': 'Second', 'REGION_ID': region['ID']}).json()
    group = canonical_client.post('/api/gipfelgruppen', json={'GRUPPE': 'Group', 'GEBIET_ID': first['ID'], 'NOTIZ': 'Keep'}).json()
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('INSERT INTO GIPFEL (ID, GEBIET_ID, GRUPPE_ID, GIPFEL, PRIVAT, POSNR) VALUES (100, ?, ?, ?, ?, ?)',
                    (first['ID'], group['ID'], 'Summit', 'F', 7))
        con.executescript('''
            INSERT INTO WEGE (ID, GIPFEL_ID, WEG, POSNR) VALUES (100, 100, 'Route', 5);
            INSERT INTO BEGEHUNGEN (ID, WEG_ID, DATUM, NOTIZ) VALUES (100, 100, '2025-01-01', 'Keep ascent');
        ''')
        before_routes = con.execute('SELECT * FROM WEGE').fetchall()
        before_ascents = con.execute('SELECT * FROM BEGEHUNGEN').fetchall()
        if fail_move:
            con.executescript("CREATE TRIGGER refuse_summit_move BEFORE UPDATE OF GEBIET_ID ON GIPFEL BEGIN SELECT RAISE(ABORT, 'blocked'); END;")
    response = canonical_client.put(f"/api/gipfelgruppen/{group['ID']}", json={'GRUPPE': 'Renamed', 'GEBIET_ID': second['ID']})
    assert response.status_code == (422 if fail_move else 200)
    with sqlite3.connect(backend.get_db_path()) as con:
        expected_area = first['ID'] if fail_move else second['ID']
        assert con.execute('SELECT GEBIET_ID FROM GIPFELGRUPPEN WHERE ID = ?', (group['ID'],)).fetchone()[0] == expected_area
        assert con.execute('SELECT GEBIET_ID, GRUPPE_ID, POSNR FROM GIPFEL WHERE ID = 100').fetchone() == (expected_area, group['ID'], 7 if fail_move else 1)
        assert con.execute('SELECT * FROM WEGE').fetchall() == before_routes
        assert con.execute('SELECT * FROM BEGEHUNGEN').fetchall() == before_ascents
    detail = canonical_client.get(f"/api/gipfelgruppen/{group['ID']}").json()
    assert detail['NOTIZ'] == 'Keep'
    assert detail['GRUPPE'] == ('Group' if fail_move else 'Renamed')
    assert detail['gipfel'][0]['ID'] == 100


def test_upper_region_area_moves_validate_and_preserve_descendants(canonical_client):
    region = _canonical_region(canonical_client)
    other_land = canonical_client.post('/api/laender', json={'LAND': 'Other', 'NKZ': 'O'}).json()
    other_region = canonical_client.post('/api/regionen', json={'REGION': 'Other', 'LAND_ID': other_land['ID']}).json()
    area = canonical_client.post('/api/gebiete', json={'GEBIET': 'Area', 'REGION_ID': region['ID'], 'NOTIZ': 'Keep'}).json()
    group = canonical_client.post('/api/gipfelgruppen', json={'GRUPPE': 'Group', 'GEBIET_ID': area['ID']}).json()
    moved_region = canonical_client.put(f"/api/regionen/{region['ID']}", json={'REGION': 'Region', 'LAND_ID': other_land['ID']})
    assert moved_region.status_code == 200 and moved_region.json()['LAND'] == 'Other'
    moved_area = canonical_client.put(f"/api/gebiete/{area['ID']}", json={'GEBIET': 'Area', 'REGION_ID': other_region['ID']})
    assert moved_area.status_code == 200 and moved_area.json()['NOTIZ'] == 'Keep'
    assert canonical_client.get(f"/api/gipfelgruppen/{group['ID']}").json()['REGION_ID'] == other_region['ID']
    failed = canonical_client.put(f"/api/gebiete/{area['ID']}", json={'GEBIET': 'Bad', 'REGION_ID': 99999})
    assert failed.status_code == 422
    assert canonical_client.get(f"/api/gebiete/{area['ID']}").json()['GEBIET'] == 'Area'


def test_summit_write_full_metadata_and_lossless_update(canonical_client):
    region = _canonical_region(canonical_client)
    area = canonical_client.post('/api/gebiete', json={'GEBIET': 'Area', 'REGION_ID': region['ID']}).json()
    group = canonical_client.post('/api/gipfelgruppen', json={'GRUPPE': 'Group', 'GEBIET_ID': area['ID']}).json()
    payload = {'GIPFEL': 'Summit', 'GEBIET_ID': area['ID'], 'GRUPPE_ID': group['ID'],
               'NAME2': 'Alias', 'QG': 0, 'KINDF': 0, 'B': 'T', 'X': 'T', 'PRIVAT': 'T',
               'GPS_B': 0, 'GPS_L': 0, 'STATUS': 2, 'SPERRDATAB': 46, 'SPERRDATBIS': 45, 'NOTIZ': 'Keep'}
    response = canonical_client.post('/api/gipfel', json=payload)
    assert response.status_code == 201
    detail = response.json()
    assert all(detail[k] == v for k, v in payload.items())
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('UPDATE GIPFEL SET GIP_GUID = ?, GIPFEL_MID = ? WHERE ID = ?', ('source-guid', 71, detail['ID']))
    update = canonical_client.put(f"/api/gipfel/{detail['ID']}", json={'GIPFEL': 'Renamed', 'GEBIET_ID': area['ID']})
    assert update.status_code == 200
    assert all(update.json()[k] == v for k, v in payload.items() if k != 'GIPFEL')
    with sqlite3.connect(backend.get_db_path()) as con:
        assert con.execute('SELECT GIP_GUID, GIPFEL_MID FROM GIPFEL WHERE ID = ?', (detail['ID'],)).fetchone() == ('source-guid', 71)
    cleared = canonical_client.put(f"/api/gipfel/{detail['ID']}", json={
        'GIPFEL': 'Renamed', 'GEBIET_ID': area['ID'], 'GRUPPE_ID': None, 'SPERRDATBIS': None,
    })
    assert cleared.status_code == 200
    assert cleared.json()['GRUPPE_ID'] is None and cleared.json()['SPERRDATBIS'] is None
    assert cleared.json()['SPERRDATAB'] == 46


@pytest.mark.parametrize('field,value', [('SPERRDATAB', -1), ('SPERRDATBIS', 366), ('B', 'X'), ('KINDF', 99), ('STATUS', 99999)])
def test_summit_write_rejects_invalid_metadata(canonical_client, field, value):
    region = _canonical_region(canonical_client)
    area = canonical_client.post('/api/gebiete', json={'GEBIET': 'Area', 'REGION_ID': region['ID']}).json()
    response = canonical_client.post('/api/gipfel', json={'GIPFEL': 'Summit', 'GEBIET_ID': area['ID'], field: value})
    assert response.status_code == 422
    with sqlite3.connect(backend.get_db_path()) as con:
        assert con.execute('SELECT COUNT(*) FROM GIPFEL').fetchone()[0] == 0


def test_summit_group_mismatch_and_explicit_clear(canonical_client):
    region = _canonical_region(canonical_client)
    area = canonical_client.post('/api/gebiete', json={'GEBIET': 'Area', 'REGION_ID': region['ID']}).json()
    other = canonical_client.post('/api/gebiete', json={'GEBIET': 'Other', 'REGION_ID': region['ID']}).json()
    group = canonical_client.post('/api/gipfelgruppen', json={'GRUPPE': 'Group', 'GEBIET_ID': area['ID']}).json()
    summit = canonical_client.post('/api/gipfel', json={'GIPFEL': 'Summit', 'GEBIET_ID': area['ID'], 'GRUPPE_ID': group['ID']}).json()
    assert canonical_client.put(f"/api/gipfel/{summit['ID']}", json={'GIPFEL': 'Summit', 'GEBIET_ID': other['ID']}).status_code == 422
    response = canonical_client.put(f"/api/gipfel/{summit['ID']}", json={'GIPFEL': 'Summit', 'GEBIET_ID': other['ID'], 'GRUPPE_ID': None})
    assert response.status_code == 200 and response.json()['GRUPPE_ID'] is None


def test_summit_minimal_write_preserves_unsupplied_metadata(client):
    response = client.put('/api/gipfel/100', json={'GIPFEL': 'Renamed', 'GEBIET_ID': 10})
    assert response.status_code == 200
    assert response.json()['H'] == 381
    # New metadata requires its own column, without disabling ordinary legacy writes.
    assert client.put('/api/gipfel/100', json={'GIPFEL': 'Renamed', 'GEBIET_ID': 10, 'KINDF': 0}).status_code == 503


def test_route_scalar_write_and_lossless_update(client):
    payload = {'WEG': 'Full route', 'GIPFEL_ID': 100, 'NAME2': 'Alias', 'GRDX': 7, 'GRDXOU': 8, 'GRDXRP': 8,
               'GRDSP': 2, 'GRDO': '6+', 'SI': 0, 'AUSRICHTUNG': 4, 'B': 'T', 'X': 'T', 'STATUS': 3,
               'NR': 12, 'EB_TEXT': 'Historical text', 'EBEG': 1905, 'NOTIZ': 'Keep', 'CRUX': 'Crux',
               'TIPP': 'Tip', 'BESCHREIBUNG': 'Description', 'PRIVAT': 'T', 'QW': 0,
               'A_HEINI': 'T', 'W_HEINI': 2, 'GRDX_HEINI': 7, 'GRDXOU_HEINI': 8, 'GRDXRP_HEINI': 8, 'GRDSP_HEINI': 2,
               'A_KKF': 'T', 'W_KKF': 14, 'GRDX_KKF': 7, 'GRDXOU_KKF': 8, 'GRDXRP_KKF': 8, 'GRDSP_KKF': 2}
    response = client.post('/api/wege', json=payload)
    assert response.status_code == 201
    detail = response.json()
    assert all(detail[k] == v for k, v in payload.items())
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('UPDATE WEGE SET WEG_GUID = ?, KEY_TT = ? WHERE ID = ?', ('source-guid', 71, detail['ID']))
    update = client.put(f"/api/wege/{detail['ID']}", json={'WEG': 'Renamed', 'GIPFEL_ID': 100})
    assert update.status_code == 200
    assert all(update.json()[k] == v for k, v in payload.items() if k != 'WEG')
    assert update.json()['WEG_GUID'] == 'source-guid' and update.json()['KEY_TT'] == 71
    assert update.json()['SI_AKZ'] == '±'
    cleared = client.put(f"/api/wege/{detail['ID']}", json={'WEG': 'Renamed', 'GIPFEL_ID': 100, 'GRDO': None, 'SI': None})
    assert cleared.status_code == 200 and cleared.json()['GRDO'] is None and cleared.json()['SI'] is None


@pytest.mark.parametrize('field,value', [('SI', 999), ('AUSRICHTUNG', 999), ('GRDSP', 999), ('W_HEINI', 999), ('W_KKF', 999), ('GRDX_HEINI', 999), ('STATUS', 999), ('B', 'X'), ('A_HEINI', 'X'), ('QW', 99)])
def test_route_scalar_invalid_update_rolls_back(client, field, value):
    with sqlite3.connect(backend.get_db_path()) as con:
        before = con.execute('SELECT * FROM WEGE WHERE ID = 1000').fetchone()
    response = client.put('/api/wege/1000', json={'WEG': 'Changed', 'GIPFEL_ID': 100, field: value})
    assert response.status_code == 422
    with sqlite3.connect(backend.get_db_path()) as con:
        assert con.execute('SELECT * FROM WEGE WHERE ID = 1000').fetchone() == before


def _canonical_summit(client):
    region = _canonical_region(client)
    area = client.post('/api/gebiete', json={'GEBIET': 'Area', 'REGION_ID': region['ID']}).json()
    summit = client.post('/api/gipfel', json={'GIPFEL': 'Summit', 'GEBIET_ID': area['ID']})
    assert summit.status_code == 201
    return summit.json()


def _attribute_ids():
    with sqlite3.connect(backend.get_db_path()) as con:
        return {name: [row[0] for row in con.execute(f'SELECT ID FROM "{lookup}" ORDER BY ID DESC LIMIT 2')]
                for name, (_, _, lookup, _) in backend.ROUTE_ATTRIBUTES.items()}


def test_route_attributes_replace_all_seven_and_preserve_omissions(canonical_client):
    summit = _canonical_summit(canonical_client)
    attributes = _attribute_ids()
    response = canonical_client.post('/api/wege', json={'WEG': 'Route', 'GIPFEL_ID': summit['ID'], **attributes})
    assert response.status_code == 201
    detail = response.json()
    for name, ids in attributes.items():
        assert [r['ID'] for r in detail[name]] == ids
        assert [r['POSNR'] for r in detail[name]] == list(range(1, len(ids) + 1))
    response = canonical_client.put(f"/api/wege/{detail['ID']}", json={
        'WEG': 'Renamed', 'GIPFEL_ID': summit['ID'], 'charakter': [],
    })
    assert response.status_code == 200 and response.json()['charakter'] == []
    for name in attributes:
        if name != 'charakter':
            assert response.json()[name] == detail[name]


@pytest.mark.parametrize('collection', list(backend.ROUTE_ATTRIBUTES))
def test_route_attributes_invalid_replacement_rolls_back(canonical_client, collection):
    summit = _canonical_summit(canonical_client)
    attributes = _attribute_ids()
    route = canonical_client.post('/api/wege', json={'WEG': 'Route', 'GIPFEL_ID': summit['ID'], **attributes}).json()
    with sqlite3.connect(backend.get_db_path()) as con:
        before = {table: con.execute(f'SELECT * FROM "{table}" ORDER BY ID').fetchall()
                  for table in ['WEGE', *[m[0] for m in backend.ROUTE_ATTRIBUTES.values()]]}
    for invalid in ([999999], [attributes[collection][0]] * 2, None):
        response = canonical_client.put(f"/api/wege/{route['ID']}", json={
            'WEG': 'Changed', 'GIPFEL_ID': summit['ID'], **attributes, collection: invalid,
        })
        assert response.status_code == 422
        with sqlite3.connect(backend.get_db_path()) as con:
            assert all(con.execute(f'SELECT * FROM "{table}" ORDER BY ID').fetchall() == rows for table, rows in before.items())


def test_route_attributes_database_failure_rolls_back_every_change(canonical_client):
    summit = _canonical_summit(canonical_client)
    attributes = _attribute_ids()
    route = canonical_client.post('/api/wege', json={'WEG': 'Route', 'GIPFEL_ID': summit['ID'], **attributes}).json()
    with sqlite3.connect(backend.get_db_path()) as con:
        con.executescript("CREATE TRIGGER refuse_info BEFORE INSERT ON VI BEGIN SELECT RAISE(ABORT, 'blocked'); END;")
    response = canonical_client.put(f"/api/wege/{route['ID']}", json={'WEG': 'Changed', 'GIPFEL_ID': summit['ID'], **attributes})
    assert response.status_code == 422
    assert canonical_client.get(f"/api/wege/{route['ID']}").json() == route


def test_route_and_summit_moves_preserve_source_fields_and_descendants(canonical_client):
    summit = _canonical_summit(canonical_client)
    second = canonical_client.post('/api/gipfel', json={'GIPFEL': 'Second', 'GEBIET_ID': summit['GEBIET_ID']}).json()
    attrs = _attribute_ids()
    route = canonical_client.post('/api/wege', json={'WEG': 'Route', 'GIPFEL_ID': summit['ID'], **attrs}).json()
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('UPDATE WEGE SET WEG_GUID = ?, KEY_BDB = ?, KEY_TB5 = ? WHERE ID = ?', ('original', 71, 'legacy', route['ID']))
        con.execute('INSERT INTO BEGEHUNGEN (ID, WEG_ID, DATUM, BEG_GUID, DU, DU_TEXT, TB_BEGNR) VALUES (71, ?, ?, ?, ?, ?, ?)',
                    (route['ID'], '2025-01-01', 'ascent-guid', 'T', 'Historical', 99))
        con.row_factory = sqlite3.Row
        before_route = dict(con.execute('SELECT * FROM WEGE WHERE ID = ?', (route['ID'],)).fetchone())
        before_ascent = dict(con.execute('SELECT * FROM BEGEHUNGEN WHERE ID = 71').fetchone())
        before_joins = {table: con.execute(f'SELECT * FROM "{table}" ORDER BY ID').fetchall() for table, _, _, _ in backend.ROUTE_ATTRIBUTES.values()}
    moved = canonical_client.put(f"/api/wege/{route['ID']}", json={'WEG': 'Route', 'GIPFEL_ID': second['ID']})
    assert moved.status_code == 200 and moved.json()['GIPFEL'] == 'Second'
    for name in attrs:
        assert moved.json()[name] == route[name]
    with sqlite3.connect(backend.get_db_path()) as con:
        con.row_factory = sqlite3.Row
        after_route = dict(con.execute('SELECT * FROM WEGE WHERE ID = ?', (route['ID'],)).fetchone())
        assert all(after_route[k] == v for k, v in before_route.items() if k not in ('GIPFEL_ID', 'LASTUPDATE', 'POSNR'))
        assert dict(con.execute('SELECT * FROM BEGEHUNGEN WHERE ID = 71').fetchone()) == before_ascent
        assert all(con.execute(f'SELECT * FROM "{table}" ORDER BY ID').fetchall() == rows for table, rows in before_joins.items())
    region_id = summit['REGION_ID']
    area = canonical_client.post('/api/gebiete', json={'GEBIET': 'Destination', 'REGION_ID': region_id}).json()
    moved_summit = canonical_client.put(f"/api/gipfel/{second['ID']}", json={'GIPFEL': 'Second', 'GEBIET_ID': area['ID'], 'GRUPPE_ID': None})
    assert moved_summit.status_code == 200
    assert canonical_client.get(f"/api/wege/{route['ID']}").json()['GEBIET_ID'] == area['ID']
    with sqlite3.connect(backend.get_db_path()) as con:
        con.row_factory = sqlite3.Row
        assert dict(con.execute('SELECT * FROM BEGEHUNGEN WHERE ID = 71').fetchone()) == before_ascent


@pytest.mark.parametrize('gez', [None, 0, 1, 99])
def test_ascent_number_position_and_read_only_metadata(canonical_client, gez):
    summit = _canonical_summit(canonical_client)
    route = canonical_client.post('/api/wege', json={'WEG': 'Route', 'GIPFEL_ID': summit['ID']}).json()
    response = canonical_client.post('/api/begehungen', json={'WEG_ID': route['ID'], 'DATUM': '2025-01-01', 'GEZ': gez, 'POSNR': 7, 'NOTIZ': 'Keep'})
    assert response.status_code == 201
    ascent = response.json()
    assert ascent['GEZ'] == gez and ascent['POSNR'] == 1
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('UPDATE BEGEHUNGEN SET DU = ?, DU_TEXT = ?, TB_BEGNR = ?, TB_VORSTEIGER = ? WHERE ID = ?',
                    ('T', 'Historical', 71, 'Legacy', ascent['ID']))
        guid = con.execute('SELECT BEG_GUID FROM BEGEHUNGEN WHERE ID = ?', (ascent['ID'],)).fetchone()[0]
    response = canonical_client.put(f"/api/begehungen/{ascent['ID']}", json={'WEG_ID': route['ID'], 'DATUM': '2025-01-01'})
    assert response.status_code == 200
    assert response.json()['GEZ'] == gez and response.json()['POSNR'] == 1 and response.json()['NOTIZ'] == 'Keep'
    assert response.json()['DU'] == 'T' and response.json()['DU_TEXT'] == 'Historical'
    with sqlite3.connect(backend.get_db_path()) as con:
        assert con.execute('SELECT BEG_GUID, TB_BEGNR, TB_VORSTEIGER FROM BEGEHUNGEN WHERE ID = ?', (ascent['ID'],)).fetchone() == (guid, 71, 'Legacy')


@pytest.mark.parametrize('field,value', [('GEZ', -1), ('GEZ', 100), ('DATUM', '2025-02-30'), ('DATUM', '2025')])
def test_ascent_invalid_number_or_date_preserves_row_and_team(client, field, value):
    with sqlite3.connect(backend.get_db_path()) as con:
        before = con.execute('SELECT * FROM BEGEHUNGEN WHERE ID = 5000').fetchone()
        team = con.execute('SELECT * FROM SEILSCHAFT WHERE BEGEHUNG_ID = 5000').fetchall()
    response = client.put('/api/begehungen/5000', json={'WEG_ID': 1000, 'DATUM': '2025-01-01', 'seilschaft': [], field: value})
    assert response.status_code == 422
    with sqlite3.connect(backend.get_db_path()) as con:
        assert con.execute('SELECT * FROM BEGEHUNGEN WHERE ID = 5000').fetchone() == before
        assert con.execute('SELECT * FROM SEILSCHAFT WHERE BEGEHUNG_ID = 5000').fetchall() == team


def test_ascent_minimal_schema_preserves_omitted_team(client):
    response = client.put('/api/begehungen/5000', json={'WEG_ID': 1000, 'DATUM': '2025-01-01'})
    assert response.status_code == 200 and len(response.json()['seilschaft']) == 1
    assert client.put('/api/begehungen/5000', json={'WEG_ID': 1000, 'DATUM': '2025-01-01', 'GEZ': 1}).status_code == 503


@pytest.mark.parametrize('style,expected', [(None, 7), (1, 7), (2, 8), (3, 9), (11, 9), (13, 9)])
def test_ascent_grade_derives_from_style_and_role(client, style, expected):
    with sqlite3.connect(backend.get_db_path()) as con:
        con.executescript('''
            INSERT OR IGNORE INTO GRADE (GRDX, GRDR) VALUES (9, 'VIIc');
            INSERT OR REPLACE INTO BEGSTIL (ID, STIL, BEWERTUNG) VALUES
                (1, 'af', 1), (2, 'af (o.U.)', 2), (3, 'RP', 3), (11, 'flash', 3), (13, 'o.s.', 3);
            UPDATE WEGE SET GRDX = 7, GRDXOU = 8, GRDXRP = 9 WHERE ID = 1000;
        ''')
    response = client.post('/api/begehungen', json={'WEG_ID': 1000, 'DATUM': '2025-01-01',
        'seilschaft': [{'PERSON_ID': 1, 'ART': 1, 'STIL': style, 'V': 'F', 'VERSUCH': 'T', 'NOTIZ': 'Keep'}]})
    assert response.status_code == 201
    member = response.json()['seilschaft'][0]
    assert member['GRDXBEG'] == expected and member['V'] == 'T'
    assert member['VERSUCH'] == 'T' and member['NOTIZ'] == 'Keep'


@pytest.mark.parametrize('base,specific,expected', [(7, None, 7), (7, 0, 7), (None, None, None), (0, 0, None)])
def test_ascent_grade_missing_specific_or_saxon_grade_fallback(client, base, specific, expected):
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('UPDATE BEGSTIL SET BEWERTUNG = 3 WHERE ID = 2')
        con.execute('UPDATE WEGE SET GRDX = ?, GRDXRP = ?, GRDO = ? WHERE ID = 1000', (base, specific, '6a'))
    response = client.post('/api/begehungen', json={'WEG_ID': 1000, 'DATUM': '2025-01-01',
        'seilschaft': [{'PERSON_ID': 1, 'ART': 2, 'STIL': 2, 'V': 'T'}]})
    assert response.status_code == 201
    member = response.json()['seilschaft'][0]
    assert member['GRDXBEG'] == expected and member['V'] == 'F'


@pytest.mark.parametrize('grade', [8, None])
def test_ascent_grade_explicit_override_or_null_is_preserved(client, grade):
    response = client.post('/api/begehungen', json={'WEG_ID': 1000, 'DATUM': '2025-01-01',
        'seilschaft': [{'PERSON_ID': 1, 'ART': 1, 'GRDXBEG': grade}]})
    assert response.status_code == 201 and response.json()['seilschaft'][0]['GRDXBEG'] == grade


def test_ascent_invalid_grade_override_rolls_back_creation(client):
    with sqlite3.connect(backend.get_db_path()) as con:
        before = con.execute('SELECT COUNT(*) FROM BEGEHUNGEN').fetchone()[0]
    response = client.post('/api/begehungen', json={'WEG_ID': 1000, 'DATUM': '2025-01-01',
        'seilschaft': [{'PERSON_ID': 1, 'ART': 1, 'GRDXBEG': 99999}]})
    assert response.status_code == 422
    with sqlite3.connect(backend.get_db_path()) as con:
        assert con.execute('SELECT COUNT(*) FROM BEGEHUNGEN').fetchone()[0] == before


def test_ascent_team_replacement_preserves_notes_grades_order_and_empty_team(client):
    team = [{'PERSON_ID': 1, 'ART': 1, 'STIL': 1, 'GRDXBEG': 8, 'POSNR': 2, 'NOTIZ': 'Owner note'},
            {'PERSON_ID': 2, 'ART': 2, 'STIL': 2, 'GRDXBEG': 7, 'POSNR': 1, 'NOTIZ': 'Partner note'}]
    response = client.put('/api/begehungen/5000', json={'WEG_ID': 1000, 'DATUM': '2025-01-01', 'seilschaft': team})
    assert response.status_code == 200
    members = response.json()['seilschaft']
    assert [(m['PERSON_ID'], m['GRDXBEG'], m['NOTIZ']) for m in members] == [(1, 8, 'Owner note'), (2, 7, 'Partner note')]
    assert [m['V'] for m in members] == ['T', 'F']
    cleared = client.put('/api/begehungen/5000', json={'WEG_ID': 1000, 'DATUM': '2025-01-01', 'seilschaft': []})
    assert cleared.status_code == 200 and cleared.json()['seilschaft'] == []
    with sqlite3.connect(backend.get_db_path()) as con:
        assert con.execute('SELECT COUNT(*) FROM BEGEHUNGEN WHERE ID = 5000').fetchone()[0] == 1


@pytest.mark.parametrize('field', ['PERSON_ID', 'ART', 'STIL', 'GRDXBEG'])
def test_ascent_team_invalid_reference_rolls_back_entire_update(client, field):
    with sqlite3.connect(backend.get_db_path()) as con:
        before = con.execute('SELECT * FROM BEGEHUNGEN WHERE ID = 5000').fetchone()
        team = con.execute('SELECT * FROM SEILSCHAFT WHERE BEGEHUNG_ID = 5000 ORDER BY ID').fetchall()
    good = {'PERSON_ID': 1, 'ART': 1, 'STIL': 1, 'GRDXBEG': 7, 'NOTIZ': 'Changed'}
    bad = {'PERSON_ID': 2, 'ART': 2, 'STIL': 2, 'GRDXBEG': 8, field: 999999}
    response = client.put('/api/begehungen/5000', json={'WEG_ID': 1000, 'DATUM': '2025-01-02', 'NOTIZ': 'Changed', 'seilschaft': [good, bad]})
    assert response.status_code == 422
    with sqlite3.connect(backend.get_db_path()) as con:
        assert con.execute('SELECT * FROM BEGEHUNGEN WHERE ID = 5000').fetchone() == before
        assert con.execute('SELECT * FROM SEILSCHAFT WHERE BEGEHUNG_ID = 5000 ORDER BY ID').fetchall() == team


@pytest.mark.parametrize('positions,expected_ids,expected_position', [
    ([], [], 1), ([2, 1], [2, 1], 3), ([1, 1], [1, 2], 2),
    ([None, 3, None, 1], [4, 2, 1, 3], 5), ([-5, -2], [1, 2], 1),
    ([2**63 - 1, 1], [2, 1], 3), ([None, None], [1, 2], 3),
])
def test_position_append_handles_complete_scope_and_legacy_values(positions, expected_ids, expected_position):
    con = sqlite3.connect(':memory:', isolation_level=None)
    con.row_factory = sqlite3.Row
    try:
        con.execute('CREATE TABLE WEGE (ID INTEGER PRIMARY KEY, GIPFEL_ID INTEGER, POSNR INTEGER, NOTIZ TEXT)')
        con.executemany('INSERT INTO WEGE VALUES (?, 100, ?, ?)', [(i, pos, f'note-{i}') for i, pos in enumerate(positions, 1)])
        con.execute('INSERT INTO WEGE VALUES (99, 200, 999, ?)', ('outside',))
        con.execute('BEGIN IMMEDIATE')
        scope = backend._position_scope('WEGE', {'GIPFEL_ID': 100})
        assert [r['ID'] for r in backend._scope_positions(con, 'WEGE', scope)] == expected_ids
        allocated = backend._append_position(con, 'WEGE', scope)
        assert allocated == expected_position
        con.execute('INSERT INTO WEGE VALUES (100, 100, ?, ?)', (allocated, 'new'))
        con.execute('COMMIT')
        assert [r['ID'] for r in backend._scope_positions(con, 'WEGE', scope)] == [*expected_ids, 100]
        assert tuple(con.execute('SELECT POSNR, NOTIZ FROM WEGE WHERE ID = 99').fetchone()) == (999, 'outside')
        assert [r[0] for r in con.execute('SELECT NOTIZ FROM WEGE WHERE ID < 99 ORDER BY ID')] == [f'note-{i}' for i in range(1, len(positions) + 1)]
    finally:
        con.close()


def test_position_helpers_require_transactions_and_rollback_updates():
    con = sqlite3.connect(':memory:', isolation_level=None)
    con.row_factory = sqlite3.Row
    try:
        con.execute('CREATE TABLE REGIONEN (ID INTEGER PRIMARY KEY, LAND_ID INTEGER, POSNR INTEGER)')
        con.executescript('INSERT INTO REGIONEN VALUES (1, NULL, NULL), (2, NULL, NULL), (3, 7, NULL);')
        scope = backend._position_scope('REGIONEN', {'LAND_ID': None})
        with pytest.raises(RuntimeError):
            backend._append_position(con, 'REGIONEN', scope)
        con.execute('BEGIN IMMEDIATE')
        assert backend._append_position(con, 'REGIONEN', scope) == 3
        con.execute('ROLLBACK')
        assert all(r[0] is None for r in con.execute('SELECT POSNR FROM REGIONEN'))
    finally:
        con.close()


def test_positioned_creation_appends_at_each_geographic_level(canonical_client):
    region = _canonical_region(canonical_client)
    second_region = canonical_client.post('/api/regionen', json={'REGION': 'Second', 'LAND_ID': region['LAND_ID']}).json()
    assert region['POSNR'] == 1 and second_region['POSNR'] == 2
    area = canonical_client.post('/api/gebiete', json={'GEBIET': 'Area', 'REGION_ID': region['ID']}).json()
    second_area = canonical_client.post('/api/gebiete', json={'GEBIET': 'Second', 'REGION_ID': region['ID']}).json()
    assert area['POSNR'] == 1 and second_area['POSNR'] == 2
    summit = canonical_client.post('/api/gipfel', json={'GIPFEL': 'Summit', 'GEBIET_ID': area['ID']}).json()
    second_summit = canonical_client.post('/api/gipfel', json={'GIPFEL': 'Second', 'GEBIET_ID': area['ID']}).json()
    assert summit['POSNR'] == 1 and second_summit['POSNR'] == 2
    route = canonical_client.post('/api/wege', json={'WEG': 'Route', 'GIPFEL_ID': summit['ID']}).json()
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('UPDATE WEGE SET POSNR = NULL WHERE ID = ?', (route['ID'],))
    second_route = canonical_client.post('/api/wege', json={'WEG': 'Second', 'GIPFEL_ID': summit['ID'], 'POSNR': -999}).json()
    assert second_route['POSNR'] == 2
    assert canonical_client.get(f"/api/wege/{route['ID']}").json()['POSNR'] == 1
    updated = canonical_client.put(f"/api/wege/{route['ID']}", json={'WEG': 'Renamed', 'GIPFEL_ID': summit['ID']}).json()
    assert updated['POSNR'] == 1
    moved_route = canonical_client.put(f"/api/wege/{second_route['ID']}", json={'WEG': 'Second', 'GIPFEL_ID': second_summit['ID']}).json()
    assert moved_route['POSNR'] == 1
    moved_area = canonical_client.put(f"/api/gebiete/{second_area['ID']}", json={'GEBIET': 'Second', 'REGION_ID': second_region['ID']}).json()
    assert moved_area['POSNR'] == 1
    moved_summit = canonical_client.put(f"/api/gipfel/{second_summit['ID']}", json={'GIPFEL': 'Second', 'GEBIET_ID': second_area['ID'], 'GRUPPE_ID': None}).json()
    assert moved_summit['POSNR'] == 1


def test_ascent_append_is_day_scoped_and_team_order_ignores_creation_positions(client):
    # Existing ascent is outside any owner/view filtering performed by the caller.
    existing_date = client.get('/api/begehungen/5000').json()['DATUM']
    response = client.post('/api/begehungen', json={'WEG_ID': 1000, 'DATUM': existing_date, 'POSNR': -999,
        'seilschaft': [{'PERSON_ID': 1, 'ART': 1, 'POSNR': 99}, {'PERSON_ID': 2, 'ART': 2, 'POSNR': -99}]})
    assert response.status_code == 201
    ascent = response.json()
    assert ascent['POSNR'] == 2
    assert [m['POSNR'] for m in ascent['seilschaft']] == [1, 2]
    assert [m['PERSON_ID'] for m in ascent['seilschaft']] == [1, 2]
    assert client.get('/api/begehungen/5000').json()['POSNR'] == 1
    moved = client.put(f"/api/begehungen/{ascent['ID']}", json={'WEG_ID': 1000, 'DATUM': '2025-01-02'})
    assert moved.status_code == 200 and moved.json()['POSNR'] == 1
    assert client.put(f"/api/begehungen/{ascent['ID']}", json={'WEG_ID': 1000, 'DATUM': '2025-01-02', 'POSNR': 8}).status_code == 422


def test_group_membership_change_appends_after_existing_group_summits(canonical_client):
    summit = _canonical_summit(canonical_client)
    group = canonical_client.post('/api/gipfelgruppen', json={'GRUPPE': 'Group', 'GEBIET_ID': summit['GEBIET_ID']}).json()
    other = canonical_client.post('/api/gipfel', json={'GIPFEL': 'Other', 'GEBIET_ID': summit['GEBIET_ID'], 'GRUPPE_ID': group['ID']}).json()
    moved = canonical_client.put(f"/api/gipfel/{summit['ID']}", json={'GIPFEL': 'Summit', 'GEBIET_ID': summit['GEBIET_ID'], 'GRUPPE_ID': group['ID']})
    assert moved.status_code == 200 and moved.json()['POSNR'] == 2
    assert canonical_client.get(f"/api/gipfel/{other['ID']}").json()['POSNR'] == 1


def _seed_reorder_scopes():
    with sqlite3.connect(backend.get_db_path()) as con:
        con.executescript('''
            INSERT OR IGNORE INTO LAND (ID, NKZ, LAND) VALUES (71, 'A', 'A'), (72, 'B', 'B');
            INSERT INTO REGIONEN (ID, LAND_ID, REGION, POSNR) VALUES
                (71, 71, 'A', 3), (72, 71, 'B', NULL), (73, 71, 'C', 1), (99, 72, 'Outside', 8);
            INSERT INTO GEBIETE (ID, REGION_ID, GEBIET, POSNR) VALUES
                (71, 71, 'A', 3), (72, 71, 'B', NULL), (73, 71, 'C', 1), (99, 72, 'Outside', 8);
            INSERT INTO GIPFELGRUPPEN (ID, GEBIET_ID, GRUPPE) VALUES (71, 71, 'Group');
            INSERT INTO GIPFEL (ID, GEBIET_ID, GIPFEL, PRIVAT, POSNR) VALUES
                (71, 71, 'A', 'F', 3), (72, 71, 'B', 'F', NULL), (73, 71, 'C', 'F', 1), (99, 72, 'Outside', 'F', 8);
            INSERT INTO WEGE (ID, GIPFEL_ID, WEG, POSNR) VALUES
                (71, 71, 'A', 3), (72, 71, 'B', NULL), (73, 71, 'C', 1), (99, 72, 'Outside', 8);
            INSERT INTO BEGEHUNGEN (ID, WEG_ID, DATUM, POSNR) VALUES
                (71, 71, '2025-01-01', 3), (72, 72, '2025-01-01', NULL),
                (73, 73, '2025-01-01', 1), (99, 99, '2025-01-02', 8);
            INSERT INTO PERSONEN (ID, NAME) VALUES (71, 'Owner'), (72, 'Partner');
            INSERT INTO SEILSCHAFT (ID, BEGEHUNG_ID, PERSON_ID, ART, POSNR, NOTIZ) VALUES
                (71, 71, 71, 1, 3, 'A'), (72, 71, 72, 1, NULL, 'B'), (73, 71, 71, 1, 1, 'C'), (99, 72, 71, 1, 8, 'Outside');
        ''')


REORDER_ENTITIES = {
    'regionen': 'REGIONEN', 'gebiete': 'GEBIETE', 'gipfel': 'GIPFEL',
    'wege': 'WEGE', 'begehungen': 'BEGEHUNGEN', 'seilschaft': 'SEILSCHAFT',
}


@pytest.mark.parametrize('entity,table', REORDER_ENTITIES.items())
def test_reorder_persists_complete_scope_and_preserves_rows(canonical_client, entity, table):
    _seed_reorder_scopes()
    scope = {'datum': '2025-01-01'} if entity == 'begehungen' else {'parent_id': 71}
    with sqlite3.connect(backend.get_db_path()) as con:
        con.row_factory = sqlite3.Row
        before = {r['ID']: dict(r) for r in con.execute(f'SELECT * FROM "{table}"')}
    response = canonical_client.post(f'/api/{entity}/reorder', json={'id': 72, 'anchor_id': 73, 'placement': 'before', **scope})
    assert response.status_code == 200 and response.json()['ordered_ids'] == [72, 73, 71]
    assert response.json()['entity'] == entity
    with sqlite3.connect(backend.get_db_path()) as con:
        con.row_factory = sqlite3.Row
        after = {r['ID']: dict(r) for r in con.execute(f'SELECT * FROM "{table}"')}
        assert all(after[i][k] == value for i, row in before.items() for k, value in row.items() if k != 'POSNR')
        assert after[99] == before[99]
        assert [after[i]['POSNR'] for i in [72, 73, 71]] == [1, 2, 3]
    # Move relative to an anchor while omitting a middle sibling from the request.
    response = canonical_client.post(f'/api/{entity}/reorder', json={'id': 72, 'anchor_id': 71, 'placement': 'after', **scope})
    assert response.status_code == 200 and response.json()['ordered_ids'] == [73, 71, 72]
    for moved, anchor, expected in [(72, 99, 422), (99999, 71, 404), (71, 71, 422)]:
        assert canonical_client.post(f'/api/{entity}/reorder', json={'id': moved, 'anchor_id': anchor, 'placement': 'after', **scope}).status_code == expected


def test_reorder_group_scope_null_parent_validation_and_rollback(canonical_client):
    _seed_reorder_scopes()
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('UPDATE GIPFEL SET GRUPPE_ID = 71 WHERE ID = 72')
        con.execute('UPDATE REGIONEN SET LAND_ID = NULL WHERE ID IN (71, 72)')
    assert canonical_client.post('/api/gipfel/reorder', json={'id': 72, 'anchor_id': 71, 'placement': 'before', 'parent_id': 71}).status_code == 422
    response = canonical_client.post('/api/regionen/reorder', json={'id': 72, 'anchor_id': 71, 'placement': 'before', 'parent_id': None})
    assert response.status_code == 200 and response.json()['ordered_ids'] == [72, 71]
    with sqlite3.connect(backend.get_db_path()) as con:
        before = con.execute('SELECT * FROM WEGE ORDER BY ID').fetchall()
        con.executescript("CREATE TRIGGER refuse_position BEFORE UPDATE OF POSNR ON WEGE WHEN NEW.ID = 71 BEGIN SELECT RAISE(ABORT, 'blocked'); END;")
    response = canonical_client.post('/api/wege/reorder', json={'id': 72, 'anchor_id': 73, 'placement': 'before', 'parent_id': 71})
    assert response.status_code == 422
    with sqlite3.connect(backend.get_db_path()) as con:
        assert con.execute('SELECT * FROM WEGE ORDER BY ID').fetchall() == before
    assert canonical_client.post('/api/begehungen/reorder', json={'id': 71, 'anchor_id': 72, 'placement': 'before', 'datum': '2025-02-30'}).status_code == 422


def test_reorder_rejects_missing_position_schema(client):
    response = client.post('/api/regionen/reorder', json={'id': 1, 'anchor_id': 2, 'placement': 'before', 'parent_id': 1})
    assert response.status_code == 503
    # Countries and groups deliberately have no ordering endpoint.
    paths = backend.app.openapi()['paths']
    assert '/api/laender/reorder' not in paths and '/api/gipfelgruppen/reorder' not in paths


def test_default_position_order_is_consistent_across_tree_detail_and_lists(canonical_client):
    _seed_reorder_scopes()
    with sqlite3.connect(backend.get_db_path()) as con:
        con.executescript('''
            INSERT INTO GEBIETE (ID, REGION_ID, GEBIET) VALUES (74, 72, 'Region B area'), (75, 73, 'Region C area');
            INSERT INTO GIPFEL (ID, GEBIET_ID, GIPFEL, PRIVAT) VALUES
                (74, 72, 'Area B summit', 'F'), (75, 73, 'Area C summit', 'F'),
                (76, 74, 'Region B summit', 'F'), (77, 75, 'Region C summit', 'F');
            INSERT INTO WEGE (ID, GIPFEL_ID, WEG) VALUES
                (74, 73, 'Summit C route'), (75, 74, 'Area B route'), (76, 75, 'Area C route'),
                (77, 76, 'Region B route'), (78, 77, 'Region C route');
            INSERT INTO BEGEHUNGEN (ID, WEG_ID, DATUM, POSNR) VALUES (74, 71, '2025-01-01', 2);
        ''')
    expected = [73, 71, 72]
    for level, parent, detail_path, child_key in [
        ('region', 71, '/api/laender/71', 'regionen'),
        ('gebiet', 71, '/api/regionen/71', 'gebiete'),
        ('gebiet_children', 71, '/api/gebiete/71', 'gipfel'),
        ('wege', 71, '/api/gipfel/71', 'wege'),
    ]:
        tree = canonical_client.get(f'/api/wege/tree?level={level}&parent_id={parent}').json()
        assert [r['ID'] for r in tree.get('items', tree.get(child_key, []))] == expected
        detail = canonical_client.get(detail_path).json()
        assert [r['ID'] for r in detail[child_key]] == expected
    first = canonical_client.get('/api/wege?gipfel_id=71&page_size=2').json()
    second = canonical_client.get('/api/wege?gipfel_id=71&page_size=2&page=2').json()
    assert first['total'] == second['total'] == 3
    assert [r['ID'] for r in [*first['items'], *second['items']]] == expected
    assert [r['ID'] for r in canonical_client.get('/api/begehungen/zeit/2025/1/1').json()['items']] == [73, 74, 71, 72]
    assert [r['ID'] for r in canonical_client.get('/api/begehungen?only_mine=false').json()['items']] == [99, 73, 74, 71, 72]
    assert [r['ID'] for r in canonical_client.get('/api/wege/71').json()['begehungen']] == [74, 71]
    assert [r['ID'] for r in canonical_client.get('/api/begehungen/71').json()['seilschaft']] == expected


def test_day_reorder_updates_live_history_without_changing_totals_or_legacy_data(canonical_client):
    _seed_reorder_scopes()
    with sqlite3.connect(backend.get_db_path()) as con:
        con.executescript('''
            INSERT INTO NUTZER (ID, PERSON, AVATAR) VALUES (71, 71, 'F');
            UPDATE WEGE SET GIPFEL_ID = 72 WHERE ID = 72;
            UPDATE WEGE SET GIPFEL_ID = 73 WHERE ID = 73;
            INSERT INTO SEILSCHAFT (ID, BEGEHUNG_ID, PERSON_ID, ART) VALUES (74, 73, 71, 10);
            INSERT INTO BEGEHUNGEN (ID, WEG_ID, DATUM, POSNR, GEZ, TB_BEGNR) VALUES (74, 71, '2025-01-01', 4, 17, 71);
            INSERT INTO SEILSCHAFT (ID, BEGEHUNG_ID, PERSON_ID, ART, VERSUCH) VALUES (75, 74, 71, 1, 'T');
            UPDATE BEGEHUNGEN SET GEZ = 17, TB_BEGNR = 71 WHERE ID IN (71, 72, 73);
        ''')
        original = con.execute('SELECT ID, GEZ, TB_BEGNR FROM BEGEHUNGEN ORDER BY ID').fetchall()
    def counters(ascent):
        data = canonical_client.get(f'/api/begehungen/{ascent}').json()
        return data['OWNER_BEG_NR'], data['OWNER_VORSTIEG_NR']
    assert counters(73) == (1, 0)
    assert counters(71) == (2, 1)
    assert counters(72) == (3, 2)
    assert counters(74) == (None, None)
    assert [canonical_client.get(f'/api/gipfel/{i}').json()['OWNER_GIPFEL_NR'] for i in (73, 71, 72)] == [1, 2, 3]
    summary = canonical_client.get('/api/stats').json()['summary']
    result = canonical_client.post('/api/begehungen/reorder', json={
        'id': 72, 'anchor_id': 73, 'placement': 'before', 'datum': '2025-01-01',
    })
    assert result.status_code == 200
    assert counters(72) == (1, 1)
    assert counters(73) == (2, 1)
    assert counters(71) == (3, 2)
    assert counters(74) == (None, None)
    assert [canonical_client.get(f'/api/gipfel/{i}').json()['OWNER_GIPFEL_NR'] for i in (72, 73, 71)] == [1, 2, 3]
    assert canonical_client.get('/api/stats').json()['summary'] == summary
    with sqlite3.connect(backend.get_db_path()) as con:
        assert con.execute('SELECT ID, GEZ, TB_BEGNR FROM BEGEHUNGEN ORDER BY ID').fetchall() == original


@pytest.mark.parametrize('fixture_name', ['mixed_client', 'ownerless_client'])
@pytest.mark.parametrize('first,last,expected', [
    (None, 'Weber', 'Weber'), ('', 'Weber', 'Weber'), ('  ', 'Weber', 'Weber'),
    ('Anna', None, 'Anna'), ('Anna', '', 'Anna'), ('Anna', 'Weber', 'Anna Weber'),
    (None, None, ''), ('', '', ''),
])
def test_statistics_partner_names_are_null_safe_without_changing_counts(request, fixture_name, first, last, expected):
    client = request.getfixturevalue(fixture_name)
    before = client.get('/api/stats').json()
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('UPDATE PERSONEN SET VORNAME = ?, NAME = ? WHERE ID = 2', (first, last))
    response = client.get('/api/stats')
    assert response.status_code == 200
    after = response.json()
    assert expected in [p['NAME'] for p in after['top_partners']]
    assert all(isinstance(p['NAME'], str) for p in after['top_partners'])
    assert sorted(p['N'] for p in after['top_partners']) == sorted(p['N'] for p in before['top_partners'])
    assert after['summary'] == before['summary']


def test_statistics_accepts_partner_created_without_first_name(client):
    partner = client.post('/api/personen', json={'NAME': 'Weber'})
    assert partner.status_code == 201
    ascent = client.post('/api/begehungen', json={
        'WEG_ID': 1000, 'DATUM': '2025-01-01',
        'seilschaft': [{'PERSON_ID': 1, 'ART': 1}, {'PERSON_ID': partner.json()['ID'], 'ART': 2}],
    })
    assert ascent.status_code == 201
    response = client.get('/api/stats')
    assert response.status_code == 200
    assert {'NAME': 'Weber', 'N': 1} in response.json()['top_partners']


def _upper_delete_fixture(client):
    summit = _canonical_summit(client)
    outside = _canonical_summit(client)
    group = client.post('/api/gipfelgruppen', json={'GRUPPE': 'Group', 'GEBIET_ID': summit['GEBIET_ID']}).json()
    assert client.put(f"/api/gipfel/{summit['ID']}", json={'GIPFEL': 'Summit', 'GEBIET_ID': summit['GEBIET_ID'], 'GRUPPE_ID': group['ID']}).status_code == 200
    route = client.post('/api/wege', json={'WEG': 'Route', 'GIPFEL_ID': summit['ID'], **_attribute_ids()}).json()
    outside_route = client.post('/api/wege', json={'WEG': 'Outside variant', 'GIPFEL_ID': outside['ID'], 'VAR_ZU': route['ID']}).json()
    person = client.post('/api/personen', json={'NAME': 'Owner'}).json()
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('INSERT INTO NUTZER (ID, PERSON, AVATAR) VALUES (1, ?, ?)', (person['ID'], 'F'))
        con.execute('INSERT INTO MSL (WEG_ID, NSL) VALUES (?, 2)', (route['ID'],))
    ascent = client.post('/api/begehungen', json={'WEG_ID': route['ID'], 'DATUM': '2025-01-01',
        'seilschaft': [{'PERSON_ID': person['ID'], 'ART': 1}]}).json()
    note = client.post('/api/tagesnotizen', json={'DATUM': '2025-01-01', 'TITEL': 'Keep'}).json()
    return summit, group, route, ascent, person, note, outside, outside_route


@pytest.mark.parametrize('resource,key', [('laender', 'LAND_ID'), ('regionen', 'REGION_ID'), ('gebiete', 'GEBIET_ID'), ('gipfelgruppen', 'group')])
def test_upper_delete_warns_and_cascades_only_target_subtree(canonical_client, resource, key):
    summit, group, route, ascent, person, note, outside, outside_route = _upper_delete_fixture(canonical_client)
    record_id = group['ID'] if key == 'group' else summit[key]
    path = f'/api/{resource}/{record_id}'
    warning = canonical_client.delete(path)
    assert warning.status_code == 409
    counts = warning.json()['detail']['dependents']
    assert counts['GIPFEL'] == counts['WEGE'] == counts['BEGEHUNGEN'] == counts['SEILSCHAFT'] == counts['MSL'] == 1
    assert counts['WEGE_VAR_ZU'] == 1
    assert all(counts[m[0]] == 2 for m in backend.ROUTE_ATTRIBUTES.values())
    assert canonical_client.get(f"/api/gipfel/{summit['ID']}").json()['ID'] == summit['ID']
    result = canonical_client.delete(path + '?force=true')
    assert result.status_code == 200
    assert result.json()['deleted']['WEGE_VAR_ZU_CLEARED'] == 1
    assert canonical_client.get(f"/api/gipfel/{summit['ID']}").json() == {}
    assert canonical_client.get(f"/api/wege/{route['ID']}").json() == {}
    assert canonical_client.get(f"/api/begehungen/{ascent['ID']}").json() == {}
    assert canonical_client.get(f"/api/gipfel/{outside['ID']}").json()['ID'] == outside['ID']
    remaining = canonical_client.get(f"/api/wege/{outside_route['ID']}").json()
    assert remaining['WEG'] == 'Outside variant' and remaining['VAR_ZU'] is None
    with sqlite3.connect(backend.get_db_path()) as con:
        assert con.execute('SELECT NAME FROM PERSONEN WHERE ID = ?', (person['ID'],)).fetchone()[0] == 'Owner'
        assert con.execute('SELECT TITEL FROM TAGESNOTIZ WHERE ID = ?', (note['ID'],)).fetchone()[0] == 'Keep'
        assert con.execute('PRAGMA foreign_key_check').fetchall() == []


@pytest.mark.parametrize('resource', ['laender', 'regionen', 'gebiete', 'gipfelgruppen'])
def test_upper_delete_empty_targets_and_missing_ids(canonical_client, resource):
    country = canonical_client.post('/api/laender', json={'LAND': 'Empty', 'NKZ': 'E'}).json()
    target = country
    if resource != 'laender':
        target = canonical_client.post('/api/regionen', json={'REGION': 'Empty', 'LAND_ID': country['ID']}).json()
    if resource in ('gebiete', 'gipfelgruppen'):
        target = canonical_client.post('/api/gebiete', json={'GEBIET': 'Empty', 'REGION_ID': target['ID']}).json()
    if resource == 'gipfelgruppen':
        target = canonical_client.post('/api/gipfelgruppen', json={'GRUPPE': 'Empty', 'GEBIET_ID': target['ID']}).json()
    result = canonical_client.delete(f"/api/{resource}/{target['ID']}")
    assert result.status_code == 200
    assert sum(result.json()['deleted'].values()) == 1
    assert canonical_client.delete(f'/api/{resource}/999999').status_code == 404


def test_upper_delete_cleans_only_target_typed_tags_and_source_keys(canonical_client):
    summit, group, route, ascent, person, note, outside, outside_route = _upper_delete_fixture(canonical_client)
    with sqlite3.connect(backend.get_db_path()) as con:
        types = dict(con.execute('SELECT TYP, ID FROM ZIELTYPEN'))
        targets = [('Land', summit['LAND_ID']), ('Region', summit['REGION_ID']), ('Gebiet', summit['GEBIET_ID']),
                   ('Gruppe', group['ID']), ('Gipfel', summit['ID']), ('Weg', route['ID']),
                   ('Begehung', ascent['ID']), ('Seilschaft', ascent['seilschaft'][0]['ID'])]
        con.executemany('INSERT INTO FKEY (ZIEL_TYP, ZIEL_ID, QUELLE_ID, FKEY) VALUES (?, ?, 1, ?)',
                        [(types[name], target, f'target-{name}') for name, target in targets])
        con.executemany('INSERT INTO FKEY (ZIEL_TYP, ZIEL_ID, QUELLE_ID, FKEY) VALUES (?, ?, 1, ?)',
                        [(types['Person'], person['ID'], 'keep-person'), (types['Weg'], outside_route['ID'], 'keep-route')])
        con.executemany('INSERT INTO VTAG (ZIEL_TYP, ZIEL_ID, NUTZER_ID, TAG_ID, ZEITSTEMPEL) VALUES (?, ?, 1, 1, ?)',
                        [(types['Weg'], route['ID'], '2025-01-01'), (types['Person'], person['ID'], '2025-01-01'),
                         (types['Weg'], outside_route['ID'], '2025-01-01')])
        sources = con.execute('SELECT * FROM QUELLEN').fetchall()
    path = f"/api/laender/{summit['LAND_ID']}"
    warning = canonical_client.delete(path)
    assert warning.status_code == 409
    assert warning.json()['detail']['dependents']['FKEY'] == 8
    assert warning.json()['detail']['dependents']['VTAG'] == 1
    result = canonical_client.delete(path + '?force=true')
    assert result.status_code == 200
    assert result.json()['deleted']['FKEY'] == 8 and result.json()['deleted']['VTAG'] == 1
    with sqlite3.connect(backend.get_db_path()) as con:
        assert sorted(r[0] for r in con.execute('SELECT FKEY FROM FKEY')) == ['keep-person', 'keep-route']
        assert con.execute('SELECT COUNT(*) FROM VTAG').fetchone()[0] == 2
        assert con.execute('SELECT * FROM QUELLEN').fetchall() == sources
        assert con.execute('PRAGMA foreign_key_check').fetchall() == []


def test_upper_delete_refuses_unknown_foreign_keys_even_when_forced(canonical_client):
    summit, group, route, ascent, person, note, outside, outside_route = _upper_delete_fixture(canonical_client)
    with sqlite3.connect(backend.get_db_path()) as con:
        con.executescript('''CREATE TABLE EXTRA_REFERENCE (
            ID INTEGER PRIMARY KEY, WEG_ID INTEGER, BEG_ID INTEGER,
            FOREIGN KEY (WEG_ID) REFERENCES WEGE(ID) ON DELETE RESTRICT,
            FOREIGN KEY (BEG_ID) REFERENCES BEGEHUNGEN(ID) ON DELETE RESTRICT);''')
        con.execute('INSERT INTO EXTRA_REFERENCE VALUES (1, ?, ?)', (route['ID'], ascent['ID']))
        con.execute('INSERT INTO EXTRA_REFERENCE VALUES (2, ?, NULL)', (outside_route['ID'],))
    for suffix in ('', '?force=true'):
        response = canonical_client.delete(f"/api/laender/{summit['LAND_ID']}" + suffix)
        assert response.status_code == 409
        assert response.json()['detail']['blocked'] is True
        assert response.json()['detail']['dependents'] == {'EXTRA_REFERENCE': 1}
        assert canonical_client.get(f"/api/wege/{route['ID']}").json()['ID'] == route['ID']
    with sqlite3.connect(backend.get_db_path()) as con:
        assert con.execute('SELECT COUNT(*) FROM EXTRA_REFERENCE').fetchone()[0] == 2
        assert con.execute('PRAGMA foreign_key_check').fetchall() == []


def test_upper_delete_large_subtree_uses_bounded_parameters(canonical_client, monkeypatch):
    summit, group, route, ascent, person, note, outside, outside_route = _upper_delete_fixture(canonical_client)
    with sqlite3.connect(backend.get_db_path()) as con:
        con.executemany('INSERT INTO WEGE (ID, GIPFEL_ID, WEG) VALUES (?, ?, ?)',
                        [(10000 + i, summit['ID'], f'Route {i}') for i in range(2000)])
    original_connect = sqlite3.connect
    def limited_connect(*args, **kwargs):
        con = original_connect(*args, **kwargs)
        con.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER, 32)
        return con
    monkeypatch.setattr(backend.sqlite3, 'connect', limited_connect)
    response = canonical_client.delete(f"/api/laender/{summit['LAND_ID']}?force=true")
    assert response.status_code == 200 and response.json()['deleted']['WEGE'] == 2001
    assert canonical_client.get(f"/api/wege/{outside_route['ID']}").json()['ID'] == outside_route['ID']


def test_empty_hierarchy_is_reachable_and_geographic_scope_does_not_prune(canonical_client):
    country = canonical_client.post('/api/laender', json={'LAND': 'Empty country', 'NKZ': 'EC'}).json()
    assert any(r['ID'] == country['ID'] for r in canonical_client.get('/api/laender').json())
    region = canonical_client.post('/api/regionen', json={'REGION': 'Empty region', 'LAND_ID': country['ID']}).json()
    area = canonical_client.post('/api/gebiete', json={'GEBIET': 'Empty area', 'REGION_ID': region['ID']}).json()
    group = canonical_client.post('/api/gipfelgruppen', json={'GRUPPE': 'Empty group', 'GEBIET_ID': area['ID']}).json()
    summit = canonical_client.post('/api/gipfel', json={'GIPFEL': 'Ungrouped', 'GEBIET_ID': area['ID']}).json()
    grouped = canonical_client.post('/api/gipfel', json={'GIPFEL': 'Grouped', 'GEBIET_ID': area['ID'], 'GRUPPE_ID': group['ID']}).json()
    for level, parent_id, expected_id in [('region', country['ID'], region['ID']), ('gebiet', region['ID'], area['ID']), ('gruppe_gipfel', group['ID'], grouped['ID'])]:
        response = canonical_client.get('/api/wege/tree', params={'level': level, 'parent_id': parent_id})
        assert response.status_code == 200
        assert response.json()['items'][0]['ID'] == expected_id and response.json()['items'][0]['N_WEGE'] == 0
    children = canonical_client.get('/api/wege/tree', params={'level': 'gebiet_children', 'parent_id': area['ID']}).json()
    assert children['gruppen'] == [{'ID': group['ID'], 'GRUPPE': 'Empty group', 'N_GIPFEL': 1, 'N_WEGE': 0}]
    assert children['gipfel'] == [{'ID': summit['ID'], 'GIPFEL': 'Ungrouped', 'NAME2': None, 'N_WEGE': 0}]
    scoped = canonical_client.get('/api/wege/tree', params={'gipfel_id': grouped['ID']}).json()
    assert scoped['items'] == [{'ID': country['ID'], 'LAND': 'Empty country', 'N_WEGE': 0}]
    scoped_children = canonical_client.get('/api/wege/tree', params={'level': 'gebiet_children', 'parent_id': area['ID'], 'gipfel_id': grouped['ID']}).json()
    assert scoped_children['gruppen'][0]['ID'] == group['ID'] and scoped_children['gipfel'] == []
    assert canonical_client.get('/api/wege/tree', params={'land_id': 1, 'region_id': region['ID']}).json()['items'] == []
    assert canonical_client.get('/api/wege/tree', params={'gipfel_id': 999999}).json()['items'] == []
    for filters in ({'search': 'Empty'}, {'grdx_min': 0}, {'grdx_max': 10}):
        assert canonical_client.get('/api/wege/tree', params=filters).json()['items'] == []
    person = canonical_client.post('/api/personen', json={'NAME': 'Owner'}).json()
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('INSERT INTO NUTZER (ID, PERSON, AVATAR) VALUES (1, ?, ?)', (person['ID'], 'F'))
    assert canonical_client.get('/api/wege/tree?only_mine=true').json()['items'] == []


def _seed_canonical_route(canonical_client, *, typ: int = 0, name: str = 'Memory'):
    country = canonical_client.post('/api/laender', json={'LAND': 'Austria', 'NKZ': 'AT'}).json()
    region = canonical_client.post('/api/regionen', json={'REGION': 'Tirol', 'LAND_ID': country['ID']}).json()
    area = canonical_client.post('/api/gebiete', json={'GEBIET': 'Karwendel', 'REGION_ID': region['ID']}).json()
    summit = canonical_client.post('/api/gipfel', json={'GIPFEL': 'Laliderer', 'GEBIET_ID': area['ID'], 'TYP': 2}).json()
    return canonical_client.post('/api/wege', json={'WEG': name, 'GIPFEL_ID': summit['ID'], 'TYP': typ}).json()


def test_weg_detail_msl_states_resolution_and_a0(canonical_client):
    route = _seed_canonical_route(canonical_client, typ=0, name='Memory')
    # Absent MSL on canonical schema + resolved TYP_TEXT for TYP=0
    absent = canonical_client.get(f"/api/wege/{route['ID']}").json()
    assert absent['TYP'] == 0 and absent['TYP_TEXT'] == 'Kletterweg'
    assert absent['msl'] == {'status': 'absent', 'records': []}

    # Type-10 route without MSL
    alpine_route = canonical_client.post('/api/wege', json={'WEG': 'Alpine Only', 'GIPFEL_ID': route['GIPFEL_ID'], 'TYP': 10}).json()
    alpine_detail = canonical_client.get(f"/api/wege/{alpine_route['ID']}").json()
    assert alpine_detail['TYP'] == 10 and alpine_detail['TYP_TEXT'] == 'Alpine Kletterroute'
    assert alpine_detail['msl'] == {'status': 'absent', 'records': []}

    # Single populated MSL row with A0, legacy comma times, multiline notes, and APUNKT=0
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute(
            '''INSERT INTO MSL (ID, WEG_ID, NSL, L, TZ, TK, TA, EINSTUFUNG,
                                GRDXUIAA, GRDXAUIAA, GRDAUIAA,
                                SICHERUNG, ABSTIEG, ZUSTIEG, EINSTIEG, APUNKT)
               VALUES (125, ?, 4, 100, '0,25', '3', '1,5', '5+, 6',
                       15, 13, 0,
                       'Bolts + cams', 'Rappel\n2x50m', 'Trail north', 'Right of dihedral', 0)''',
            (route['ID'],),
        )
    single = canonical_client.get(f"/api/wege/{route['ID']}").json()
    assert single['msl']['status'] == 'single'
    assert single['msl']['records'] == [{
        'ID': 125,
        'WEG_ID': route['ID'],
        'NSL': 4,
        'L': 100,
        'TZ': '0,25',
        'TK': '3',
        'TA': '1,5',
        'EINSTUFUNG': '5+, 6',
        'GRDXUIAA': 15,
        'GRAD_UIAA_TEXT': 'VII-',
        'GRDXAUIAA': 13,
        'GRAD_OBL_UIAA_TEXT': 'VI',
        'GRDAUIAA': 0,
        'SICHERUNG': 'Bolts + cams',
        'ABSTIEG': 'Rappel\n2x50m',
        'ZUSTIEG': 'Trail north',
        'EINSTIEG': 'Right of dihedral',
        'APUNKT': 0,
    }]

    # Conflict state returns all rows in ascending ID order without silent selection
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute(
            '''INSERT INTO MSL (ID, WEG_ID, NSL, L, GRDXUIAA, GRDXAUIAA)
               VALUES (90, ?, 11, 400, 999, 888)''',
            (route['ID'],),
        )
    conflict = canonical_client.get(f"/api/wege/{route['ID']}").json()
    assert conflict['msl']['status'] == 'conflict'
    assert [r['ID'] for r in conflict['msl']['records']] == [90, 125]
    assert conflict['msl']['records'][0]['GRDXUIAA'] == 999
    assert conflict['msl']['records'][0]['GRAD_UIAA_TEXT'] is None
    assert conflict['msl']['records'][0]['GRDXAUIAA'] == 888
    assert conflict['msl']['records'][0]['GRAD_OBL_UIAA_TEXT'] is None

    # Sparse/all-null MSL row still yields status='single'
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('INSERT INTO MSL (ID, WEG_ID) VALUES (200, ?)', (alpine_route['ID'],))
    sparse = canonical_client.get(f"/api/wege/{alpine_route['ID']}").json()
    assert sparse['msl']['status'] == 'single'
    assert len(sparse['msl']['records']) == 1
    assert sparse['msl']['records'][0]['ID'] == 200
    assert sparse['msl']['records'][0]['NSL'] is None
    assert sparse['msl']['records'][0]['GRDAUIAA'] is None

    # Missing route detail keeps HTTP 200 {}
    missing = canonical_client.get('/api/wege/999999')
    assert missing.status_code == 200 and missing.json() == {}


def test_weg_detail_msl_unavailable_and_partial_schema_resilience(canonical_client):
    route = _seed_canonical_route(canonical_client, typ=10, name='Legacy Route')
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('DROP TABLE MSL')
    no_table = canonical_client.get(f"/api/wege/{route['ID']}").json()
    assert no_table['msl'] == {'status': 'unavailable', 'records': []}
    assert no_table['TYP_TEXT'] == 'Alpine Kletterroute'

    # Table present without WEG_ID is also unavailable
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('CREATE TABLE MSL (ID INTEGER PRIMARY KEY, NSL INTEGER)')
    no_weg_id = canonical_client.get(f"/api/wege/{route['ID']}").json()
    assert no_weg_id['msl'] == {'status': 'unavailable', 'records': []}

    # Partial MSL schema lacking ID and optional columns, plus missing GRADEUIAA and WEGETYPEN
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('DROP TABLE MSL')
        con.execute('DROP TABLE GRADEUIAA')
        con.execute('DROP TABLE WEGETYPEN')
        con.execute('CREATE TABLE MSL (WEG_ID INTEGER NOT NULL, NSL INTEGER, GRDXUIAA INTEGER)')
        con.execute('INSERT INTO MSL (WEG_ID, NSL, GRDXUIAA) VALUES (?, 6, 14)', (route['ID'],))
    partial = canonical_client.get(f"/api/wege/{route['ID']}").json()
    assert partial['TYP'] == 10 and partial['TYP_TEXT'] is None
    assert partial['msl']['status'] == 'single'
    assert partial['msl']['records'][0]['ID'] is None
    assert partial['msl']['records'][0]['NSL'] == 6
    assert partial['msl']['records'][0]['L'] is None
    assert partial['msl']['records'][0]['GRDXUIAA'] == 14
    assert partial['msl']['records'][0]['GRAD_UIAA_TEXT'] is None


def test_gradeuiaa_lookup_ordering_mappings_and_missing_table(canonical_client):
    response = canonical_client.get('/api/gradeuiaa')
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 30
    assert [row['GRDXUIAA'] for row in data] == sorted(row['GRDXUIAA'] for row in data)
    by_id = {row['GRDXUIAA']: row['GRDUIAA'] for row in data}
    assert by_id[14] == 'VI+'
    assert by_id[15] == 'VII-'
    assert by_id[16] == 'VII'
    schema = backend.app.openapi()['paths']['/api/gradeuiaa']['get']['responses']['200']
    assert '$ref' in schema['content']['application/json']['schema']['items']
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('DROP TABLE GRADEUIAA')
    missing = canonical_client.get('/api/gradeuiaa')
    assert missing.status_code == 200 and missing.json() == []


def test_weg_atomic_msl_create_update_clear_remove_and_rollback(canonical_client, monkeypatch):
    seed = _seed_canonical_route(canonical_client, typ=0, name='Seed')
    summit_id = seed['GIPFEL_ID']

    # Create route + MSL atomically with TYP=0 preserved independently
    created = canonical_client.post('/api/wege', json={
        'WEG': 'Sport Multipitch',
        'GIPFEL_ID': summit_id,
        'TYP': 0,
        'charakter': [1],
        'msl': {
            'NSL': 11,
            'L': 400,
            'TZ': '0,5',
            'TK': '9',
            'TA': '2,5',
            'EINSTUFUNG': '6, 6+, 7-',
            'GRDXUIAA': 15,
            'GRDXAUIAA': 13,
            'GRDAUIAA': 0,
            'ZUSTIEG': 'Trail up',
            'EINSTIEG': 'Left corner',
            'ABSTIEG': 'Walk off\nwest ridge',
            'SICHERUNG': 'Bolted',
        },
    })
    assert created.status_code == 201
    body = created.json()
    assert body['TYP'] == 0 and body['TYP_TEXT'] == 'Kletterweg'
    assert body['msl']['status'] == 'single'
    rec = body['msl']['records'][0]
    msl_id = rec['ID']
    assert msl_id is not None
    assert rec['NSL'] == 11 and rec['L'] == 400
    assert rec['TZ'] == '0.5' and rec['TK'] == '9' and rec['TA'] == '2.5'
    assert rec['GRDAUIAA'] == 0
    assert rec['GRAD_UIAA_TEXT'] == 'VII-' and rec['GRAD_OBL_UIAA_TEXT'] == 'VI'
    assert rec['ABSTIEG'] == 'Walk off\nwest ridge'

    # Set APUNKT in DB directly and verify partial MSL update preserves ID, APUNKT, and omitted subfields
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('UPDATE MSL SET APUNKT = 7 WHERE ID = ?', (msl_id,))
    partial = canonical_client.put(f"/api/wege/{body['ID']}", json={
        'WEG': 'Sport Multipitch',
        'GIPFEL_ID': summit_id,
        'msl': {'NSL': 12, 'EINSTUFUNG': None, 'SICHERUNG': '   '},
    })
    assert partial.status_code == 200
    rec2 = partial.json()['msl']['records'][0]
    assert rec2['ID'] == msl_id and rec2['APUNKT'] == 7
    assert rec2['NSL'] == 12 and rec2['L'] == 400 and rec2['TZ'] == '0.5'
    assert rec2['EINSTUFUNG'] is None and rec2['SICHERUNG'] is None
    assert rec2['GRDAUIAA'] == 0 and rec2['ABSTIEG'] == 'Walk off\nwest ridge'

    # Explicit removal (msl: null) deletes sole row without changing route type (set TYP=10 first)
    canonical_client.put(f"/api/wege/{body['ID']}", json={'WEG': 'Sport Multipitch', 'GIPFEL_ID': summit_id, 'TYP': 10})
    removed = canonical_client.put(f"/api/wege/{body['ID']}", json={
        'WEG': 'Sport Multipitch', 'GIPFEL_ID': summit_id, 'msl': None,
    })
    assert removed.status_code == 200
    assert removed.json()['TYP'] == 10 and removed.json()['msl'] == {'status': 'absent', 'records': []}

    # Explicit removal when absent is a safe no-op
    noop = canonical_client.put(f"/api/wege/{body['ID']}", json={
        'WEG': 'Sport Multipitch', 'GIPFEL_ID': summit_id, 'msl': None,
    })
    assert noop.status_code == 200 and noop.json()['msl'] == {'status': 'absent', 'records': []}

    # Empty object {} creates a sparse MSL row without changing TYP
    empty_obj = canonical_client.put(f"/api/wege/{body['ID']}", json={
        'WEG': 'Sport Multipitch', 'GIPFEL_ID': summit_id, 'msl': {},
    })
    assert empty_obj.status_code == 200
    assert empty_obj.json()['TYP'] == 10
    assert empty_obj.json()['msl']['status'] == 'single'
    assert empty_obj.json()['msl']['records'][0]['NSL'] is None

    # Injected MSL persistence failure rolls back route scalar AND attribute changes atomically
    orig_persist = backend._persist_record
    def failing_msl_persist(con, table, data, record_id=None):
        if table == 'MSL':
            raise sqlite3.IntegrityError('injected msl failure')
        return orig_persist(con, table, data, record_id)
    monkeypatch.setattr(backend, '_persist_record', failing_msl_persist)
    failed = canonical_client.put(f"/api/wege/{body['ID']}", json={
        'WEG': 'Should Rollback',
        'GIPFEL_ID': summit_id,
        'charakter': [2],
        'msl': {'NSL': 9},
    })
    monkeypatch.setattr(backend, '_persist_record', orig_persist)
    assert failed.status_code == 422
    after_fail = canonical_client.get(f"/api/wege/{body['ID']}").json()
    assert after_fail['WEG'] == 'Sport Multipitch'
    assert [c['ID'] for c in after_fail['charakter']] == [1]
    assert after_fail['msl']['records'][0]['NSL'] is None

    # Duplicate MSL conflict returns 409 and rolls back route/attribute edits; omitting msl still succeeds
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('INSERT INTO MSL (WEG_ID, NSL) VALUES (?, 5)', (body['ID'],))
    for bad_msl in ({'NSL': 8}, None):
        conflict = canonical_client.put(f"/api/wege/{body['ID']}", json={
            'WEG': 'Blocked By Conflict',
            'GIPFEL_ID': summit_id,
            'charakter': [2],
            'msl': bad_msl,
        })
        assert conflict.status_code == 409
    still_intact = canonical_client.get(f"/api/wege/{body['ID']}").json()
    assert still_intact['WEG'] == 'Sport Multipitch'
    assert [c['ID'] for c in still_intact['charakter']] == [1]
    assert still_intact['msl']['status'] == 'conflict' and len(still_intact['msl']['records']) == 2

    omitted = canonical_client.put(f"/api/wege/{body['ID']}", json={
        'WEG': 'Renamed Despite Conflict', 'GIPFEL_ID': summit_id,
    })
    assert omitted.status_code == 200
    assert omitted.json()['WEG'] == 'Renamed Despite Conflict'
    assert len(omitted.json()['msl']['records']) == 2


def test_weg_msl_validation_times_uiaa_aid_and_legacy_preservation(canonical_client):
    route = _seed_canonical_route(canonical_client, typ=0, name='Validation Route')
    summit_id = route['GIPFEL_ID']

    # Valid extreme positive integers (no arbitrary domain cap), decimal times, A0..A5, UIAA grades
    valid = canonical_client.put(f"/api/wege/{route['ID']}", json={
        'WEG': 'Validation Route',
        'GIPFEL_ID': summit_id,
        'GRDO': '6b+',
        'msl': {
            'NSL': 2**63 - 1,
            'L': 10000,
            'TZ': '00,250',
            'TK': '100.00',
            'TA': '0,00',
            'GRDXUIAA': 14,
            'GRDXAUIAA': 10,
            'GRDAUIAA': 0,
        },
    })
    assert valid.status_code == 200
    rec = valid.json()['msl']['records'][0]
    assert rec['NSL'] == 2**63 - 1 and rec['L'] == 10000
    assert rec['TZ'] == '0.25' and rec['TK'] == '100' and rec['TA'] == '0'
    assert rec['GRAD_UIAA_TEXT'] == 'VI+' and rec['GRAD_OBL_UIAA_TEXT'] == 'V'
    assert rec['GRDAUIAA'] == 0

    # Blank time clears to None; A5 valid
    cleared = canonical_client.put(f"/api/wege/{route['ID']}", json={
        'WEG': 'Validation Route',
        'GIPFEL_ID': summit_id,
        'msl': {'TZ': '   ', 'TK': '', 'TA': ',5', 'GRDAUIAA': 5},
    })
    assert cleared.status_code == 200
    rec = cleared.json()['msl']['records'][0]
    assert rec['TZ'] is None and rec['TK'] is None and rec['TA'] == '0.5' and rec['GRDAUIAA'] == 5

    # Invalid NSL / L / GRDAUIAA / UIAA / time values all return 422 and roll back route name changes
    invalid_msl_payloads = [
        {'NSL': 0}, {'NSL': -2}, {'NSL': 1.5}, {'NSL': True}, {'NSL': False}, {'NSL': 2**63},
        {'L': 0}, {'L': -10}, {'L': 12.3}, {'L': True}, {'L': 2**63},
        {'GRDAUIAA': -1}, {'GRDAUIAA': 6}, {'GRDAUIAA': True}, {'GRDAUIAA': 1.5},
        {'GRDXUIAA': 999}, {'GRDXAUIAA': 50}, {'GRDXUIAA': 2**63}, {'GRDXUIAA': False},
        {'TZ': '-0.5'}, {'TZ': '+1'}, {'TZ': '1e2'}, {'TZ': '1:30'}, {'TZ': 'NaN'},
        {'TK': 'Infinity'}, {'TK': '1.2.3'}, {'TA': '1,2.3'}, {'TA': 'abc'}, {'TA': '1.'}, {'TZ': '.'},
    ]
    for bad_msl in invalid_msl_payloads:
        res = canonical_client.put(f"/api/wege/{route['ID']}", json={
            'WEG': 'Must Not Persist',
            'GIPFEL_ID': summit_id,
            'msl': bad_msl,
        })
        assert res.status_code == 422, f'Expected 422 for {bad_msl}, got {res.status_code}'
    after = canonical_client.get(f"/api/wege/{route['ID']}").json()
    assert after['WEG'] == 'Validation Route' and after['msl']['records'][0]['GRDAUIAA'] == 5

    # Preserve untouched legacy comma times and unknown UIAA references on unrelated and echoed edits
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute(
            "UPDATE MSL SET TZ = '0,25', TK = '8,5', GRDXUIAA = 999, GRDXAUIAA = 888, NSL = 0 WHERE WEG_ID = ?",
            (route['ID'],),
        )
    # 1) Unrelated route edit (omitting msl)
    r1 = canonical_client.put(f"/api/wege/{route['ID']}", json={
        'WEG': 'Validation Route Renamed', 'GIPFEL_ID': summit_id, 'NOTIZ': 'Unrelated note',
    })
    assert r1.status_code == 200
    assert r1.json()['msl']['records'][0]['TZ'] == '0,25'
    assert r1.json()['msl']['records'][0]['TK'] == '8,5'
    assert r1.json()['msl']['records'][0]['GRDXUIAA'] == 999
    assert r1.json()['msl']['records'][0]['NSL'] == 0

    # 2) Partial MSL edit echoing unchanged legacy values while changing another subfield
    r2 = canonical_client.put(f"/api/wege/{route['ID']}", json={
        'WEG': 'Validation Route Renamed',
        'GIPFEL_ID': summit_id,
        'msl': {'TZ': '0,25', 'GRDXUIAA': 999, 'NSL': 0, 'L': 250},
    })
    assert r2.status_code == 200
    rec = r2.json()['msl']['records'][0]
    assert rec['TZ'] == '0,25' and rec['TK'] == '8,5' and rec['GRDXUIAA'] == 999 and rec['NSL'] == 0 and rec['L'] == 250

    # 3) Changing an unknown grade to a different unknown grade is rejected
    r3 = canonical_client.put(f"/api/wege/{route['ID']}", json={
        'WEG': 'Validation Route Renamed',
        'GIPFEL_ID': summit_id,
        'msl': {'GRDXUIAA': 777},
    })
    assert r3.status_code == 422

    # 4) Route with GRDO/GRDX does not infer UIAA grades when creating empty MSL
    other = canonical_client.post('/api/wege', json={
        'WEG': 'Norwegian Route',
        'GIPFEL_ID': summit_id,
        'GRDX': 12,
        'GRDO': '6',
        'msl': {'NSL': 5},
    })
    assert other.status_code == 201
    assert other.json()['msl']['records'][0]['GRDXUIAA'] is None
    assert other.json()['msl']['records'][0]['GRAD_UIAA_TEXT'] is None


def test_weg_msl_schema_guards_and_lossless_preservation_on_reparent(canonical_client):
    route = _seed_canonical_route(canonical_client, typ=0, name='Preserved Route')
    other_summit = canonical_client.post('/api/gipfel', json={'GIPFEL': 'Target Summit', 'GEBIET_ID': route['GEBIET_ID']}).json()
    person = canonical_client.post('/api/personen', json={'VORNAME': 'Ada', 'NAME': 'Climber'}).json()
    ascent = canonical_client.post('/api/begehungen', json={
        'WEG_ID': route['ID'],
        'DATUM': '2026-05-01',
        'seilschaft': [{'PERSON_ID': person['ID'], 'ART': 0}],
    }).json()
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute("UPDATE WEGE SET WEG_GUID = 'guid-abc', KEY_TT = 4242 WHERE ID = ?", (route['ID'],))
        con.execute(
            '''INSERT INTO MSL (ID, WEG_ID, NSL, L, TZ, TK, TA, EINSTUFUNG,
                                GRDXUIAA, GRDXAUIAA, GRDAUIAA,
                                SICHERUNG, ABSTIEG, ZUSTIEG, EINSTIEG, APUNKT)
               VALUES (500, ?, 8, 260, '0,25', '3', '1,5', '6-',
                       16, 13, 0, 'Cams', 'Walk\noff', 'North', 'Crack', 9)''',
            (route['ID'],),
        )
        con.row_factory = sqlite3.Row
        before_msl = dict(con.execute('SELECT * FROM MSL WHERE ID = 500').fetchone())

    # Route name edit, attribute edit, and re-parenting omitting msl preserve MSL + source metadata + ascents byte-for-value
    for payload in (
        {'WEG': 'Renamed Route', 'GIPFEL_ID': route['GIPFEL_ID']},
        {'WEG': 'Renamed Route', 'GIPFEL_ID': route['GIPFEL_ID'], 'charakter': [1]},
        {'WEG': 'Moved Route', 'GIPFEL_ID': other_summit['ID']},
    ):
        res = canonical_client.put(f"/api/wege/{route['ID']}", json=payload)
        assert res.status_code == 200
    with sqlite3.connect(backend.get_db_path()) as con:
        con.row_factory = sqlite3.Row
        after_msl = dict(con.execute('SELECT * FROM MSL WHERE ID = 500').fetchone())
        after_weg = dict(con.execute('SELECT WEG_GUID, KEY_TT, GIPFEL_ID FROM WEGE WHERE ID = ?', (route['ID'],)).fetchone())
        after_beg = con.execute('SELECT WEG_ID FROM BEGEHUNGEN WHERE ID = ?', (ascent['ID'],)).fetchone()
    assert after_msl == before_msl
    assert after_weg == {'WEG_GUID': 'guid-abc', 'KEY_TT': 4242, 'GIPFEL_ID': other_summit['ID']}
    assert after_beg[0] == route['ID']

    # Missing GRADEUIAA blocks changed non-null UIAA reference with 503, allows non-UIAA MSL edits & explicit null clear
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('DROP TABLE GRADEUIAA')
    assert canonical_client.put(f"/api/wege/{route['ID']}", json={
        'WEG': 'Moved Route', 'GIPFEL_ID': other_summit['ID'], 'msl': {'NSL': 9},
    }).status_code == 200
    blocked_uiaa = canonical_client.put(f"/api/wege/{route['ID']}", json={
        'WEG': 'Should Rollback', 'GIPFEL_ID': other_summit['ID'], 'msl': {'GRDXUIAA': 14},
    })
    assert blocked_uiaa.status_code == 503
    assert canonical_client.get(f"/api/wege/{route['ID']}").json()['WEG'] == 'Moved Route'
    assert canonical_client.put(f"/api/wege/{route['ID']}", json={
        'WEG': 'Moved Route', 'GIPFEL_ID': other_summit['ID'], 'msl': {'GRDXUIAA': None},
    }).status_code == 200

    # Partial MSL table (missing SICHERUNG): NSL edit works, SICHERUNG edit returns 503, route edit omitting msl works
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('DROP TABLE MSL')
        con.execute('''
            CREATE TABLE MSL (
                ID INTEGER PRIMARY KEY,
                WEG_ID INTEGER NOT NULL,
                NSL INTEGER,
                FOREIGN KEY (WEG_ID) REFERENCES WEGE(ID) ON DELETE RESTRICT
            )
        ''')
    assert canonical_client.put(f"/api/wege/{route['ID']}", json={
        'WEG': 'Moved Route', 'GIPFEL_ID': other_summit['ID'], 'msl': {'NSL': 4},
    }).status_code == 200
    assert canonical_client.put(f"/api/wege/{route['ID']}", json={
        'WEG': 'Rollback Col', 'GIPFEL_ID': other_summit['ID'], 'msl': {'SICHERUNG': 'Bolts'},
    }).status_code == 503
    assert canonical_client.get(f"/api/wege/{route['ID']}").json()['WEG'] == 'Moved Route'

    # Unconstrained MSL table (missing FK) or dropped MSL table: MSL writes & explicit null return 503, ordinary route edits still work
    for ddl in (
        'CREATE TABLE MSL (ID INTEGER PRIMARY KEY, WEG_ID INTEGER NOT NULL, NSL INTEGER)',
        None,
    ):
        with sqlite3.connect(backend.get_db_path()) as con:
            con.execute('DROP TABLE MSL')
            if ddl:
                con.execute(ddl)
        for bad_msl in ({'NSL': 3}, None):
            blocked = canonical_client.put(f"/api/wege/{route['ID']}", json={
                'WEG': 'Should Not Save', 'GIPFEL_ID': other_summit['ID'], 'msl': bad_msl,
            })
            assert blocked.status_code == 503
        ordinary = canonical_client.put(f"/api/wege/{route['ID']}", json={
            'WEG': 'Ordinary Still Works', 'GIPFEL_ID': other_summit['ID'],
        })
        assert ordinary.status_code == 200 and ordinary.json()['WEG'] == 'Ordinary Still Works'


def test_delete_selected_msl_duplicate_ownership_cardinality_schema_and_fk_safety(canonical_client):
    route_a = _seed_canonical_route(canonical_client, typ=0, name='Route A')
    route_b = canonical_client.post('/api/wege', json={'WEG': 'Route B', 'GIPFEL_ID': route_a['GIPFEL_ID'], 'TYP': 10}).json()
    person = canonical_client.post('/api/personen', json={'NAME': 'Climber'}).json()
    ascent = canonical_client.post('/api/begehungen', json={
        'WEG_ID': route_a['ID'],
        'DATUM': '2026-06-01',
        'seilschaft': [{'PERSON_ID': person['ID'], 'ART': 0}],
    }).json()
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('INSERT INTO MSL (ID, WEG_ID, NSL, L) VALUES (301, ?, 11, 400)', (route_a['ID'],))
        con.execute('INSERT INTO MSL (ID, WEG_ID, NSL, L) VALUES (302, ?, 8, 250)', (route_a['ID'],))
        con.execute('INSERT INTO MSL (ID, WEG_ID, NSL) VALUES (303, ?, 5)', (route_b['ID'],))

    # Missing route, missing MSL ID, and mismatched ownership return 404 without modifying rows
    assert canonical_client.delete('/api/wege/999999/msl/301').status_code == 404
    assert canonical_client.delete(f"/api/wege/{route_a['ID']}/msl/999999").status_code == 404
    assert canonical_client.delete(f"/api/wege/{route_a['ID']}/msl/303").status_code == 404

    # Unsupported FK dependent on selected MSL row refuses with 409 and preserves everything
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('''
            CREATE TABLE LEGACY_MSL_DEP (
                ID INTEGER PRIMARY KEY,
                MSL_ID INTEGER NOT NULL,
                FOREIGN KEY (MSL_ID) REFERENCES MSL(ID) ON DELETE RESTRICT
            )
        ''')
        con.execute('INSERT INTO LEGACY_MSL_DEP (ID, MSL_ID) VALUES (1, 302)')
    blocked_fk = canonical_client.delete(f"/api/wege/{route_a['ID']}/msl/302")
    assert blocked_fk.status_code == 409
    assert len(canonical_client.get(f"/api/wege/{route_a['ID']}").json()['msl']['records']) == 2
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('DROP TABLE LEGACY_MSL_DEP')

    # Deleting selected conflicting row removes only that row and preserves surviving row, type, and ascents
    resolved = canonical_client.delete(f"/api/wege/{route_a['ID']}/msl/302")
    assert resolved.status_code == 200 and resolved.json() == {'deleted': {'MSL': 1}}
    detail = canonical_client.get(f"/api/wege/{route_a['ID']}").json()
    assert detail['TYP'] == 0
    assert detail['msl']['status'] == 'single'
    assert [r['ID'] for r in detail['msl']['records']] == [301]
    assert [b['ID'] for b in detail['begehungen']] == [ascent['ID']]

    # Normal MSL editing resumes once only one row remains
    resumed = canonical_client.put(f"/api/wege/{route_a['ID']}", json={
        'WEG': 'Route A', 'GIPFEL_ID': route_a['GIPFEL_ID'], 'msl': {'NSL': 12},
    })
    assert resumed.status_code == 200 and resumed.json()['msl']['records'][0]['NSL'] == 12

    # Stale conflict refusal: deleting the sole remaining row via duplicate endpoint returns 409
    stale = canonical_client.delete(f"/api/wege/{route_a['ID']}/msl/301")
    assert stale.status_code == 409
    assert len(canonical_client.get(f"/api/wege/{route_a['ID']}").json()['msl']['records']) == 1

    # Incompatible/partial MSL schema returns 503
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('DROP TABLE MSL')
        con.execute('CREATE TABLE MSL (WEG_ID INTEGER NOT NULL, NSL INTEGER)')
    assert canonical_client.delete(f"/api/wege/{route_a['ID']}/msl/301").status_code == 503


def test_route_and_hierarchy_deletion_handles_duplicate_msl_and_refuses_nonempty_legacy_pitch_tables(canonical_client):
    # Two areas: one target subtree, one unrelated survivor
    country = canonical_client.post('/api/laender', json={'LAND': 'Norway', 'NKZ': 'NO'}).json()
    region = canonical_client.post('/api/regionen', json={'REGION': 'Lofoten', 'LAND_ID': country['ID']}).json()
    target_area = canonical_client.post('/api/gebiete', json={'GEBIET': 'Target', 'REGION_ID': region['ID']}).json()
    other_area = canonical_client.post('/api/gebiete', json={'GEBIET': 'Survivor', 'REGION_ID': region['ID']}).json()
    target_summit = canonical_client.post('/api/gipfel', json={'GIPFEL': 'Presten', 'GEBIET_ID': target_area['ID'], 'TYP': 2}).json()
    other_summit = canonical_client.post('/api/gipfel', json={'GIPFEL': 'Vagakallen', 'GEBIET_ID': other_area['ID'], 'TYP': 2}).json()

    r_typ0 = canonical_client.post('/api/wege', json={'WEG': 'Vestpillaren', 'GIPFEL_ID': target_summit['ID'], 'TYP': 0}).json()
    r_typ10 = canonical_client.post('/api/wege', json={'WEG': 'Alpine Line', 'GIPFEL_ID': target_summit['ID'], 'TYP': 10}).json()
    r_other = canonical_client.post('/api/wege', json={
        'WEG': 'Survivor Route', 'GIPFEL_ID': other_summit['ID'], 'TYP': 0, 'msl': {'NSL': 9},
    }).json()
    person = canonical_client.post('/api/personen', json={'NAME': 'Leader'}).json()
    ascent = canonical_client.post('/api/begehungen', json={
        'WEG_ID': r_typ10['ID'],
        'DATUM': '2026-07-10',
        'seilschaft': [{'PERSON_ID': person['ID'], 'ART': 0}],
    }).json()
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('INSERT INTO MSL (ID, WEG_ID, NSL) VALUES (401, ?, 11)', (r_typ0['ID'],))
        con.execute('INSERT INTO MSL (ID, WEG_ID, NSL) VALUES (402, ?, 12)', (r_typ0['ID'],))
        con.execute('INSERT INTO MSL (ID, WEG_ID, NSL) VALUES (403, ?, 6)', (r_typ10['ID'],))

    # Direct route deletion warns with exact duplicate MSL count (independent of TYP=0) and cascades on force
    warn_weg = canonical_client.delete(f"/api/wege/{r_typ0['ID']}")
    assert warn_weg.status_code == 409
    assert warn_weg.json()['detail']['dependents'] == {'MSL': 2}
    del_weg = canonical_client.delete(f"/api/wege/{r_typ0['ID']}?force=true")
    assert del_weg.status_code == 200
    assert del_weg.json()['deleted'] == {'MSL': 2, 'WEGE': 1}
    assert canonical_client.get(f"/api/wege/{r_other['ID']}").json()['msl']['records'][0]['NSL'] == 9

    # Add legacy SL (referencing WEGE and MSL) and SLBEGEHUNGEN (referencing BEGEHUNGEN) with nonempty rows
    with sqlite3.connect(backend.get_db_path()) as con:
        con.executescript(f'''
            CREATE TABLE SL (
                ID INTEGER PRIMARY KEY,
                WEG_ID INTEGER NOT NULL,
                MSL_ID INTEGER,
                FOREIGN KEY (WEG_ID) REFERENCES WEGE(ID) ON DELETE RESTRICT,
                FOREIGN KEY (MSL_ID) REFERENCES MSL(ID) ON DELETE RESTRICT
            );
            CREATE TABLE SLBEGEHUNGEN (
                ID INTEGER PRIMARY KEY,
                BEGEHUNG_ID INTEGER NOT NULL,
                SL_ID INTEGER NOT NULL,
                FOREIGN KEY (BEGEHUNG_ID) REFERENCES BEGEHUNGEN(ID) ON DELETE RESTRICT,
                FOREIGN KEY (SL_ID) REFERENCES SL(ID) ON DELETE RESTRICT
            );
            INSERT INTO SL (ID, WEG_ID, MSL_ID) VALUES (1, {r_typ10['ID']}, 403);
            INSERT INTO SLBEGEHUNGEN (ID, BEGEHUNG_ID, SL_ID) VALUES (1, {ascent['ID']}, 1);
        ''')

    # Route, summit, and area deletion ALL refuse/roll back with 409 even when force=true
    for url in (
        f"/api/wege/{r_typ10['ID']}?force=true",
        f"/api/gipfel/{target_summit['ID']}?force=true",
        f"/api/gebiete/{target_area['ID']}?force=true",
    ):
        refused = canonical_client.delete(url)
        assert refused.status_code == 409, f'Expected 409 for {url}, got {refused.status_code}'
    assert canonical_client.get(f"/api/wege/{r_typ10['ID']}").json()['ID'] == r_typ10['ID']
    assert canonical_client.get(f"/api/wege/{r_typ10['ID']}").json()['msl']['status'] == 'single'
    assert canonical_client.get(f"/api/begehungen/{ascent['ID']}").json()['ID'] == ascent['ID']

    # Once legacy pitch tables are empty (0 rows), canonical area deletion warns and succeeds on force
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('DELETE FROM SLBEGEHUNGEN')
        con.execute('DELETE FROM SL')
    warn_area = canonical_client.delete(f"/api/gebiete/{target_area['ID']}")
    assert warn_area.status_code == 409
    assert warn_area.json()['detail']['dependents']['MSL'] == 1
    del_area = canonical_client.delete(f"/api/gebiete/{target_area['ID']}?force=true")
    assert del_area.status_code == 200
    assert del_area.json()['deleted']['MSL'] == 1
    assert canonical_client.get(f"/api/wege/{r_other['ID']}").json()['msl']['status'] == 'single'


def test_inline_msl_summaries_across_routes_and_ascents_preserve_cardinality(canonical_client):
    seed = _seed_canonical_route(canonical_client, typ=0, name='Ordinary')
    summit_id = seed['GIPFEL_ID']
    r_sport_mp = canonical_client.post('/api/wege', json={
        'WEG': 'Sport MP', 'GIPFEL_ID': summit_id, 'TYP': 0, 'msl': {'NSL': 11, 'L': 400},
    }).json()
    r_alpine_only = canonical_client.post('/api/wege', json={
        'WEG': 'Alpine Only', 'GIPFEL_ID': summit_id, 'TYP': 10,
    }).json()
    r_sparse = canonical_client.post('/api/wege', json={
        'WEG': 'Sparse MSL', 'GIPFEL_ID': summit_id, 'TYP': 10, 'msl': {},
    }).json()
    r_dup = canonical_client.post('/api/wege', json={
        'WEG': 'Duplicate MSL', 'GIPFEL_ID': summit_id, 'TYP': 0,
    }).json()
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('INSERT INTO MSL (ID, WEG_ID, NSL, L) VALUES (601, ?, 8, 250)', (r_dup['ID'],))
        con.execute('INSERT INTO MSL (ID, WEG_ID, NSL, L) VALUES (602, ?, 12, 500)', (r_dup['ID'],))

    person = canonical_client.post('/api/personen', json={'VORNAME': 'Eva', 'NAME': 'Owner'}).json()
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('INSERT INTO NUTZER (ID, PERSON, AVATAR) VALUES (1, ?, ?)', (person['ID'], 'F'))

    ascents = {}
    for route in (seed, r_sport_mp, r_alpine_only, r_sparse, r_dup):
        ascents[route['ID']] = canonical_client.post('/api/begehungen', json={
            'WEG_ID': route['ID'],
            'DATUM': '2026-08-15',
            'seilschaft': [{'PERSON_ID': person['ID'], 'ART': 0}],
        }).json()

    expected = {
        seed['ID']: (0, 'Kletterweg', 0, None, None),
        r_sport_mp['ID']: (0, 'Kletterweg', 1, 11, 400),
        r_alpine_only['ID']: (10, 'Alpine Kletterroute', 0, None, None),
        r_sparse['ID']: (10, 'Alpine Kletterroute', 1, None, None),
        r_dup['ID']: (0, 'Kletterweg', 2, None, None),
    }

    def check_rows(items, id_key='ID'):
        assert len(items) == 5
        for item in items:
            assert (item['TYP'], item['TYP_TEXT'], item['MSL_COUNT'], item['MSL_NSL'], item['MSL_L']) == expected[item[id_key]]

    # 1) Flat route list + pagination stability
    flat_routes = canonical_client.get('/api/wege', params={'gipfel_id': summit_id, 'page_size': 2, 'page': 1}).json()
    assert flat_routes['total'] == 5 and len(flat_routes['items']) == 2
    all_routes = canonical_client.get('/api/wege', params={'gipfel_id': summit_id}).json()
    assert all_routes['total'] == 5
    check_rows(all_routes['items'])

    # 2) Geographic tree routes
    tree_routes = canonical_client.get('/api/wege/tree', params={'level': 'wege', 'parent_id': summit_id}).json()
    check_rows(tree_routes['items'])

    # 3) Summit detail routes
    summit_detail = canonical_client.get(f'/api/gipfel/{summit_id}').json()
    check_rows(summit_detail['wege'])

    # 4) Flat ascent list + pagination stability
    flat_ascents = canonical_client.get('/api/begehungen', params={'page_size': 2, 'page': 1}).json()
    assert flat_ascents['total'] == 5 and len(flat_ascents['items']) == 2
    all_ascents = canonical_client.get('/api/begehungen').json()
    assert all_ascents['total'] == 5
    check_rows(all_ascents['items'], id_key='WEG_ID')

    # 5) Temporal day detail
    day_detail = canonical_client.get('/api/begehungen/zeit/2026/8/15').json()
    assert day_detail['summary']['N_TOTAL'] == 5
    check_rows(day_detail['items'], id_key='WEG_ID')

    # 6) Ascent detail
    for route_id, exp in expected.items():
        beg_detail = canonical_client.get(f"/api/begehungen/{ascents[route_id]['ID']}").json()
        assert (beg_detail['TYP'], beg_detail['TYP_TEXT'], beg_detail['MSL_COUNT'], beg_detail['MSL_NSL'], beg_detail['MSL_L']) == exp

    # Partial MSL schema (no L column) and missing MSL table
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('DROP TABLE MSL')
        con.execute('CREATE TABLE MSL (WEG_ID INTEGER NOT NULL, NSL INTEGER)')
        con.execute('INSERT INTO MSL (WEG_ID, NSL) VALUES (?, 7)', (r_sport_mp['ID'],))
    partial_list = canonical_client.get('/api/wege', params={'gipfel_id': summit_id}).json()['items']
    mp_row = next(r for r in partial_list if r['ID'] == r_sport_mp['ID'])
    assert (mp_row['MSL_COUNT'], mp_row['MSL_NSL'], mp_row['MSL_L']) == (1, 7, None)

    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('DROP TABLE MSL')
    no_msl_weg = canonical_client.get('/api/wege', params={'gipfel_id': summit_id}).json()['items'][0]
    assert (no_msl_weg['MSL_COUNT'], no_msl_weg['MSL_NSL'], no_msl_weg['MSL_L']) == (None, None, None)
    no_msl_beg = canonical_client.get(f"/api/begehungen/{ascents[r_sport_mp['ID']]['ID']}").json()
    assert (no_msl_beg['MSL_COUNT'], no_msl_beg['MSL_NSL'], no_msl_beg['MSL_L']) == (None, None, None)


def test_inline_msl_summary_queries_are_bounded_independent_of_row_count(canonical_client, monkeypatch):
    seed = _seed_canonical_route(canonical_client, typ=0, name='R0')
    summit_id = seed['GIPFEL_ID']
    person = canonical_client.post('/api/personen', json={'NAME': 'Owner'}).json()
    with sqlite3.connect(backend.get_db_path()) as con:
        con.execute('INSERT INTO NUTZER (ID, PERSON, AVATAR) VALUES (1, ?, ?)', (person['ID'], 'F'))

    def add_routes(count: int, start: int):
        for i in range(start, start + count):
            route = canonical_client.post('/api/wege', json={
                'WEG': f'Route {i}', 'GIPFEL_ID': summit_id, 'TYP': 10 if i % 2 else 0,
                'msl': {'NSL': i + 2, 'L': (i + 2) * 30},
            }).json()
            if i == start:
                with sqlite3.connect(backend.get_db_path()) as con:
                    con.execute('INSERT INTO MSL (WEG_ID, NSL, L) VALUES (?, 9, 300)', (route['ID'],))
            canonical_client.post('/api/begehungen', json={
                'WEG_ID': route['ID'], 'DATUM': '2026-09-01',
                'seilschaft': [{'PERSON_ID': person['ID'], 'ART': 0}],
            })

    endpoints = [
        f'/api/wege?gipfel_id={summit_id}',
        f'/api/wege/tree?level=wege&parent_id={summit_id}',
        f'/api/gipfel/{summit_id}',
        '/api/begehungen',
        '/api/begehungen/zeit/2026/9/1',
    ]

    def measure():
        counts = {}
        orig_connect = sqlite3.connect
        for url in endpoints:
            executed = []
            def tracing_connect(*args, **kwargs):
                con = orig_connect(*args, **kwargs)
                con.set_trace_callback(executed.append)
                return con
            monkeypatch.setattr(backend.sqlite3, 'connect', tracing_connect)
            res = canonical_client.get(url)
            monkeypatch.setattr(backend.sqlite3, 'connect', orig_connect)
            assert res.status_code == 200
            counts[url] = len(executed)
        return counts

    add_routes(2, 1)
    small_counts = measure()
    add_routes(12, 3)
    large_counts = measure()
    assert large_counts == small_counts
    assert canonical_client.get(f'/api/wege?gipfel_id={summit_id}').json()['total'] == 15


def _sample_catalog_pkg_bytes(tmp_path: Path, *, fmt: str = 'zip') -> bytes:
    import catalog_pkg

    pkg = {
        'format_version': 1,
        'app': 'tourenbuch-light',
        'profile': 'public',
        'source': 'api-test',
        'attribution': 'CC0',
        'countries': [
            {
                'nkz': 'D',
                'name': 'Deutschland',
                'regions': [
                    {
                        'name': 'Sächsische Schweiz',
                        'areas': [
                            {
                                'name': 'Rathen',
                                'scale': 'sächsisch',
                                'rock_type': 'Sandstein',
                                'summits': [
                                    {
                                        'name': 'Mönch',
                                        'type': 'Gipfel',
                                        'height': 45,
                                        'gps_lat': 50.9621,
                                        'gps_lon': 14.0753,
                                        'routes': [
                                            {
                                                'name': 'Alter Weg',
                                                'type': 'Kletterweg',
                                                'grade': 4,
                                                'key_bdb': 9001,
                                                'msl': {'pitches': 2, 'length_m': 45, 'aid_grade': 0},
                                            },
                                            {
                                                'name': 'Direkte Variante',
                                                'type': 'Kletterweg',
                                                'grade': 6,
                                                'variant_of': 'Alter Weg',
                                            },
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
    out = tmp_path / (f'api_pkg.tblight.{fmt}')
    catalog_pkg.write_package(pkg, out, fmt=fmt, force=True)
    return out.read_bytes()


def test_catalog_import_preview_and_apply_api_modes_and_previous_backup(canonical_client, tmp_path):
    zip_bytes = _sample_catalog_pkg_bytes(tmp_path, fmt='zip')
    db_path = backend.get_db_path()
    prev_path = db_path.with_name(f'{db_path.name}.previous')

    # Preview returns exact counts without mutating DB or creating .previous
    prev_res = canonical_client.post(
        '/api/catalog/import/preview?mode=fill-missing',
        content=zip_bytes,
        headers={'Content-Type': 'application/zip'},
    )
    assert prev_res.status_code == 200
    prev_body = prev_res.json()
    assert prev_body['mode'] == 'fill-missing'
    assert prev_body['package']['input_format'] == 'zip'
    assert prev_body['entities']['regions']['added'] == 1
    assert prev_body['entities']['areas']['added'] == 1
    assert prev_body['entities']['summits']['added'] == 1
    assert prev_body['entities']['routes']['added'] == 2
    assert prev_body['entities']['msl']['added'] == 1
    assert not prev_path.exists()
    assert canonical_client.get('/api/wege').json()['total'] == 0

    # Apply merges transactionally and snapshots .previous
    apply_res = canonical_client.post(
        '/api/catalog/import?mode=fill-missing',
        content=zip_bytes,
        headers={'Content-Type': 'application/zip'},
    )
    assert apply_res.status_code == 200
    apply_body = apply_res.json()
    assert apply_body['imported'] is True
    assert apply_body['previous_backup_created'] is True
    assert apply_body['previous_backup_filename'] == prev_path.name
    assert prev_path.is_file()
    assert apply_body['entities']['routes']['added'] == 2
    assert canonical_client.get('/api/wege').json()['total'] == 2

    # Idempotent re-import via add-only and update-metadata
    for mode in ('add-only', 'fill-missing', 'update-metadata'):
        res = canonical_client.post(
            f'/api/catalog/import?mode={mode}',
            content=zip_bytes,
            headers={'Content-Type': 'application/zip'},
        )
        assert res.status_code == 200
        assert res.json()['entities']['routes']['added'] == 0


def test_catalog_import_api_error_paths_and_maintenance_lock(canonical_client, tmp_path, monkeypatch):
    import json

    json_bytes = _sample_catalog_pkg_bytes(tmp_path, fmt='json')

    # Empty upload -> 400
    assert canonical_client.post('/api/catalog/import/preview', content=b'').status_code == 400
    assert canonical_client.post('/api/catalog/import', content=b'').status_code == 400

    # Invalid mode -> 422
    assert canonical_client.post('/api/catalog/import/preview?mode=invalid', content=json_bytes).status_code == 422

    # Disallowed/corrupted package -> 422
    bad_json = json.dumps({'format_version': 1, 'countries': [], 'BEGEHUNGEN': []}).encode('utf-8')
    bad_res = canonical_client.post('/api/catalog/import/preview', content=bad_json)
    assert bad_res.status_code == 422
    assert 'BEGEHUNGEN' in bad_res.json()['detail']

    # Oversized upload -> 413
    monkeypatch.setenv('TB_MAX_BACKUP_BYTES', '128')
    assert canonical_client.post('/api/catalog/import/preview', content=json_bytes).status_code == 413
    assert canonical_client.post('/api/catalog/import', content=json_bytes).status_code == 413
    monkeypatch.delenv('TB_MAX_BACKUP_BYTES', raising=False)

    # Concurrent maintenance lock -> 409 (shared with restore)
    assert backend._MAINTENANCE_LOCK.acquire(blocking=False)
    try:
        assert canonical_client.post('/api/catalog/import', content=json_bytes).status_code == 409
        assert canonical_client.post('/api/backup/restore', content=b'x').status_code == 409
    finally:
        backend._MAINTENANCE_LOCK.release()

    # Missing database -> 503 without creating file
    missing = tmp_path / 'missing_catalog_target.sqlite'
    prev_db = backend.app.state.db_path
    backend.app.state.db_path = missing
    try:
        assert canonical_client.post('/api/catalog/import/preview', content=json_bytes).status_code == 503
        assert canonical_client.post('/api/catalog/import', content=json_bytes).status_code == 503
        assert not missing.exists()
    finally:
        backend.app.state.db_path = prev_db


def test_openapi_schema_includes_typed_catalog_import_endpoints():
    schema = backend.app.openapi()
    for path, ref_name in (
        ('/api/catalog/import/preview', 'CatalogImportPreview'),
        ('/api/catalog/import', 'CatalogImportResult'),
    ):
        op = schema['paths'][path]['post']
        mode_param = next(p for p in op['parameters'] if p['name'] == 'mode')
        assert set(mode_param['schema']['enum']) == {'add-only', 'fill-missing', 'update-metadata'}
        resp_schema = op['responses']['200']['content']['application/json']['schema']
        assert resp_schema == {'$ref': f'#/components/schemas/{ref_name}'}
        assert ref_name in schema['components']['schemas']


def test_create_initial_nutzer_on_empty_canonical_db(canonical_client):
    assert canonical_client.get('/api/owner').json() == {'owner': None}

    p1 = canonical_client.post(
        '/api/personen',
        json={'VORNAME': 'Ada', 'NAME': 'Lovelace', 'SPITZNAME': 'Ada'},
    )
    assert p1.status_code == 201
    person_id = p1.json()['ID']

    r_create = canonical_client.post('/api/nutzer', json={'PERSON': person_id})
    assert r_create.status_code == 201
    created = r_create.json()
    assert created == {
        'ID': created['ID'],
        'PERSON': person_id,
        'NAME': 'Lovelace',
        'VORNAME': 'Ada',
        'SPITZNAME': 'Ada',
        'IS_OWNER': True,
    }
    assert created['ID'] > 0

    with sqlite3.connect(backend.get_db_path()) as con:
        row = con.execute('SELECT PERSON, AVATAR FROM NUTZER WHERE ID = ?', (created['ID'],)).fetchone()
        assert row == (person_id, 'F')

    assert canonical_client.get('/api/owner').json() == {
        'owner': {'ID': person_id, 'NAME': 'Lovelace', 'VORNAME': 'Ada', 'SPITZNAME': 'Ada'}
    }
    detail = canonical_client.get(f'/api/personen/{person_id}').json()
    assert detail['IS_OWNER'] is True
    assert detail['IS_NUTZER'] is True
    listed = canonical_client.get('/api/personen').json()
    assert len(listed) == 1
    assert listed[0]['IS_OWNER'] is True
    assert listed[0]['IS_NUTZER'] is True

    # Promoted person is protected from deletion
    assert canonical_client.delete(f'/api/personen/{person_id}?force=true').status_code == 409

    # Second NUTZER creation is refused with HTTP 409
    p2 = canonical_client.post('/api/personen', json={'VORNAME': 'Grace', 'NAME': 'Hopper'}).json()
    r_dup_same = canonical_client.post('/api/nutzer', json={'PERSON': person_id})
    assert r_dup_same.status_code == 409
    r_dup_other = canonical_client.post('/api/nutzer', json={'PERSON': p2['ID']})
    assert r_dup_other.status_code == 409
    with sqlite3.connect(backend.get_db_path()) as con:
        assert con.execute('SELECT COUNT(*) FROM NUTZER').fetchone()[0] == 1


def test_create_nutzer_validation_and_not_found(canonical_client):
    assert canonical_client.post('/api/nutzer', json={'PERSON': 99999}).status_code == 404
    for bad_payload in ({}, {'PERSON': 0}, {'PERSON': -3}, {'PERSON': '1'}, {'PERSON': True}):
        assert canonical_client.post('/api/nutzer', json=bad_payload).status_code == 422

    with sqlite3.connect(backend.get_db_path()) as con:
        assert con.execute('SELECT COUNT(*) FROM NUTZER').fetchone()[0] == 0


def test_create_nutzer_schema_integrity_and_minimal_table(legacy_client, tmp_path):
    assert legacy_client.post('/api/nutzer', json={'PERSON': 1}).status_code == 503

    def _run_against_custom_nutzer(name: str, nutzer_sql: str):
        db_path = _create_db(tmp_path / name, constrained=True)
        with sqlite3.connect(db_path) as con:
            con.executescript(f'PRAGMA foreign_keys = OFF; DROP TABLE "NUTZER"; {nutzer_sql}')
        prev_db = getattr(backend.app.state, 'db_path', None)
        backend.app.state.db_path = db_path
        backend.app.state._integrity_cache = {}
        try:
            with TestClient(backend.app) as c:
                return c.post('/api/nutzer', json={'PERSON': 1})
        finally:
            backend.app.state.db_path = prev_db
            backend.app.state._integrity_cache = {}

    # Missing NUTZER table -> 503
    assert _run_against_custom_nutzer('missing_nutzer.sqlite', '').status_code == 503

    # NUTZER table missing FK to PERSONEN -> 503
    assert (
        _run_against_custom_nutzer(
            'no_fk_nutzer.sqlite',
            'CREATE TABLE "NUTZER" ("ID" INTEGER PRIMARY KEY, "PERSON" INTEGER NOT NULL);',
        ).status_code
        == 503
    )

    # Minimal valid NUTZER table without AVATAR column -> 201
    r_min = _run_against_custom_nutzer(
        'minimal_nutzer.sqlite',
        'CREATE TABLE "NUTZER" ("ID" INTEGER PRIMARY KEY, "PERSON" INTEGER NOT NULL, '
        'FOREIGN KEY ("PERSON") REFERENCES "PERSONEN" ("ID") ON DELETE RESTRICT);',
    )
    assert r_min.status_code == 201
    assert r_min.json()['PERSON'] == 1
    assert r_min.json()['IS_OWNER'] is True


def test_openapi_schema_includes_typed_nutzer_creation_and_readonly_owner():
    schema = backend.app.openapi()
    assert list(schema['paths']['/api/owner'].keys()) == ['get']
    op = schema['paths']['/api/nutzer']['post']
    req_schema = op['requestBody']['content']['application/json']['schema']
    assert req_schema == {'$ref': '#/components/schemas/NutzerCreatePayload'}
    resp_schema = op['responses']['201']['content']['application/json']['schema']
    assert resp_schema == {'$ref': '#/components/schemas/Nutzer'}
    nutzer_props = schema['components']['schemas']['Nutzer']['properties']
    assert set(nutzer_props) == {'ID', 'PERSON', 'NAME', 'VORNAME', 'SPITZNAME', 'IS_OWNER'}


def test_openapi_schema_includes_typed_gipfel_map_endpoint(tmp_path: Path):
    schema = backend.app.openapi()
    op = schema['paths']['/api/gipfel/map']['get']
    param_names = {p['name'] for p in op['parameters']}
    assert param_names == {
        'land_id', 'region_id', 'gebiet_id', 'gruppe_id',
        'grdmin', 'grdmax', 'search', 'only_mine',
    }
    resp_schema = op['responses']['200']['content']['application/json']['schema']
    assert resp_schema == {'$ref': '#/components/schemas/SummitMapResponse'}

    schemas = schema['components']['schemas']
    assert set(schemas['SummitMapResponse']['properties']) == {
        'total', 'positioned', 'unpositioned', 'items', 'unpositioned_items',
    }
    item_props = schemas['SummitMapItem']['properties']
    assert {'ID', 'GIPFEL', 'GPS_B', 'GPS_L', 'GEBIET_ID', 'GEBIET', 'N_WEGE', 'N_BEGEHUNGEN', 'STATUS'} <= set(item_props)
    assert set(item_props['STATUS']['enum']) == {'led', 'follow', 'attempt', 'unclimbed', 'climbed'}
    unpos_props = schemas['UnpositionedSummitItem']['properties']
    assert {'ID', 'GIPFEL', 'GEBIET_ID', 'GEBIET', 'STATUS'} <= set(unpos_props)

    # Also verify offline export script emits the explicit schemas without a DB
    import json
    import os
    import subprocess
    import sys

    out_file = tmp_path / 'openapi.json'
    missing_db = tmp_path / 'does_not_exist.sqlite'
    script = Path(__file__).resolve().parent / 'scripts' / 'export_openapi.py'
    proc = subprocess.run(
        [sys.executable, str(script), str(out_file)],
        capture_output=True,
        text=True,
        env={**os.environ, 'TB_DB_PATH': str(missing_db)},
        check=True,
    )
    assert proc.returncode == 0
    exported = json.loads(out_file.read_text(encoding='utf-8'))
    assert '/api/gipfel/map' in exported['paths']
    assert 'SummitMapResponse' in exported['components']['schemas']


def test_gipfel_wgs84_coordinate_validation(client):
    # Valid decimal coordinates on POST
    r = client.post(
        '/api/gipfel',
        json={'GIPFEL': 'Schrammtorwächter', 'GEBIET_ID': 10, 'GPS_B': 50.91639, 'GPS_L': 14.22167},
    )
    assert r.status_code == 201
    gid = r.json()['ID']
    assert r.json()['GPS_B'] == pytest.approx(50.91639)
    assert r.json()['GPS_L'] == pytest.approx(14.22167)

    # Unrelated update omitting GPS_B / GPS_L preserves existing stored coordinates
    r_omit = client.put(
        f'/api/gipfel/{gid}',
        json={'GIPFEL': 'Schrammtorwächter (neu)', 'GEBIET_ID': 10, 'NOTIZ': 'Unchanged coords'},
    )
    assert r_omit.status_code == 200
    assert r_omit.json()['GPS_B'] == pytest.approx(50.91639)
    assert r_omit.json()['GPS_L'] == pytest.approx(14.22167)

    # Valid numeric zero and boundary coordinates
    for lat, lon in ((0, 0), (-90.0, -180.0), (90.0, 180.0)):
        r_ok = client.put(
            f'/api/gipfel/{gid}',
            json={'GIPFEL': 'Schrammtorwächter (neu)', 'GEBIET_ID': 10, 'GPS_B': lat, 'GPS_L': lon},
        )
        assert r_ok.status_code == 200
        assert r_ok.json()['GPS_B'] == pytest.approx(lat)
        assert r_ok.json()['GPS_L'] == pytest.approx(lon)

    # Out-of-range coordinates rejected with HTTP 422 without modifying stored data
    for bad_payload in (
        {'GIPFEL': 'BadLatHigh', 'GEBIET_ID': 10, 'GPS_B': 91.5, 'GPS_L': 14.0},
        {'GIPFEL': 'BadLatLow', 'GEBIET_ID': 10, 'GPS_B': -90.0001, 'GPS_L': 14.0},
        {'GIPFEL': 'BadLonHigh', 'GEBIET_ID': 10, 'GPS_B': 50.0, 'GPS_L': 181.0},
        {'GIPFEL': 'BadLonLow', 'GEBIET_ID': 10, 'GPS_B': 50.0, 'GPS_L': -180.5},
        {'GIPFEL': 'BadNaN', 'GEBIET_ID': 10, 'GPS_B': 'NaN', 'GPS_L': 14.0},
        {'GIPFEL': 'BadInf', 'GEBIET_ID': 10, 'GPS_B': 50.0, 'GPS_L': 'Infinity'},
    ):
        assert client.post('/api/gipfel', json=bad_payload).status_code == 422
        assert client.put(f'/api/gipfel/{gid}', json=bad_payload).status_code == 422

    # Stored coordinates remain unchanged after rejected PUTs
    after_bad = client.get(f'/api/gipfel/{gid}').json()
    assert after_bad['GPS_B'] == pytest.approx(90.0)
    assert after_bad['GPS_L'] == pytest.approx(180.0)

    # Explicit null clears coordinates
    r_clear = client.put(
        f'/api/gipfel/{gid}',
        json={'GIPFEL': 'Schrammtorwächter (neu)', 'GEBIET_ID': 10, 'GPS_B': None, 'GPS_L': None},
    )
    assert r_clear.status_code == 200
    assert r_clear.json()['GPS_B'] is None
    assert r_clear.json()['GPS_L'] is None


def test_gipfel_map_statuses_filters_and_coverage(client):
    with sqlite3.connect(backend.app.state.db_path) as con:
        con.executescript(
            """
            INSERT INTO LAND (ID, NKZ, LAND) VALUES (2, 'CZ', 'Tschechien');
            INSERT INTO REGIONEN (ID, LAND_ID, REGION) VALUES (2, 2, 'Böhmen');
            INSERT INTO GEBIETE (ID, REGION_ID, GEBIET, SKALA, GESTEIN) VALUES (20, 2, 'Tisá', 1, 1);
            INSERT INTO GIPFELGRUPPEN (ID, GEBIET_ID, GRUPPE) VALUES (5, 10, 'Schrammsteine');

            -- Summit 100 (Falkenstein): already has owner lead ascent (beg 10000 on weg 1000, GRDX 7)
            UPDATE GIPFEL SET GPS_B = 50.91639, GPS_L = 14.22167, GRUPPE_ID = 5 WHERE ID = 100;

            -- Summit 201: owner follow-only (positioned, GRDX 5)
            INSERT INTO GIPFEL (ID, GEBIET_ID, GRUPPE_ID, GIPFEL, NAME2, H, GPS_B, GPS_L, TYP)
            VALUES (201, 10, 5, 'Mönch', 'Mönchstein', 320, 50.91, 14.21, 1);
            INSERT INTO WEGE (ID, GIPFEL_ID, WEG, GRDX, TYP) VALUES (2010, 201, 'Alter Weg', 5, 1);
            INSERT INTO BEGEHUNGEN (ID, WEG_ID, DATUM) VALUES (20100, 2010, '2024-06-01');
            INSERT INTO SEILSCHAFT (ID, BEGEHUNG_ID, PERSON_ID, ART, STIL, VERSUCH, V)
            VALUES (201001, 20100, 1, 2, 1, 'F', 'F');

            -- Summit 202: owner attempt-only (positioned, GRDX 8)
            INSERT INTO GIPFEL (ID, GEBIET_ID, GIPFEL, H, GPS_B, GPS_L, TYP)
            VALUES (202, 10, 'Bloßstock', 330, 50.92, 14.23, 1);
            INSERT INTO WEGE (ID, GIPFEL_ID, WEG, GRDX, TYP) VALUES (2020, 202, 'Südkante', 8, 1);
            INSERT INTO BEGEHUNGEN (ID, WEG_ID, DATUM) VALUES (20200, 2020, '2024-06-02');
            INSERT INTO SEILSCHAFT (ID, BEGEHUNG_ID, PERSON_ID, ART, STIL, VERSUCH, V)
            VALUES (202001, 20200, 1, 1, 1, 'T', 'T');

            -- Summit 203: historical first ascent by non-owner only (positioned, GRDX 7)
            INSERT INTO GIPFEL (ID, GEBIET_ID, GIPFEL, H, GPS_B, GPS_L, TYP)
            VALUES (203, 10, 'Barbarine', 360, 50.90, 14.12, 1);
            INSERT INTO WEGE (ID, GIPFEL_ID, WEG, GRDX, TYP) VALUES (2030, 203, 'Erstweg', 7, 1);
            INSERT INTO BEGEHUNGEN (ID, WEG_ID, DATUM) VALUES (20300, 2030, '1905-09-19');
            INSERT INTO SEILSCHAFT (ID, BEGEHUNG_ID, PERSON_ID, ART, STIL, VERSUCH, V)
            VALUES (203001, 20300, 2, 1, 1, 'F', 'T');

            -- Summit 204: unpositioned (null coords), 0 routes
            INSERT INTO GIPFEL (ID, GEBIET_ID, GIPFEL, GPS_B, GPS_L, TYP)
            VALUES (204, 10, 'Nebelturm', NULL, NULL, 1);

            -- Summit 205: invalid legacy out-of-range coord -> counted as unpositioned
            INSERT INTO GIPFEL (ID, GEBIET_ID, GIPFEL, GPS_B, GPS_L, TYP)
            VALUES (205, 10, 'Altkoordinatenturm', 999.0, 14.0, 1);

            -- Summit 206: positioned in CZ / Region 2 / Gebiet 20
            INSERT INTO GIPFEL (ID, GEBIET_ID, GIPFEL, GPS_B, GPS_L, TYP)
            VALUES (206, 20, 'Tiský Turm', 50.79, 14.03, 1);
            INSERT INTO WEGE (ID, GIPFEL_ID, WEG, GRDX, TYP) VALUES (2060, 206, 'Nordwand', 8, 1);
            """
        )

    # Full Elbsandstein area query: 4 positioned (100, 201, 202, 203) + 2 unpositioned (204, 205)
    res = client.get('/api/gipfel/map', params={'gebiet_id': 10})
    assert res.status_code == 200
    body = res.json()
    assert (body['total'], body['positioned'], body['unpositioned']) == (6, 4, 2)
    by_id = {item['ID']: item for item in body['items']}
    assert by_id[100]['STATUS'] == 'led'
    assert by_id[100]['N_BEGEHUNGEN'] == 1
    assert by_id[100]['GRUPPE_ID'] == 5
    assert by_id[100]['GRUPPE'] == 'Schrammsteine'
    assert by_id[201]['STATUS'] == 'follow'
    assert by_id[201]['N_BEGEHUNGEN'] == 1
    assert by_id[202]['STATUS'] == 'attempt'
    assert by_id[202]['N_BEGEHUNGEN'] == 0
    # Historical first ascent without owner -> unclimbed, N_BEGEHUNGEN == 0
    assert by_id[203]['STATUS'] == 'unclimbed'
    assert by_id[203]['N_BEGEHUNGEN'] == 0

    unpos_ids = {item['ID'] for item in body['unpositioned_items']}
    assert unpos_ids == {204, 205}

    # Country & region filters
    cz = client.get('/api/gipfel/map', params={'land_id': 2}).json()
    assert [i['ID'] for i in cz['items']] == [206]
    assert cz['unpositioned'] == 0

    reg2 = client.get('/api/gipfel/map', params={'region_id': 2}).json()
    assert [i['ID'] for i in reg2['items']] == [206]

    # Group filter
    grp = client.get('/api/gipfel/map', params={'gruppe_id': 5}).json()
    assert {i['ID'] for i in grp['items']} == {100, 201}

    # Grade range filter (summit 100 has GRDX=5, 201 has GRDX=5, 202 has GRDX=8, 203 has GRDX=7)
    grd = client.get('/api/gipfel/map', params={'gebiet_id': 10, 'grdmin': 8}).json()
    assert [i['ID'] for i in grd['items']] == [202]
    assert grd['unpositioned'] == 0

    grd_max = client.get('/api/gipfel/map', params={'gebiet_id': 10, 'grdmax': 5}).json()
    assert {i['ID'] for i in grd_max['items']} == {100, 201}

    # only_mine=true includes owner lead, follow, AND attempt, excludes non-owner & unclimbed
    mine = client.get('/api/gipfel/map', params={'gebiet_id': 10, 'only_mine': 'true'}).json()
    assert {i['ID'] for i in mine['items']} == {100, 201, 202}
    assert mine['unpositioned'] == 0

    # Text search matches summit name (even 0-route unpositioned), alternate name, group, or route name
    s_unpos = client.get('/api/gipfel/map', params={'search': 'Nebelturm'}).json()
    assert s_unpos['total'] == 1
    assert [i['ID'] for i in s_unpos['unpositioned_items']] == [204]

    s_route = client.get('/api/gipfel/map', params={'search': 'Südkante'}).json()
    assert [i['ID'] for i in s_route['items']] == [202]

    # Combined search + grade filter
    s_combo = client.get('/api/gipfel/map', params={'search': 'Schrammsteine', 'grdmin': 5, 'grdmax': 5}).json()
    assert {i['ID'] for i in s_combo['items']} == {100, 201}
    s_combo_empty = client.get('/api/gipfel/map', params={'search': 'Schrammsteine', 'grdmin': 7}).json()
    assert s_combo_empty['total'] == 0


def test_gipfel_map_ownerless_fallback(ownerless_client):
    with sqlite3.connect(backend.app.state.db_path) as con:
        con.executescript(
            """
            UPDATE GIPFEL SET GPS_B = 50.91639, GPS_L = 14.22167 WHERE ID = 100;
            INSERT INTO GIPFEL (ID, GEBIET_ID, GIPFEL, GPS_B, GPS_L, TYP)
            VALUES (301, 10, 'Unbestiegen', 50.92, 14.22, 1);
            """
        )

    res = ownerless_client.get('/api/gipfel/map').json()
    by_id = {i['ID']: i for i in res['items']}
    assert by_id[100]['STATUS'] == 'climbed'
    assert by_id[100]['N_BEGEHUNGEN'] >= 1
    assert by_id[301]['STATUS'] == 'unclimbed'
    assert by_id[301]['N_BEGEHUNGEN'] == 0


def test_gipfel_map_minimal_schema_without_gps_columns(tmp_path: Path):
    db_path = tmp_path / 'minimal_no_gps.sqlite'
    with sqlite3.connect(db_path) as con:
        con.executescript(
            """
            CREATE TABLE LAND (ID INTEGER PRIMARY KEY, LAND TEXT);
            CREATE TABLE REGIONEN (ID INTEGER PRIMARY KEY, LAND_ID INTEGER, REGION TEXT);
            CREATE TABLE GEBIETE (ID INTEGER PRIMARY KEY, REGION_ID INTEGER, GEBIET TEXT);
            CREATE TABLE GIPFEL (ID INTEGER PRIMARY KEY, GEBIET_ID INTEGER, GIPFEL TEXT);
            CREATE TABLE WEGE (ID INTEGER PRIMARY KEY, GIPFEL_ID INTEGER, WEG TEXT, GRDX INTEGER);
            CREATE TABLE BEGEHUNGEN (ID INTEGER PRIMARY KEY, WEG_ID INTEGER, DATUM TEXT);
            INSERT INTO LAND (ID, LAND) VALUES (1, 'Deutschland');
            INSERT INTO REGIONEN (ID, LAND_ID, REGION) VALUES (1, 1, 'Sachsen');
            INSERT INTO GEBIETE (ID, REGION_ID, GEBIET) VALUES (10, 1, 'Elbsandstein');
            INSERT INTO GIPFEL (ID, GEBIET_ID, GIPFEL) VALUES (100, 10, 'Falkenstein');
            INSERT INTO WEGE (ID, GIPFEL_ID, WEG, GRDX) VALUES (1000, 100, 'Alter Weg', 5);
            """
        )
    prev_db = backend.app.state.db_path
    prev_cache = getattr(backend.app.state, '_integrity_cache', {})
    backend.app.state.db_path = db_path
    backend.app.state._integrity_cache = {}
    try:
        with TestClient(backend.app) as c:
            r = c.get('/api/gipfel/map')
            assert r.status_code == 200
            body = r.json()
            assert body['total'] == 1
            assert body['positioned'] == 0
            assert body['unpositioned'] == 1
            assert body['items'] == []
            assert body['unpositioned_items'] == [
                {
                    'ID': 100,
                    'GIPFEL': 'Falkenstein',
                    'NAME2': None,
                    'GEBIET_ID': 10,
                    'GEBIET': 'Elbsandstein',
                    'STATUS': 'unclimbed',
                }
            ]
    finally:
        backend.app.state.db_path = prev_db
        backend.app.state._integrity_cache = prev_cache
