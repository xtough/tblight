"""Unit and integration tests for canonical SQLite bootstrap (init_db.py)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import app as backend
import clean_db
import init_db
import migrate_to_sqlite

EXPECTED_CANONICAL_TABLES = {
    "A",
    "AUSRICHTUNG",
    "BEGART",
    "BEGEHUNGEN",
    "BEGSTIL",
    "C",
    "E",
    "FKEY",
    "GEBIETE",
    "GESTEINE",
    "GIPFEL",
    "GIPFELGRUPPEN",
    "GIPFELTYPEN",
    "GRADE",
    "GRADEUIAA",
    "GRDSPRUNG",
    "INFO",
    "LAGE",
    "LAND",
    "MSL",
    "N",
    "NUTZER",
    "PERSONEN",
    "Q",
    "QUELLEN",
    "REGIONEN",
    "S",
    "SEILSCHAFT",
    "SI",
    "SKALEN",
    "STATUS",
    "TAGESNOTIZ",
    "TAGS",
    "VA",
    "VC",
    "VE",
    "VI",
    "VL",
    "VN",
    "VS",
    "VTAG",
    "V_TAGTYP",
    "WEGE",
    "WEGETYPEN",
    "WERTUNGHEINI",
    "WERTUNGKKF",
    "ZIELTYPEN",
}

EXPECTED_SEEDED_REF_TABLES = {
    "A",
    "AUSRICHTUNG",
    "BEGART",
    "BEGSTIL",
    "C",
    "E",
    "GESTEINE",
    "GIPFELTYPEN",
    "GRADE",
    "GRADEUIAA",
    "GRDSPRUNG",
    "INFO",
    "LAGE",
    "LAND",
    "N",
    "Q",
    "QUELLEN",
    "S",
    "SI",
    "SKALEN",
    "STATUS",
    "TAGS",
    "V_TAGTYP",
    "WEGETYPEN",
    "WERTUNGHEINI",
    "WERTUNGKKF",
    "ZIELTYPEN",
}

EXPECTED_EMPTY_TABLES = EXPECTED_CANONICAL_TABLES - EXPECTED_SEEDED_REF_TABLES

FORBIDDEN_NON_CANONICAL_TABLES = {
    "COUNT_GIPFELBEST",
    "DB_DATENUPDATELOG",
    "DB_INTERNA",
    "DB_INTERNA_UPDATELOG",
    "DB_URL",
    "IMPORT_BDB_GIPFEL",
    "IMPORT_SONDERFORMATE",
    "IMPORT_SONDERFORMATE_AG",
    "IMPORT_TB5_BEGEHUNGEN",
    "IMPORT_TB5_GIPFEL",
    "IMPORT_TB5_WEGE",
    "IMPORT_TBO_INFO_WEGE",
    "IMPORT_TT_WEGE",
    "SPELL_GIPFELNAMEN",
    "SPELL_WEGNAMEN",
    "TBO_IMPORTAUSSCHLUSS",
    "TMP_GIPFELLISTE",
    "TMP_REPORT_BEGEHUNGEN",
    "TMP_STATISTIK_JAHRE",
    "TOPGIPFEL_SSZ",
    "TTKATALOGGIPFEL",
    "V_MINBEG_GIPFEL",
    "WEGE_VERSIONEN",
    "KARTEN",
    "KOORDINATEN",
    "REPORTS",
    "MONATSNAMEN",
    "VERSUCH",
    "PHRASEN",
    "ZETTELWEGE",
    "LESEZEICHEN",
    "MARKIERUNGEN",
    "BILDER",
    "AUTOREN",
    "KOMMENTARE",
    "PERSONENGRUPPEN",
    "VPG",
    "SL",
    "SLBEGEHUNGEN",
    "VSLA",
    "VSLC",
    "VSLS",
    "ALPORTE",
    "ORTSTYPEN",
}


def _configure_backend(db_path: Path):
    backend.app.state.db_path = db_path
    backend.app.state._integrity_cache = {}


def test_init_db_help_exits_zero_without_creating_files(tmp_path: Path, capsys):
    target = tmp_path / "should_not_exist.sqlite"
    with pytest.raises(SystemExit) as exc:
        init_db.main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "usage: init_db.py" in out
    assert "--db" in out
    assert "--force" in out
    assert "--owner-first-name" in out
    assert "TB_DB_PATH" in out
    assert not target.exists()


def test_init_db_creates_canonical_47_table_schema_and_seed(tmp_path: Path):
    db_path = tmp_path / "fresh.sqlite"
    rc = init_db.main(["--db", str(db_path)])
    assert rc == 0
    assert db_path.is_file()

    con = sqlite3.connect(db_path)
    try:
        tables = {
            r[0]
            for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        assert tables == EXPECTED_CANONICAL_TABLES
        assert len(tables) == 47
        assert tables.isdisjoint(FORBIDDEN_NON_CANONICAL_TABLES)

        # Every canonical table has a PK
        for t in sorted(tables):
            cols = con.execute(f'PRAGMA table_info("{t}")').fetchall()
            assert any(c[5] > 0 for c in cols), f"{t} missing PRIMARY KEY"

        # Foreign key integrity
        con.execute("PRAGMA foreign_keys = ON")
        assert con.execute("PRAGMA foreign_key_check").fetchall() == []

        # All 27 reference tables populated, UTF-8 umlauts intact, no user-created TAGS
        total_ref_rows = 0
        for t in sorted(EXPECTED_SEEDED_REF_TABLES):
            cnt = con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            assert cnt > 0, f"Reference table {t} is empty"
            total_ref_rows += cnt
        assert total_ref_rows == 700

        assert con.execute("SELECT LAND FROM LAND WHERE NKZ = 'A'").fetchone()[0] == "Österreich"
        assert con.execute("SELECT AUSRICHTUNG FROM AUSRICHTUNG WHERE HR = 'S'").fetchone()[0] == "südlich"
        assert con.execute("SELECT TITEL FROM TAGS WHERE ID = 5").fetchone()[0] == "zu Prüfen"
        assert con.execute("SELECT COUNT(*) FROM TAGS WHERE ID >= 1000").fetchone()[0] == 0

        # Personal and climbing catalog tables must be completely empty
        for t in sorted(EXPECTED_EMPTY_TABLES):
            cnt = con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
            assert cnt == 0, f"Expected empty table {t}, got {cnt} rows"

        # Planner statistics populated by ANALYZE
        has_stat1 = con.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sqlite_stat1'"
        ).fetchone()
        assert has_stat1 is not None
        assert con.execute("SELECT COUNT(*) FROM sqlite_stat1").fetchone()[0] > 0
    finally:
        con.close()

    ok, missing = backend.inspect_schema_integrity(db_path)
    assert ok is True
    assert missing == []


def test_init_db_secondary_indexes_match_migration_builder(tmp_path: Path):
    db_path = tmp_path / "indexed.sqlite"
    assert init_db.main(["--db", str(db_path)]) == 0

    con = sqlite3.connect(db_path)
    try:
        tables = sorted(
            r[0]
            for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        )
        tables_columns = {}
        pks_by_table = {}
        fks_by_table = {}
        for t in tables:
            cols = con.execute(f'PRAGMA table_info("{t}")').fetchall()
            tables_columns[t] = [c[1] for c in cols]
            pks_by_table[t] = [c[1] for c in sorted((c for c in cols if c[5] > 0), key=lambda x: x[5])]
            fks_by_table[t] = [
                (fk[3], fk[2], fk[4])
                for fk in con.execute(f'PRAGMA foreign_key_list("{t}")').fetchall()
            ]

        expected_sqls = migrate_to_sqlite.build_secondary_index_sqls(
            tables_columns, pks_by_table=pks_by_table, fks_by_table=fks_by_table
        )
        actual_sqls = [
            r[0]
            for r in con.execute(
                "SELECT sql FROM sqlite_master WHERE type='index' AND sql IS NOT NULL"
            ).fetchall()
        ]
        assert set(actual_sqls) == set(expected_sqls)
        assert len(actual_sqls) == len(expected_sqls)
    finally:
        con.close()


def test_init_db_owner_creation_and_api_resolution(tmp_path: Path):
    db_path = tmp_path / "with_owner.sqlite"
    rc = init_db.main(
        [
            "--db",
            str(db_path),
            "--owner-first-name",
            "Ada",
            "--owner-last-name",
            "Lovelace",
            "--owner-nickname",
            "Ada",
        ]
    )
    assert rc == 0

    _configure_backend(db_path)
    with TestClient(backend.app) as client:
        res = client.get("/api/owner")
        assert res.status_code == 200
        assert res.json() == {
            "owner": {
                "ID": 1,
                "VORNAME": "Ada",
                "NAME": "Lovelace",
                "SPITZNAME": "Ada",
            }
        }


@pytest.mark.parametrize(
    "owner_args",
    [
        ["--owner-first-name", "Ada"],
        ["--owner-last-name", "Lovelace"],
        ["--owner-nickname", "Ada"],
        ["--owner-first-name", "   ", "--owner-last-name", "Lovelace"],
        ["--owner-first-name", "Ada", "--owner-last-name", ""],
    ],
)
def test_init_db_rejects_incomplete_owner_args(tmp_path: Path, owner_args: list[str], capsys):
    db_path = tmp_path / "bad_owner.sqlite"
    rc = init_db.main(["--db", str(db_path), *owner_args])
    assert rc != 0
    assert "ERROR:" in capsys.readouterr().err
    assert not db_path.exists()


def test_init_db_overwrite_protection_and_force(tmp_path: Path, capsys):
    db_path = tmp_path / "existing.sqlite"
    db_path.write_bytes(b"sentinel-bytes")

    rc_no_force = init_db.main(["--db", str(db_path)])
    assert rc_no_force != 0
    assert "--force" in capsys.readouterr().err
    assert db_path.read_bytes() == b"sentinel-bytes"

    rc_force = init_db.main(["--db", str(db_path), "--force"])
    assert rc_force == 0
    con = sqlite3.connect(db_path)
    try:
        assert con.execute("SELECT COUNT(*) FROM LAND").fetchone()[0] > 0
    finally:
        con.close()


def test_init_db_paths_with_spaces_and_app_read_write_interop(tmp_path: Path):
    db_path = tmp_path / "my climbing dir" / "TB6 fresh.sqlite"
    assert init_db.main(["--db", str(db_path)]) == 0
    assert db_path.is_file()

    # Seed one Region and Gebiet directly so POST /api/gipfel can be exercised
    con = sqlite3.connect(db_path)
    try:
        con.execute("PRAGMA foreign_keys = ON")
        land_id = con.execute("SELECT ID FROM LAND WHERE NKZ = 'D'").fetchone()[0]
        con.execute(
            'INSERT INTO "REGIONEN" ("ID", "REGION", "LAND_ID") VALUES (1, \'Elbsandstein\', ?)',
            (land_id,),
        )
        con.execute(
            'INSERT INTO "GEBIETE" ("ID", "REGION_ID", "GEBIET", "SKALA", "GESTEIN") '
            "VALUES (1, 1, 'Rathen', 1, 1)"
        )
        con.commit()
    finally:
        con.close()

    _configure_backend(db_path)
    with TestClient(backend.app) as client:
        for endpoint in (
            "/api/grade_lookup",
            "/api/begart",
            "/api/begstil",
            "/api/gipfeltypen",
            "/api/wegetypen",
        ):
            r = client.get(endpoint)
            assert r.status_code == 200, f"{endpoint} failed"
            assert len(r.json()) > 0, f"{endpoint} returned empty list"

        assert client.get("/api/owner").status_code == 200
        assert client.get("/api/owner").json() == {"owner": None}
        assert client.get("/api/stats").status_code == 200

        create = client.post(
            "/api/gipfel",
            json={"GEBIET_ID": 1, "GIPFEL": "Lokomotive", "TYP": 1},
        )
        assert create.status_code == 201
        assert create.json()["GIPFEL"] == "Lokomotive"


def test_init_db_cleans_up_temp_file_on_schema_error(tmp_path: Path):
    bad_schema = tmp_path / "broken.sql"
    bad_schema.write_text("CREATE TABLE BROKEN (;", encoding="utf-8")
    target = tmp_path / "failed.sqlite"

    with pytest.raises(sqlite3.OperationalError):
        init_db.init_database(target, schema_path=bad_schema)

    assert not target.exists()
    leftovers = list(tmp_path.glob("*.tmp"))
    assert leftovers == []


# ── clean_db.py tests ────────────────────────────────────────────────────────


def _create_migrated_like_db(db_path: Path) -> None:
    """Create a canonical DB with real catalog data plus representative non-canonical tables."""
    assert init_db.main(["--db", str(db_path)]) == 0
    con = sqlite3.connect(db_path)
    try:
        con.execute("PRAGMA foreign_keys = ON")
        land_id = con.execute("SELECT ID FROM LAND WHERE NKZ = 'D'").fetchone()[0]
        con.execute(
            'INSERT INTO "REGIONEN" ("ID", "REGION", "LAND_ID") VALUES (1, \'Pfalz\', ?)',
            (land_id,),
        )
        con.execute(
            'INSERT INTO "GEBIETE" ("ID", "REGION_ID", "GEBIET", "SKALA", "GESTEIN") '
            "VALUES (1, 1, 'Dahner Gebiet', 1, 1)"
        )
        con.execute(
            'INSERT INTO "GIPFEL" ("ID", "GEBIET_ID", "GIPFEL", "PRIVAT") '
            "VALUES (1, 1, 'Braut und Bräutigam', 'F')"
        )
        # Inject representative legacy & TB6-desktop-only tables
        con.execute('CREATE TABLE "IMPORT_TB5_WEGE" ("REG" TEXT, "WEG" TEXT)')
        con.execute('INSERT INTO "IMPORT_TB5_WEGE" VALUES (\'PF001\', \'Alter Weg\'), (\'PF002\', \'Südwand\')')
        con.execute('CREATE TABLE "TMP_REPORT_BEGEHUNGEN" ("LNR" INTEGER)')
        con.execute('INSERT INTO "TMP_REPORT_BEGEHUNGEN" VALUES (1)')
        con.execute('CREATE TABLE "COUNT_GIPFELBEST" ("ID" INTEGER PRIMARY KEY, "C_V" INTEGER)')
        con.execute('INSERT INTO "COUNT_GIPFELBEST" VALUES (1, 3)')
        con.execute('CREATE TABLE "WEGE_VERSIONEN" ("ID" INTEGER PRIMARY KEY, "WEG_ID" INTEGER)')
        con.execute('INSERT INTO "WEGE_VERSIONEN" VALUES (1, 1), (2, 1), (3, 1)')
        con.execute('CREATE TABLE "KARTEN" ("ID" INTEGER PRIMARY KEY, "DATEI" TEXT)')
        con.execute('INSERT INTO "KARTEN" VALUES (1, \'SSZ-GRZ.GIF\')')
        con.execute('CREATE TABLE "KOORDINATEN" ("ID" INTEGER PRIMARY KEY, "X" INTEGER, "Y" INTEGER)')
        con.commit()
    finally:
        con.close()


def test_clean_db_help_exits_zero_without_touching_files(tmp_path: Path, capsys):
    with pytest.raises(SystemExit) as exc:
        clean_db.main(["--help"])
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "usage: clean_db.py" in out
    assert "--dry-run" in out
    assert "--output" in out
    assert "--in-place" in out
    assert "--force" in out
    assert "TB_DB_PATH" in out
    assert list(tmp_path.iterdir()) == []


def test_clean_db_dry_run_lists_non_canonical_without_modifying_source(tmp_path: Path, capsys):
    src = tmp_path / "migrated.sqlite"
    _create_migrated_like_db(src)
    before_bytes = src.read_bytes()

    rc = clean_db.main(["--db", str(src), "--dry-run"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "6 non-canonical table(s)" in out
    assert "8 row(s)" in out
    assert "IMPORT_TB5_WEGE: 2 row(s)" in out
    assert "WEGE_VERSIONEN: 3 row(s)" in out
    assert "KOORDINATEN: 0 row(s)" in out
    assert src.read_bytes() == before_bytes


def test_clean_db_dry_run_on_already_canonical_db(tmp_path: Path, capsys):
    src = tmp_path / "already_clean.sqlite"
    assert init_db.main(["--db", str(src)]) == 0
    capsys.readouterr()

    rc = clean_db.main(["--db", str(src), "--dry-run"])
    assert rc == 0
    assert "already canonical" in capsys.readouterr().out


def test_clean_db_output_preserves_source_and_canonical_rows(tmp_path: Path):
    src = tmp_path / "migrated.sqlite"
    dst = tmp_path / "cleaned.sqlite"
    _create_migrated_like_db(src)
    src_before = src.read_bytes()

    rc = clean_db.main(["--db", str(src), "--output", str(dst)])
    assert rc == 0
    assert dst.is_file()
    assert src.read_bytes() == src_before

    con = sqlite3.connect(dst)
    try:
        tables = {
            r[0]
            for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        assert tables == EXPECTED_CANONICAL_TABLES
        assert con.execute("SELECT GIPFEL FROM GIPFEL WHERE ID = 1").fetchone()[0] == "Braut und Bräutigam"
        assert con.execute("SELECT COUNT(*) FROM LAND").fetchone()[0] == 191
        con.execute("PRAGMA foreign_keys = ON")
        assert con.execute("PRAGMA foreign_key_check").fetchall() == []
        assert con.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    finally:
        con.close()


def test_clean_db_output_overwrite_guard_and_same_path_rejection(tmp_path: Path, capsys):
    src = tmp_path / "migrated.sqlite"
    dst = tmp_path / "existing.sqlite"
    _create_migrated_like_db(src)
    dst.write_bytes(b"keep-me")

    # Refuse overwrite without --force
    rc = clean_db.main(["--db", str(src), "--output", str(dst)])
    assert rc != 0
    assert "--force" in capsys.readouterr().err
    assert dst.read_bytes() == b"keep-me"

    # Reject same path as source
    rc_same = clean_db.main(["--db", str(src), "--output", str(src), "--force"])
    assert rc_same != 0
    assert "--in-place" in capsys.readouterr().err

    # Allow overwrite with --force
    rc_force = clean_db.main(["--db", str(src), "--output", str(dst), "--force"])
    assert rc_force == 0
    con = sqlite3.connect(dst)
    try:
        assert con.execute("SELECT GIPFEL FROM GIPFEL WHERE ID = 1").fetchone()[0] == "Braut und Bräutigam"
    finally:
        con.close()


def test_clean_db_in_place_saves_previous_backup_and_replaces_atomically(tmp_path: Path):
    src = tmp_path / "TB6.sqlite"
    _create_migrated_like_db(src)
    backup = tmp_path / "TB6.sqlite.previous"

    rc = clean_db.main(["--db", str(src), "--in-place"])
    assert rc == 0
    assert backup.is_file()

    # Backup still has the pre-clean non-canonical tables
    bcon = sqlite3.connect(backup)
    try:
        btables = {
            r[0]
            for r in bcon.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        assert "WEGE_VERSIONEN" in btables
        assert "IMPORT_TB5_WEGE" in btables
    finally:
        bcon.close()

    # Replaced DB has exact 47 canonical tables and intact user data
    con = sqlite3.connect(src)
    try:
        tables = {
            r[0]
            for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        assert tables == EXPECTED_CANONICAL_TABLES
        assert con.execute("SELECT GIPFEL FROM GIPFEL WHERE ID = 1").fetchone()[0] == "Braut und Bräutigam"
        con.execute("PRAGMA foreign_keys = ON")
        assert con.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        con.close()
