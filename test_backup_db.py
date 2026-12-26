"""Isolated unit tests for backup_db.py — zero Firebird or committed TB6.sqlite dependency."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import zipfile
from pathlib import Path

import pytest

import backup_db
import init_db


@pytest.fixture(scope="session")
def canonical_template_db(tmp_path_factory: pytest.TempPathFactory) -> Path:
    tpl = tmp_path_factory.mktemp("canonical") / "template.sqlite"
    init_db.init_database(
        tpl,
        force=True,
        owner=("Ada", "Lovelace", "Ada"),
    )
    con = sqlite3.connect(tpl)
    con.execute("PRAGMA foreign_keys = ON")
    try:
        land_id = con.execute("SELECT ID FROM LAND ORDER BY ID LIMIT 1").fetchone()[0]
        art_id = con.execute("SELECT ID FROM BEGART ORDER BY ID LIMIT 1").fetchone()[0]
        stil_id = con.execute("SELECT ID FROM BEGSTIL ORDER BY ID LIMIT 1").fetchone()[0]
        grdx = con.execute("SELECT GRDX FROM GRADE WHERE GRDX > 0 ORDER BY GRDX LIMIT 1").fetchone()[0]
        con.execute("INSERT INTO REGIONEN (ID, LAND_ID, REGION) VALUES (1, ?, 'Sachsen')", (land_id,))
        con.execute("INSERT INTO GEBIETE (ID, REGION_ID, GEBIET) VALUES (1, 1, 'Elbsandstein')")
        con.execute(
            "INSERT INTO GIPFEL (ID, GEBIET_ID, GIPFEL, PRIVAT) VALUES (1, 1, 'Falkenstein', 'F')"
        )
        con.execute(
            "INSERT INTO WEGE (ID, GIPFEL_ID, WEG, GRDX, PRIVAT) VALUES (1, 1, 'Alter Weg', ?, 'F')",
            (grdx,),
        )
        con.execute(
            "INSERT INTO BEGEHUNGEN (ID, WEG_ID, DATUM) VALUES (1, 1, '2026-06-15')"
        )
        con.execute(
            "INSERT INTO SEILSCHAFT (ID, BEGEHUNG_ID, PERSON_ID, ART, STIL, VERSUCH, V) "
            "VALUES (1, 1, 1, ?, ?, 'F', 'T')",
            (art_id, stil_id),
        )
        con.commit()
    finally:
        con.close()
    return tpl


@pytest.fixture()
def make_db(canonical_template_db: Path):
    import shutil

    def _make(db_path: Path, *, area_name: str = "Elbsandstein", route_name: str = "Alter Weg") -> Path:
        db_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(canonical_template_db, db_path)
        if area_name != "Elbsandstein" or route_name != "Alter Weg":
            con = sqlite3.connect(db_path)
            try:
                con.execute("UPDATE GEBIETE SET GEBIET = ? WHERE ID = 1", (area_name,))
                con.execute("UPDATE WEGE SET WEG = ? WHERE ID = 1", (route_name,))
                con.commit()
            finally:
                con.close()
        return db_path

    return _make


def _read_area_name(db_path: Path) -> str:
    con = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        return con.execute("SELECT GEBIET FROM GEBIETE WHERE ID = 1").fetchone()[0]
    finally:
        con.close()


# ── Online Backup ────────────────────────────────────────────────────────────


def test_create_zip_backup_writes_manifest_and_matching_sha256(tmp_path: Path, make_db):
    src = make_db(tmp_path / "TB6.sqlite")
    out = tmp_path / "backup.sqlite.zip"

    summary = backup_db.create_backup(src, out, fmt="zip")

    assert out.is_file()
    assert summary["format"] == "zip"
    assert summary["tables"] == 47
    assert summary["counts"] == {"gebiete": 1, "gipfel": 1, "wege": 1, "begehungen": 1}

    with zipfile.ZipFile(out, "r") as zf:
        names = set(zf.namelist())
        assert names == {"TB6.sqlite", "manifest.json"}
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
        db_bytes = zf.read("TB6.sqlite")

    assert manifest["format_version"] == 1
    assert manifest["app"] == "tourenbuch-light"
    assert manifest["database_file"] == "TB6.sqlite"
    assert manifest["tables"] == 47
    assert manifest["size_bytes"] == len(db_bytes)
    assert manifest["sha256"] == hashlib.sha256(db_bytes).hexdigest()
    assert manifest["created_at"].endswith("Z")
    assert manifest["counts"] == {"gebiete": 1, "gipfel": 1, "wege": 1, "begehungen": 1}


def test_create_raw_sqlite_backup_captures_active_wal_transactions(tmp_path: Path, make_db):
    src = make_db(tmp_path / "TB6.sqlite", area_name="InitialArea")
    out = tmp_path / "wal_snapshot.sqlite"

    # Put source in WAL mode and commit a write while keeping a reader open so WAL stays uncheckpointed.
    writer = sqlite3.connect(src)
    writer.execute("PRAGMA journal_mode = WAL")
    reader = sqlite3.connect(src)
    reader.execute("BEGIN")
    reader.execute("SELECT COUNT(*) FROM GEBIETE").fetchone()
    writer.execute("UPDATE GEBIETE SET GEBIET = 'WalCommittedArea' WHERE ID = 1")
    writer.commit()

    try:
        summary = backup_db.create_backup(src, out, fmt="sqlite")
    finally:
        reader.close()
        writer.close()

    assert summary["format"] == "sqlite"
    assert _read_area_name(out) == "WalCommittedArea"


def test_backup_refuses_overwrite_without_force(tmp_path: Path, make_db):
    src = make_db(tmp_path / "TB6.sqlite")
    out = tmp_path / "existing.sqlite.zip"
    out.write_bytes(b"original-content")

    with pytest.raises(FileExistsError):
        backup_db.create_backup(src, out, fmt="zip", force=False)
    assert out.read_bytes() == b"original-content"

    backup_db.create_backup(src, out, fmt="zip", force=True)
    assert zipfile.is_zipfile(out)


def test_backup_missing_source_fails_without_creating_files(tmp_path: Path):
    missing = tmp_path / "missing.sqlite"
    out = tmp_path / "out.sqlite.zip"

    with pytest.raises(FileNotFoundError):
        backup_db.create_backup(missing, out)

    assert not missing.exists()
    assert not out.exists()


# ── Validated Restore ────────────────────────────────────────────────────────


def test_restore_zip_over_existing_creates_previous_snapshot(tmp_path: Path, make_db):
    active = make_db(tmp_path / "TB6.sqlite", area_name="ActiveArea")
    source_for_backup = make_db(tmp_path / "source.sqlite", area_name="RestoredArea")
    archive = tmp_path / "restore.sqlite.zip"
    backup_db.create_backup(source_for_backup, archive, fmt="zip")

    summary = backup_db.restore_database(archive, active)

    assert summary["input_format"] == "zip"
    assert summary["manifest_verified"] is True
    assert summary["previous_backup_created"] is True
    prev = tmp_path / "TB6.sqlite.previous"
    assert prev.is_file()
    assert _read_area_name(active) == "RestoredArea"
    assert _read_area_name(prev) == "ActiveArea"


def test_restore_raw_sqlite_onto_missing_target_skips_previous(tmp_path: Path, make_db):
    source = make_db(tmp_path / "source.sqlite", area_name="FreshRestore")
    target = tmp_path / "new_dir" / "TB6.sqlite"

    summary = backup_db.restore_database(source, target)

    assert target.is_file()
    assert summary["input_format"] == "sqlite"
    assert summary["previous_backup_created"] is False
    assert summary["previous_backup_path"] is None
    assert not (target.parent / "TB6.sqlite.previous").exists()
    assert _read_area_name(target) == "FreshRestore"


def test_restore_rejects_checksum_mismatch_without_touching_target(tmp_path: Path, make_db):
    active = make_db(tmp_path / "TB6.sqlite", area_name="KeepMe")
    source = make_db(tmp_path / "other.sqlite", area_name="Tampered")
    bad_zip = tmp_path / "bad_checksum.sqlite.zip"
    backup_db.create_backup(source, bad_zip, fmt="zip")

    # Rewrite manifest with wrong sha256
    tampered_zip = tmp_path / "tampered.sqlite.zip"
    with zipfile.ZipFile(bad_zip, "r") as zin, zipfile.ZipFile(tampered_zip, "w") as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "manifest.json":
                manifest = json.loads(data.decode("utf-8"))
                manifest["sha256"] = "0" * 64
                data = json.dumps(manifest).encode("utf-8")
            zout.writestr(item, data)

    with pytest.raises(backup_db.BackupValidationError, match="SHA-256 checksum mismatch"):
        backup_db.restore_database(tampered_zip, active)

    assert _read_area_name(active) == "KeepMe"
    assert not (tmp_path / "TB6.sqlite.previous").exists()


def test_restore_rejects_non_sqlite_and_corrupt_sqlite(tmp_path: Path, make_db):
    active = make_db(tmp_path / "TB6.sqlite", area_name="KeepMe")

    plain = tmp_path / "not_a_db.sqlite"
    plain.write_bytes(b"definitely not sqlite or zip")
    with pytest.raises(backup_db.BackupValidationError, match="Unsupported backup format"):
        backup_db.restore_database(plain, active)

    corrupt = tmp_path / "corrupt.sqlite"
    corrupt.write_bytes(backup_db.SQLITE_MAGIC + b"\xff" * 4096)
    with pytest.raises(backup_db.BackupValidationError):
        backup_db.restore_database(corrupt, active)

    assert _read_area_name(active) == "KeepMe"
    assert not (tmp_path / "TB6.sqlite.previous").exists()


def test_restore_rejects_foreign_key_violation(tmp_path: Path, make_db):
    active = make_db(tmp_path / "TB6.sqlite", area_name="KeepMe")
    broken = make_db(tmp_path / "broken_fk.sqlite", area_name="Broken")
    con = sqlite3.connect(broken)
    con.execute("PRAGMA foreign_keys = OFF")
    con.execute("INSERT INTO WEGE (ID, GIPFEL_ID, WEG, PRIVAT) VALUES (99, 99999, 'Orphan', 'F')")
    con.commit()
    con.close()

    with pytest.raises(backup_db.BackupValidationError, match="foreign_key_check"):
        backup_db.restore_database(broken, active)

    assert _read_area_name(active) == "KeepMe"
    assert not (tmp_path / "TB6.sqlite.previous").exists()


def test_restore_rejects_unconstrained_legacy_schema(tmp_path: Path, make_db):
    active = make_db(tmp_path / "TB6.sqlite", area_name="KeepMe")
    legacy = tmp_path / "legacy.sqlite"
    con = sqlite3.connect(legacy)
    con.execute("CREATE TABLE GIPFEL (ID INTEGER, GEBIET_ID INTEGER, GIPFEL TEXT)")
    con.execute("CREATE TABLE WEGE (ID INTEGER, GIPFEL_ID INTEGER, WEG TEXT)")
    con.execute("CREATE TABLE BEGEHUNGEN (ID INTEGER, WEG_ID INTEGER, DATUM TEXT)")
    con.execute("CREATE TABLE SEILSCHAFT (ID INTEGER, BEGEHUNG_ID INTEGER, PERSON_ID INTEGER)")
    con.commit()
    con.close()

    with pytest.raises(backup_db.BackupValidationError, match="integrity constraints"):
        backup_db.restore_database(legacy, active)

    assert _read_area_name(active) == "KeepMe"
    assert not (tmp_path / "TB6.sqlite.previous").exists()


def test_restore_rejects_unsafe_and_ambiguous_zips(tmp_path: Path, make_db):
    active = make_db(tmp_path / "TB6.sqlite", area_name="KeepMe")
    valid = make_db(tmp_path / "valid.sqlite", area_name="Valid")

    # Path traversal entry
    traversal_zip = tmp_path / "traversal.sqlite.zip"
    with zipfile.ZipFile(traversal_zip, "w") as zf:
        zf.write(valid, arcname="../evil.sqlite")
    with pytest.raises(backup_db.BackupValidationError, match="Unsafe path"):
        backup_db.restore_database(traversal_zip, active)

    # Zero .sqlite files
    empty_zip = tmp_path / "no_db.sqlite.zip"
    with zipfile.ZipFile(empty_zip, "w") as zf:
        zf.writestr("readme.txt", "hello")
    with pytest.raises(backup_db.BackupValidationError, match="does not contain a .sqlite"):
        backup_db.restore_database(empty_zip, active)

    # Multiple .sqlite files
    multi_zip = tmp_path / "multi.sqlite.zip"
    with zipfile.ZipFile(multi_zip, "w") as zf:
        zf.write(valid, arcname="a.sqlite")
        zf.write(valid, arcname="b.sqlite")
    with pytest.raises(backup_db.BackupValidationError, match="multiple .sqlite"):
        backup_db.restore_database(multi_zip, active)

    assert _read_area_name(active) == "KeepMe"


def test_restore_rejects_oversized_zip_extraction(tmp_path: Path, make_db):
    active = make_db(tmp_path / "TB6.sqlite", area_name="KeepMe")
    source = make_db(tmp_path / "source.sqlite", area_name="TooBig")
    archive = tmp_path / "archive.sqlite.zip"
    backup_db.create_backup(source, archive, fmt="zip")

    with pytest.raises(backup_db.BackupSizeError, match="maximum allowed size"):
        backup_db.restore_database(archive, active, max_bytes=1024)

    assert _read_area_name(active) == "KeepMe"
    assert not (tmp_path / "TB6.sqlite.previous").exists()


def test_restore_recovers_corrupted_active_database_and_preserves_previous(tmp_path: Path, make_db):
    active = tmp_path / "TB6.sqlite"
    active.write_bytes(b"corrupted-active-bytes")
    good = make_db(tmp_path / "good.sqlite", area_name="Recovered")

    summary = backup_db.restore_database(good, active)

    assert summary["previous_backup_created"] is True
    assert _read_area_name(active) == "Recovered"
    assert (tmp_path / "TB6.sqlite.previous").read_bytes() == b"corrupted-active-bytes"


# ── CLI Behavior & Help ──────────────────────────────────────────────────────


def test_cli_backup_and_restore_confirmation_gate(tmp_path: Path, capsys, make_db):
    active = make_db(tmp_path / "TB6.sqlite", area_name="BeforeCLI")
    replacement_src = make_db(tmp_path / "rep.sqlite", area_name="AfterCLI")
    archive = tmp_path / "cli_backup.sqlite.zip"

    rc = backup_db.main(["backup", "--db", str(replacement_src), "--output", str(archive)])
    assert rc == 0
    assert archive.is_file()

    # Non-interactive without --yes aborts
    rc_non_tty = backup_db.main(
        ["restore", "--db", str(active), "--input", str(archive)],
        is_tty=False,
    )
    assert rc_non_tty == 1
    assert _read_area_name(active) == "BeforeCLI"
    assert not (tmp_path / "TB6.sqlite.previous").exists()

    # Interactive declined aborts
    rc_declined = backup_db.main(
        ["restore", "--db", str(active), "--input", str(archive)],
        input_fn=lambda _: "no",
        is_tty=True,
    )
    assert rc_declined == 1
    assert _read_area_name(active) == "BeforeCLI"

    # Explicit --yes replaces and snapshots .previous
    rc_yes = backup_db.main(
        ["restore", "--db", str(active), "--input", str(archive), "--yes"],
        is_tty=False,
    )
    assert rc_yes == 0
    assert _read_area_name(active) == "AfterCLI"
    assert _read_area_name(tmp_path / "TB6.sqlite.previous") == "BeforeCLI"
    out = capsys.readouterr().out
    assert "Restored" in out


@pytest.mark.parametrize(
    "argv",
    [["--help"], ["backup", "--help"], ["restore", "--help"]],
)
def test_cli_help_exits_zero_without_modifying_files(argv: list[str], tmp_path: Path, capsys, monkeypatch):
    monkeypatch.setenv("TB_DB_PATH", str(tmp_path / "nonexistent.sqlite"))
    with pytest.raises(SystemExit) as exc:
        backup_db.main(argv)
    assert exc.value.code == 0
    out = capsys.readouterr().out
    assert "TB_DB_PATH" in out
    assert not (tmp_path / "nonexistent.sqlite").exists()


def test_database_status_handles_missing_and_present_database(tmp_path: Path, make_db):
    target = tmp_path / "TB6.sqlite"
    missing_status = backup_db.database_status(target)
    assert missing_status["exists"] is False
    assert missing_status["previous"]["exists"] is False
    assert not target.exists()

    make_db(target, area_name="StatusArea")
    status = backup_db.database_status(target)
    assert status["exists"] is True
    assert status["tables"] == 47
    assert status["writable_schema"] is True
    assert status["counts"] == {"gebiete": 1, "gipfel": 1, "wege": 1, "begehungen": 1}
    assert status["size_bytes"] > 0
    assert status["modified_at"].endswith("Z")
