"""Unit tests for SQLite schema integrity, full-table delta diffing, and conflict gating."""

import sqlite3
import pytest

import migrate_to_sqlite as m


# ── Task Group 2: SQLite DDL & Foreign Key Integrity ─────────────────────────


def test_build_create_table_sql_integer_pk_fk_not_null_and_default():
    cols = [
        ("ID", 8, 0, 0),          # INTEGER
        ("GEBIET_ID", 8, 0, 0),   # INTEGER
        ("GIPFEL", 37, 0, 0),     # VARCHAR -> TEXT
        ("X", 14, 0, 0),          # CHAR -> TEXT
    ]
    ddl = m.build_create_table_sql(
        "GIPFEL",
        cols,
        pk_cols=["ID"],
        fk_defs=[("GEBIET_ID", "GEBIETE", "ID")],
        not_null_cols={"ID", "GEBIET_ID", "GIPFEL", "X"},
        col_defaults={"X": "DEFAULT 'F'", "GIPFEL": "DEFAULT CURRENT_USER"},
    )
    assert '"ID" INTEGER PRIMARY KEY' in ddl
    assert '"GEBIET_ID" INTEGER NOT NULL' in ddl
    assert '"GIPFEL" TEXT NOT NULL' in ddl
    assert "DEFAULT CURRENT_USER" not in ddl
    assert "\"X\" TEXT NOT NULL DEFAULT 'F'" in ddl
    assert 'FOREIGN KEY ("GEBIET_ID") REFERENCES "GEBIETE" ("ID") ON DELETE RESTRICT' in ddl
    assert "ON DELETE CASCADE" not in ddl


def test_build_create_table_sql_composite_pk_and_text_pk():
    composite = m.build_create_table_sql(
        "JOIN_TBL",
        [("A_ID", 8, 0, 0), ("B_ID", 8, 0, 0)],
        pk_cols=["A_ID", "B_ID"],
        not_null_cols={"A_ID", "B_ID"},
    )
    assert 'PRIMARY KEY ("A_ID", "B_ID")' in composite

    text_pk = m.build_create_table_sql(
        "DB_URL",
        [("ZIEL", 37, 0, 0), ("URL", 37, 0, 0)],
        pk_cols=["ZIEL"],
        not_null_cols={"ZIEL"},
    )
    assert '"ZIEL" TEXT NOT NULL' in text_pk
    assert 'PRIMARY KEY ("ZIEL")' in text_pk


def test_verify_sqlite_foreign_keys_valid_and_orphan(tmp_path):
    db_path = tmp_path / "fk_test.sqlite"
    con = sqlite3.connect(db_path)
    try:
        con.execute("PRAGMA foreign_keys=OFF")
        con.execute(
            m.build_create_table_sql(
                "GEBIETE", [("ID", 8, 0, 0), ("GEBIET", 37, 0, 0)], pk_cols=["ID"]
            )
        )
        con.execute(
            m.build_create_table_sql(
                "GIPFEL",
                [("ID", 8, 0, 0), ("GEBIET_ID", 8, 0, 0), ("GIPFEL", 37, 0, 0)],
                pk_cols=["ID"],
                fk_defs=[("GEBIET_ID", "GEBIETE", "ID")],
                not_null_cols={"GEBIET_ID", "GIPFEL"},
            )
        )
        con.execute('INSERT INTO "GEBIETE" (ID, GEBIET) VALUES (1, "Elbsandstein")')
        con.execute('INSERT INTO "GIPFEL" (GEBIET_ID, GIPFEL) VALUES (1, "Falkenstein")')
        con.commit()

        assert m.verify_sqlite_foreign_keys(con) == []

        # ON DELETE RESTRICT prevents deleting referenced parent
        with pytest.raises(sqlite3.IntegrityError):
            con.execute('DELETE FROM "GEBIETE" WHERE ID = 1')
        con.rollback()

        # Orphan row loaded with FKs off is caught by verify_sqlite_foreign_keys
        con.execute("PRAGMA foreign_keys=OFF")
        con.execute('INSERT INTO "GIPFEL" (ID, GEBIET_ID, GIPFEL) VALUES (2, 999, "Orphan")')
        con.commit()

        violations = m.verify_sqlite_foreign_keys(con)
        assert len(violations) == 1
        assert violations[0][0] == "GIPFEL"
    finally:
        con.close()


def test_migrate_emits_constraints_and_fails_on_fk_violation(tmp_path, monkeypatch):
    def _mock_fb(orphan=False):
        monkeypatch.setattr(m, "get_tables", lambda: ["GEBIETE", "GIPFEL"])
        monkeypatch.setattr(m, "get_primary_keys", lambda: {"GEBIETE": ["ID"], "GIPFEL": ["ID"]})
        monkeypatch.setattr(m, "get_foreign_keys", lambda: [("GIPFEL", "GEBIET_ID", "GEBIETE", "ID")])
        monkeypatch.setattr(
            m, "get_not_null_columns", lambda: {"GEBIETE": {"ID", "GEBIET"}, "GIPFEL": {"ID", "GEBIET_ID", "GIPFEL"}}
        )
        monkeypatch.setattr(m, "get_column_defaults", lambda: {})
        monkeypatch.setattr(m, "get_row_count", lambda t: 1)
        monkeypatch.setattr(
            m,
            "get_columns",
            lambda t: [("ID", 8, 0, 0), ("GEBIET", 37, 0, 0)]
            if t == "GEBIETE"
            else [("ID", 8, 0, 0), ("GEBIET_ID", 8, 0, 0), ("GIPFEL", 37, 0, 0)],
        )
        monkeypatch.setattr(
            m,
            "export_table_records",
            lambda t, cols: [["1", "Pfalz"]]
            if t == "GEBIETE"
            else [["10", "999" if orphan else "1", "Teufelstisch"]],
        )

    _mock_fb(orphan=False)
    ok_db = tmp_path / "ok.sqlite"
    m.migrate(ok_db)

    con = sqlite3.connect(ok_db)
    try:
        # No extra tracking tables or triggers
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        triggers = con.execute("SELECT name FROM sqlite_master WHERE type='trigger'").fetchall()
        assert tables == {"GEBIETE", "GIPFEL"}
        assert triggers == []
        # PK and FK metadata exist
        assert any(r[5] > 0 for r in con.execute('PRAGMA table_info("GIPFEL")'))
        fks = con.execute('PRAGMA foreign_key_list("GIPFEL")').fetchall()
        assert len(fks) == 1
        assert fks[0][2] == "GEBIETE"
        assert fks[0][6] == "RESTRICT"
    finally:
        con.close()

    _mock_fb(orphan=True)
    bad_db = tmp_path / "bad.sqlite"
    with pytest.raises(RuntimeError, match="foreign key check failed"):
        m.migrate(bad_db)


# ── Task Group 3: Full-Table Delta Diff & Conflict Gate ──────────────────────


def _make_begehungen_db(path, rows):
    con = sqlite3.connect(path)
    try:
        con.execute(
            'CREATE TABLE "BEGEHUNGEN" ("ID" INTEGER PRIMARY KEY, "WEG_ID" INTEGER NOT NULL, "DATUM" TEXT, "NOTIZ" TEXT)'
        )
        con.executemany(
            'INSERT INTO "BEGEHUNGEN" ("ID", "WEG_ID", "DATUM", "NOTIZ") VALUES (?, ?, ?, ?)',
            rows,
        )
        con.commit()
    finally:
        con.close()


def test_compare_sqlite_delta_detects_modified_and_id_collision_above_500_rows(tmp_path):
    base_rows = [(i, 100 + (i % 50), "2026-01-01", None) for i in range(1, 601)]
    # Accepted has local edit on row 42 and local insert ID=601 ("SQLite ascent")
    acc_rows = list(base_rows)
    acc_rows[41] = (42, 142, "2026-01-01", "edited locally")
    acc_rows.append((601, 200, "2026-09-21", "SQLite ascent"))

    # Candidate has original row 42 and a different Firebird ascent colliding on ID=601
    cand_rows = list(base_rows)
    cand_rows.append((601, 300, "2026-09-22", "Firebird ascent"))

    acc_db = tmp_path / "accepted.sqlite"
    cand_db = tmp_path / "candidate.sqlite"
    _make_begehungen_db(acc_db, acc_rows)
    _make_begehungen_db(cand_db, cand_rows)

    delta = m.compare_sqlite_delta(cand_db, acc_db)
    assert delta["skipped_large_tables"] == []
    assert delta["new"] == {}
    assert delta["deleted"] == {}
    assert "BEGEHUNGEN" in delta["modified"]
    mod = delta["modified"]["BEGEHUNGEN"]
    assert mod["count"] == 2
    by_pk = {s["pk"]: s["changes"] for s in mod["samples"]}
    assert by_pk[42]["NOTIZ"] == ("edited locally", None)
    assert by_pk[601]["WEG_ID"] == (200, 300)
    assert by_pk[601]["NOTIZ"] == ("SQLite ascent", "Firebird ascent")
    assert m.has_local_write_conflict(delta) is True


def test_compare_sqlite_delta_local_insert_only_triggers_conflict(tmp_path):
    acc_db = tmp_path / "acc.sqlite"
    cand_db = tmp_path / "cand.sqlite"
    _make_begehungen_db(acc_db, [(1, 10, "2026-05-01", None), (2, 11, "2026-09-21", "local only")])
    _make_begehungen_db(cand_db, [(1, 10, "2026-05-01", None)])

    delta = m.compare_sqlite_delta(cand_db, acc_db)
    assert delta["deleted"]["BEGEHUNGEN"]["count"] == 1
    assert delta["deleted"]["BEGEHUNGEN"]["samples"] == [2]
    assert delta["modified"] == {}
    assert m.has_local_write_conflict(delta) is True


def test_compare_sqlite_delta_additive_and_date_anomaly_no_conflict(tmp_path):
    acc_db = tmp_path / "acc.sqlite"
    cand_db = tmp_path / "cand.sqlite"
    _make_begehungen_db(acc_db, [(1, 10, "2026-08-01", None)])
    _make_begehungen_db(
        cand_db,
        [(1, 10, "2026-08-01", None), (2, 11, "2026-07-15", "retroactive"), (3, 12, "2026-09-01", "new")],
    )

    delta = m.compare_sqlite_delta(cand_db, acc_db)
    assert delta["new"]["BEGEHUNGEN"]["count"] == 2
    assert delta["deleted"] == {}
    assert delta["modified"] == {}
    assert len(delta["date_anomalies"]) == 1
    assert delta["date_anomalies"][0]["pk"] == 2
    assert m.has_local_write_conflict(delta) is False


@pytest.mark.parametrize("user_input,expected", [("y", True), ("Y", True), ("n", False), ("", False), ("overwrite", False)])
def test_prompt_delta_acknowledgment_additive_only(monkeypatch, capsys, user_input, expected):
    delta = {"new": {"BEGEHUNGEN": {"count": 2, "samples": [2, 3]}}, "deleted": {}, "modified": {}, "date_anomalies": []}
    prompts = []
    monkeypatch.setattr("builtins.input", lambda p: (prompts.append(p), user_input)[1])
    assert m.prompt_delta_acknowledgment(delta) is expected
    assert "[y/N]" in prompts[0]
    assert "WARNING" not in capsys.readouterr().out


@pytest.mark.parametrize(
    "user_input,expected",
    [("overwrite", True), ("OVERWRITE", True), ("Overwrite", True), ("y", False), ("Y", False), ("stop", False), ("n", False), ("", False)],
)
def test_prompt_delta_acknowledgment_conflict_requires_overwrite(monkeypatch, capsys, user_input, expected):
    delta = {
        "new": {},
        "deleted": {"BEGEHUNGEN": {"count": 1, "samples": [99]}},
        "modified": {"WEGE": {"count": 1, "samples": [{"pk": 5, "changes": {"WEG": ("A", "B")}}]}},
        "date_anomalies": [],
    }
    prompts = []
    monkeypatch.setattr("builtins.input", lambda p: (prompts.append(p), user_input)[1])
    assert m.prompt_delta_acknowledgment(delta) is expected
    out = capsys.readouterr().out
    assert "WARNING: Potential local-write conflict" in out
    assert "overwrite" in prompts[0]

