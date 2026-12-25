# Tasks

## 1. Secondary Index Generation and `ANALYZE` in `migrate_to_sqlite.py`

- [x] 1.1 Add `SQLITE_EXTRA_INDEXES` (`WEGE(GRDX)`, `BEGEHUNGEN(DATUM)`, `SEILSCHAFT(PERSON_ID, VERSUCH, BEGEHUNG_ID)`, `VC(WEG_ID, C)`, `VS(WEG_ID, S)`, `VA(WEG_ID, A)`, `VN(WEG_ID, N)`) and pure helper `build_secondary_index_sqls(tables_columns, pks_by_table, fks_by_table, extra_indexes=SQLITE_EXTRA_INDEXES)` to `migrate_to_sqlite.py`, emitting deterministic `CREATE INDEX "idx_<TABLE>_<COLS>"` DDL with deduplication of FKs already covered by a single-column PK or composite leftmost prefix, and verify with unit tests in `test_migration_delta.py` covering FK auto-indexing, covering-index deduplication, single-column PK skip, and missing optional table/column skipping.
- [x] 1.2 Wire post-load secondary index creation and `ANALYZE` into `migrate()` in `migrate_to_sqlite.py` (after `verify_sqlite_foreign_keys(sq)`, before WAL checkpoint and `journal_mode=DELETE`), update `test_migrate_emits_constraints_and_fails_on_fk_violation` in `test_migration_delta.py` to filter `name NOT LIKE 'sqlite_%'` and assert secondary indexes plus `sqlite_stat1` exist, and add unit tests verifying `EXPLAIN QUERY PLAN` covering-index usage (`SEILSCHAFT`, `VC`/`VS`/`VA`/`VN`) and zero false-positive diffs in `compare_sqlite_delta` between an indexed candidate and an unindexed accepted DB; verify with `pytest test_migration_delta.py`.
- [x] 1.3 Update `MIGRATION_FIDELITY.md` (step 1 / promotion flow) to document secondary index creation and `ANALYZE` (`sqlite_stat1`), and update `CHANGELOG.md` and `.github/development-journal.md` to record the indexing strategy and rationale; verify documentation accurately reflects the implemented DDL and gate flow.

## 2. Live Migration Verification & Benchmark

- [ ] 2.1 Run full `pytest` suite (`test_migration_delta.py`, `test_app_api.py`, `test_fdb_restore.py`) and verify all tests pass with zero regressions.
- [ ] 2.2 Run `migrate_to_sqlite.py` against local `TB6DATENBANK.FDB` into a candidate DB, verify `validate_migration_fidelity.py` passes all blocking checks, verify `compare_sqlite_delta` reports zero row changes against the existing `TB6.sqlite`, and record before/after `EXPLAIN QUERY PLAN` and latency benchmarks across `/api/laender/1`, `/api/wege`, `/api/wege/tree`, `/api/begehungen`, and `/api/stats`.
