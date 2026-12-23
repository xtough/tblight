"""Isolated unit tests for the FastAPI backend (app.py) — zero Firebird/TB6.sqlite dependency."""

import sqlite3
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import app as backend


CONSTRAINED_SCHEMA = """
CREATE TABLE "LAND" ("ID" INTEGER PRIMARY KEY, "LAND" TEXT);
CREATE TABLE "REGIONEN" (
    "ID" INTEGER PRIMARY KEY,
    "LAND_ID" INTEGER,
    "REGION" TEXT,
    "NAME2" TEXT,
    FOREIGN KEY ("LAND_ID") REFERENCES "LAND" ("ID") ON DELETE RESTRICT
);
CREATE TABLE "GESTEINE" ("ID" INTEGER PRIMARY KEY, "GESTEIN" TEXT);
CREATE TABLE "GEBIETE" (
    "ID" INTEGER PRIMARY KEY,
    "REGION_ID" INTEGER NOT NULL,
    "GEBIET" TEXT NOT NULL,
    "NAME2" TEXT,
    "GESTEIN" INTEGER,
    "NOTIZ" TEXT,
    "X" TEXT NOT NULL DEFAULT 'F',
    "B" TEXT NOT NULL DEFAULT 'F',
    FOREIGN KEY ("REGION_ID") REFERENCES "REGIONEN" ("ID") ON DELETE RESTRICT,
    FOREIGN KEY ("GESTEIN") REFERENCES "GESTEINE" ("ID") ON DELETE RESTRICT
);
CREATE TABLE "GIPFELTYPEN" ("ID" INTEGER PRIMARY KEY, "TYP" TEXT, "INFO" TEXT, "SYMBOL" BLOB, "GIF" TEXT);
CREATE TABLE "WEGETYPEN" ("ID" INTEGER PRIMARY KEY, "WEGTYP" TEXT);
CREATE TABLE "GRADE" ("GRDX" INTEGER PRIMARY KEY, "GRD" TEXT, "GRDR" TEXT);
CREATE TABLE "PERSONEN" (
    "ID" INTEGER PRIMARY KEY,
    "NAME" TEXT,
    "VORNAME" TEXT,
    "SPITZNAME" TEXT,
    "X" TEXT NOT NULL DEFAULT 'F'
);
CREATE TABLE "BEGART" ("ID" INTEGER PRIMARY KEY, "ART" TEXT, "TEXT" TEXT, "V" TEXT);
CREATE TABLE "BEGSTIL" ("ID" INTEGER PRIMARY KEY, "STIL" TEXT, "TEXT" TEXT, "BEWERTUNG" INTEGER, "ORIGINAL" TEXT);

CREATE TABLE "GIPFEL" (
    "ID" INTEGER PRIMARY KEY,
    "GIP_GUID" TEXT,
    "GEBIET_ID" INTEGER NOT NULL,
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
    FOREIGN KEY ("TYP") REFERENCES "GIPFELTYPEN" ("ID") ON DELETE RESTRICT
);

CREATE TABLE "WEGE" (
    "ID" INTEGER PRIMARY KEY,
    "WEG_GUID" TEXT,
    "GIPFEL_ID" INTEGER NOT NULL,
    "WEG" TEXT NOT NULL,
    "NAME2" TEXT,
    "QW" INTEGER,
    "GRDX" INTEGER,
    "GRDXOU" INTEGER,
    "GRDXRP" INTEGER,
    "NOTIZ" TEXT,
    "CRUX" TEXT,
    "TIPP" TEXT,
    "BESCHREIBUNG" TEXT,
    "TYP" INTEGER,
    "VAR_ZU" INTEGER,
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
    "X" TEXT NOT NULL DEFAULT 'F',
    "DU" TEXT NOT NULL DEFAULT 'F',
    "INDATE" TEXT,
    "LASTUPDATE" TEXT,
    FOREIGN KEY ("WEG_ID") REFERENCES "WEGE" ("ID") ON DELETE RESTRICT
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
"""

SEED_SQL = """
INSERT INTO "LAND" (ID, LAND) VALUES (1, 'Deutschland');
INSERT INTO "REGIONEN" (ID, LAND_ID, REGION, NAME2) VALUES (1, 1, 'Sachsen', NULL);
INSERT INTO "GESTEINE" (ID, GESTEIN) VALUES (1, 'Sandstein');
INSERT INTO "GEBIETE" (ID, REGION_ID, GEBIET, GESTEIN) VALUES (10, 1, 'Elbsandstein', 1);
INSERT INTO "GIPFELTYPEN" (ID, TYP, INFO, SYMBOL, GIF) VALUES (1, 'Gipfel', 'Klettergipfel', X'89504E47', 'g.gif');
INSERT INTO "WEGETYPEN" (ID, WEGTYP) VALUES (1, 'Kletterweg'), (2, 'Boulder');
INSERT INTO "GRADE" (GRDX, GRD, GRDR) VALUES (5, 'V', 'V'), (7, 'VIIa', 'VIIa'), (8, 'VIIb', 'VIIb');
INSERT INTO "PERSONEN" (ID, NAME, VORNAME, SPITZNAME) VALUES (1, 'Mustermann', 'Max', 'Maxi'), (2, 'Musterfrau', 'Erika', NULL);
INSERT INTO "BEGART" (ID, ART, TEXT, V) VALUES (1, 'V', 'Vorstieg', 'T'), (2, 'N', 'Nachstieg', 'F');
INSERT INTO "BEGSTIL" (ID, STIL, TEXT, BEWERTUNG, ORIGINAL) VALUES (1, 'RP', 'Rotpunkt', 10, 'T'), (2, 'OS', 'Onsight', 12, 'T');
INSERT INTO "C" (ID, CHARAKTER) VALUES (1, 'Riss');
INSERT INTO "S" (ID, SIART) VALUES (1, 'Ring');
INSERT INTO "A" (ID, ANFORDERUNG) VALUES (1, 'Ausdauer');
INSERT INTO "N" (ID, NEIGUNG) VALUES (1, 'senkrecht');
INSERT INTO "GIPFEL" (ID, GEBIET_ID, GIPFEL, TYP, H) VALUES (100, 10, 'Falkenstein', 1, 381);
INSERT INTO "WEGE" (ID, GIPFEL_ID, WEG, GRDX, TYP) VALUES (1000, 100, 'Alter Weg', 5, 1);
INSERT INTO "BEGEHUNGEN" (ID, BEG_GUID, WEG_ID, DATUM, NOTIZ) VALUES (5000, 'ABCD1234', 1000, '2026-08-15', 'Klassiker');
INSERT INTO "SEILSCHAFT" (ID, BEGEHUNG_ID, PERSON_ID, ART, STIL, POSNR) VALUES (9000, 5000, 1, 1, 1, 1);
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


@pytest.fixture
def client(tmp_path):
    db_file = _create_db(tmp_path / "test_tb6.sqlite", constrained=True)
    prev = getattr(backend.app.state, "db_path", None)
    backend.app.state.db_path = db_file
    backend.app.state._integrity_cache = {}
    with TestClient(backend.app) as c:
        yield c
    backend.app.state.db_path = prev
    backend.app.state._integrity_cache = {}


@pytest.fixture
def legacy_client(tmp_path):
    db_file = _create_db(tmp_path / "legacy_tb6.sqlite", constrained=False)
    prev = getattr(backend.app.state, "db_path", None)
    backend.app.state.db_path = db_file
    backend.app.state._integrity_cache = {}
    with TestClient(backend.app) as c:
        yield c
    backend.app.state.db_path = prev
    backend.app.state._integrity_cache = {}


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
