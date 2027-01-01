"""Unit tests for SQLite schema integrity, full-table delta diffing, and conflict gating."""

import sqlite3
from unittest.mock import Mock

import pytest

import migrate_to_sqlite as m


@pytest.mark.parametrize("with_diagram", [False, True])
def test_migration_only_writes_er_diagram_on_request(tmp_path, monkeypatch, with_diagram):
    candidate = tmp_path / "TB6.sqlite.candidate"
    accepted = tmp_path / "TB6.sqlite"
    args = ["--candidate-db", str(candidate), "--accepted-db", str(accepted)]
    if with_diagram:
        args.append("--er-diagram")

    diagram = Mock(return_value="erDiagram")
    validate = Mock(return_value=0)
    promote = Mock()
    monkeypatch.setattr(m, "apply_runtime", Mock())
    monkeypatch.setattr(m, "preflight_diagnostics", Mock(return_value=True))
    monkeypatch.setattr(m, "migrate", Mock(return_value=["GIPFEL"]))
    monkeypatch.setattr(m, "generate_er_diagram", diagram)
    monkeypatch.setattr(m, "run_validation", validate)
    monkeypatch.setattr(m, "promote_candidate", promote)

    m.main(args)

    if with_diagram:
        diagram.assert_called_once_with(["GIPFEL"], tmp_path / "ER_diagram.md")
    else:
        diagram.assert_not_called()
    validate.assert_called_once_with(candidate, accepted)
    promote.assert_called_once_with(candidate, accepted)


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


def test_build_secondary_index_sqls_auto_fk_covering_dedup_and_pk_skip():
    tables_columns = {
        "REGIONEN": ["ID", "LAND_ID"],
        "GIPFEL": ["ID", "GEBIET_ID", "GRUPPE_ID"],
        "WEGE": ["ID", "GIPFEL_ID", "GRDX", "VAR_ZU"],
        "BEGEHUNGEN": ["ID", "WEG_ID", "DATUM"],
        "SEILSCHAFT": ["ID", "BEGEHUNG_ID", "PERSON_ID", "VERSUCH"],
        "VC": ["ID", "WEG_ID", "C"],
        "SELF_PK_FK": ["ID", "NAME"],
    }
    pks = {t: ["ID"] for t in tables_columns}
    fks = {
        "REGIONEN": [("LAND_ID", "LAND", "ID")],
        "GIPFEL": [("GEBIET_ID", "GEBIETE", "ID"), ("GRUPPE_ID", "GIPFELGRUPPEN", "ID")],
        "WEGE": [("GIPFEL_ID", "GIPFEL", "ID"), ("VAR_ZU", "WEGE", "ID")],
        "BEGEHUNGEN": [("WEG_ID", "WEGE", "ID")],
        "SEILSCHAFT": [("BEGEHUNG_ID", "BEGEHUNGEN", "ID"), ("PERSON_ID", "PERSONEN", "ID")],
        "VC": [("WEG_ID", "WEGE", "ID"), ("C", "C", "ID")],
        "SELF_PK_FK": [("ID", "REGIONEN", "ID")],
    }

    sqls = m.build_secondary_index_sqls(tables_columns, pks_by_table=pks, fks_by_table=fks)

    # Extra query-path & covering indexes are present
    assert 'CREATE INDEX "idx_WEGE_GRDX" ON "WEGE" ("GRDX")' in sqls
    assert 'CREATE INDEX "idx_BEGEHUNGEN_DATUM" ON "BEGEHUNGEN" ("DATUM")' in sqls
    assert 'CREATE INDEX "idx_SEILSCHAFT_PERSON_ID_VERSUCH_BEGEHUNG_ID" ON "SEILSCHAFT" ("PERSON_ID", "VERSUCH", "BEGEHUNG_ID")' in sqls
    assert 'CREATE INDEX "idx_VC_WEG_ID_C" ON "VC" ("WEG_ID", "C")' in sqls

    # Automatic FK indexes are emitted for non-covered FKs
    assert 'CREATE INDEX "idx_REGIONEN_LAND_ID" ON "REGIONEN" ("LAND_ID")' in sqls
    assert 'CREATE INDEX "idx_GIPFEL_GEBIET_ID" ON "GIPFEL" ("GEBIET_ID")' in sqls
    assert 'CREATE INDEX "idx_GIPFEL_GRUPPE_ID" ON "GIPFEL" ("GRUPPE_ID")' in sqls
    assert 'CREATE INDEX "idx_WEGE_GIPFEL_ID" ON "WEGE" ("GIPFEL_ID")' in sqls
    assert 'CREATE INDEX "idx_WEGE_VAR_ZU" ON "WEGE" ("VAR_ZU")' in sqls
    assert 'CREATE INDEX "idx_BEGEHUNGEN_WEG_ID" ON "BEGEHUNGEN" ("WEG_ID")' in sqls
    assert 'CREATE INDEX "idx_SEILSCHAFT_BEGEHUNG_ID" ON "SEILSCHAFT" ("BEGEHUNG_ID")' in sqls
    assert 'CREATE INDEX "idx_VC_C" ON "VC" ("C")' in sqls

    # FKs already covered by a covering index leftmost prefix are NOT duplicated
    assert 'CREATE INDEX "idx_SEILSCHAFT_PERSON_ID" ON "SEILSCHAFT" ("PERSON_ID")' not in sqls
    assert 'CREATE INDEX "idx_VC_WEG_ID" ON "VC" ("WEG_ID")' not in sqls

    # Single-column PK FK is skipped
    assert 'CREATE INDEX "idx_SELF_PK_FK_ID" ON "SELF_PK_FK" ("ID")' not in sqls

    # Missing optional tables (VS, VA, VN) are skipped cleanly without error
    assert not any('"VS"' in s or '"VA"' in s or '"VN"' in s for s in sqls)


def test_build_secondary_index_sqls_skips_missing_column():
    sqls = m.build_secondary_index_sqls(
        {"WEGE": ["ID", "GIPFEL_ID"]},
        pks_by_table={"WEGE": ["ID"]},
        fks_by_table={"WEGE": [("GIPFEL_ID", "GIPFEL", "ID")]},
    )
    assert sqls == ['CREATE INDEX "idx_WEGE_GIPFEL_ID" ON "WEGE" ("GIPFEL_ID")']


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
        # No extra user tracking tables or triggers; sqlite_stat1 is populated by ANALYZE
        user_tables = {
            r[0]
            for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )
        }
        all_tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        triggers = con.execute("SELECT name FROM sqlite_master WHERE type='trigger'").fetchall()
        indexes = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='index'")}
        assert user_tables == {"GEBIETE", "GIPFEL"}
        assert "sqlite_stat1" in all_tables
        assert triggers == []
        assert "idx_GIPFEL_GEBIET_ID" in indexes
        stat_rows = con.execute("SELECT tbl, idx FROM sqlite_stat1").fetchall()
        assert any(tbl == "GIPFEL" and idx == "idx_GIPFEL_GEBIET_ID" for tbl, idx in stat_rows)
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


def test_secondary_indexes_enable_covering_index_plans(tmp_path):
    db_path = tmp_path / "plans.sqlite"
    con = sqlite3.connect(db_path)
    try:
        con.executescript(
            """
            CREATE TABLE "WEGE" ("ID" INTEGER PRIMARY KEY, "GIPFEL_ID" INTEGER NOT NULL, "GRDX" INTEGER);
            CREATE TABLE "BEGEHUNGEN" ("ID" INTEGER PRIMARY KEY, "WEG_ID" INTEGER NOT NULL, "DATUM" TEXT);
            CREATE TABLE "SEILSCHAFT" (
                "ID" INTEGER PRIMARY KEY,
                "BEGEHUNG_ID" INTEGER NOT NULL,
                "PERSON_ID" INTEGER NOT NULL,
                "VERSUCH" TEXT NOT NULL
            );
            CREATE TABLE "C" ("ID" INTEGER PRIMARY KEY, "CHARAKTER" TEXT);
            CREATE TABLE "VC" ("ID" INTEGER PRIMARY KEY, "WEG_ID" INTEGER NOT NULL, "C" INTEGER NOT NULL);
            CREATE TABLE "S" ("ID" INTEGER PRIMARY KEY, "SIART" TEXT);
            CREATE TABLE "VS" ("ID" INTEGER PRIMARY KEY, "WEG_ID" INTEGER NOT NULL, "S" INTEGER NOT NULL);
            CREATE TABLE "A" ("ID" INTEGER PRIMARY KEY, "ANFORDERUNG" TEXT);
            CREATE TABLE "VA" ("ID" INTEGER PRIMARY KEY, "WEG_ID" INTEGER NOT NULL, "A" INTEGER NOT NULL);
            CREATE TABLE "N" ("ID" INTEGER PRIMARY KEY, "NEIGUNG" TEXT);
            CREATE TABLE "VN" ("ID" INTEGER PRIMARY KEY, "WEG_ID" INTEGER NOT NULL, "N" INTEGER NOT NULL);
            """
        )
        # Populate enough rows so SQLite's planner uses indexes rather than tiny-table scans
        con.executemany(
            'INSERT INTO "WEGE" VALUES (?, ?, ?)',
            [(i, (i % 50) + 1, (i % 25) + 1) for i in range(1, 501)],
        )
        con.executemany(
            'INSERT INTO "BEGEHUNGEN" VALUES (?, ?, ?)',
            [(i, (i % 200) + 1, f"202{(i % 6)}-0{(i % 9) + 1}-15") for i in range(1, 401)],
        )
        con.executemany(
            'INSERT INTO "SEILSCHAFT" VALUES (?, ?, ?, ?)',
            [(i, (i % 400) + 1, (i % 30) + 1, "T" if i % 10 == 0 else "F") for i in range(1, 801)],
        )
        for tbl, val_prefix in (("C", "char"), ("S", "si"), ("A", "anf"), ("N", "neig")):
            con.executemany(f'INSERT INTO "{tbl}" VALUES (?, ?)', [(i, f"{val_prefix}{i}") for i in range(1, 11)])
        for jtbl in ("VC", "VS", "VA", "VN"):
            con.executemany(
                f'INSERT INTO "{jtbl}" VALUES (?, ?, ?)',
                [(i, (i % 500) + 1, (i % 10) + 1) for i in range(1, 601)],
            )
        con.commit()

        tables_columns = {
            "WEGE": ["ID", "GIPFEL_ID", "GRDX"],
            "BEGEHUNGEN": ["ID", "WEG_ID", "DATUM"],
            "SEILSCHAFT": ["ID", "BEGEHUNG_ID", "PERSON_ID", "VERSUCH"],
            "C": ["ID", "CHARAKTER"],
            "VC": ["ID", "WEG_ID", "C"],
            "S": ["ID", "SIART"],
            "VS": ["ID", "WEG_ID", "S"],
            "A": ["ID", "ANFORDERUNG"],
            "VA": ["ID", "WEG_ID", "A"],
            "N": ["ID", "NEIGUNG"],
            "VN": ["ID", "WEG_ID", "N"],
        }
        pks = {t: ["ID"] for t in tables_columns}
        fks = {
            "WEGE": [("GIPFEL_ID", "GIPFEL", "ID")],
            "BEGEHUNGEN": [("WEG_ID", "WEGE", "ID")],
            "SEILSCHAFT": [("BEGEHUNG_ID", "BEGEHUNGEN", "ID"), ("PERSON_ID", "PERSONEN", "ID")],
            "VC": [("WEG_ID", "WEGE", "ID"), ("C", "C", "ID")],
            "VS": [("WEG_ID", "WEGE", "ID"), ("S", "S", "ID")],
            "VA": [("WEG_ID", "WEGE", "ID"), ("A", "A", "ID")],
            "VN": [("WEG_ID", "WEGE", "ID"), ("N", "N", "ID")],
        }
        m.create_secondary_indexes(con, tables_columns, pks_by_table=pks, fks_by_table=fks)

        def _plan(sql, params=()):
            return " | ".join(r[3] for r in con.execute("EXPLAIN QUERY PLAN " + sql, params).fetchall())

        assert "COVERING INDEX idx_SEILSCHAFT_PERSON_ID_VERSUCH_BEGEHUNG_ID" in _plan(
            "SELECT BEGEHUNG_ID FROM SEILSCHAFT WHERE PERSON_ID = ? AND VERSUCH = 'F'", (1,)
        )
        assert "COVERING INDEX idx_VC_WEG_ID_C" in _plan(
            'SELECT GROUP_CONCAT(c.CHARAKTER, ", ") FROM VC vc JOIN "C" c ON c.ID = vc.C WHERE vc.WEG_ID = ?', (1,)
        )
        assert "COVERING INDEX idx_VS_WEG_ID_S" in _plan(
            'SELECT GROUP_CONCAT(s.SIART, ", ") FROM VS vs JOIN S s ON s.ID = vs.S WHERE vs.WEG_ID = ?', (1,)
        )
        assert "COVERING INDEX idx_VA_WEG_ID_A" in _plan(
            'SELECT a.ANFORDERUNG FROM VA va JOIN A a ON a.ID = va.A WHERE va.WEG_ID = ?', (1,)
        )
        assert "COVERING INDEX idx_VN_WEG_ID_N" in _plan(
            'SELECT n.NEIGUNG FROM VN vn JOIN N n ON n.ID = vn.N WHERE vn.WEG_ID = ?', (1,)
        )
        assert "idx_WEGE_GRDX" in _plan("SELECT ID FROM WEGE WHERE GRDX >= ? AND GRDX <= ?", (10, 12))
        assert "idx_BEGEHUNGEN_DATUM" in _plan("SELECT ID FROM BEGEHUNGEN WHERE DATUM >= ?", ("2025-01-01",))
    finally:
        con.close()


def test_compare_sqlite_delta_ignores_secondary_indexes_and_sqlite_stat1(tmp_path):
    rows = [(i, 100 + i, f"2026-01-{(i % 28) + 1:02d}", f"note {i}") for i in range(1, 21)]
    acc_db = tmp_path / "unindexed_accepted.sqlite"
    cand_db = tmp_path / "indexed_candidate.sqlite"
    _make_begehungen_db(acc_db, rows)
    _make_begehungen_db(cand_db, rows)

    con = sqlite3.connect(cand_db)
    try:
        m.create_secondary_indexes(
            con,
            {"BEGEHUNGEN": ["ID", "WEG_ID", "DATUM", "NOTIZ"]},
            pks_by_table={"BEGEHUNGEN": ["ID"]},
            fks_by_table={"BEGEHUNGEN": [("WEG_ID", "WEGE", "ID")]},
        )
        stat_tables = {
            r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='sqlite_stat1'")
        }
        assert stat_tables == {"sqlite_stat1"}
    finally:
        con.close()

    delta = m.compare_sqlite_delta(cand_db, acc_db)
    assert delta["new"] == {}
    assert delta["deleted"] == {}
    assert delta["modified"] == {}
    assert delta["date_anomalies"] == []
    assert m.has_local_write_conflict(delta) is False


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


def test_validate_migration_fidelity_report_dir_env_and_flag_precedence(monkeypatch, tmp_path):
    from pathlib import Path
    import validate_migration_fidelity as vmf

    monkeypatch.delenv("TB_REPORT_DIR", raising=False)
    args_default = vmf.parse_args([])
    assert Path(args_default.report_dir) == vmf.DEFAULT_REPORT_DIR
    assert vmf.default_report_path().parent == vmf.DEFAULT_REPORT_DIR

    env_dir = tmp_path / "env_reports"
    monkeypatch.setenv("TB_REPORT_DIR", str(env_dir))
    args_env = vmf.parse_args([])
    assert Path(args_env.report_dir) == env_dir
    assert vmf.default_report_path().parent == env_dir

    flag_dir = tmp_path / "flag_reports"
    args_flag = vmf.parse_args(["--report-dir", str(flag_dir)])
    assert Path(args_flag.report_dir) == flag_dir
    assert vmf.default_report_path(Path(args_flag.report_dir)).parent == flag_dir


