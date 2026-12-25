# Proposal

## Why

Today, `TB6.sqlite` can only be produced by running the Firebird 2.1 migration pipeline (`fdb_restore.py` -> `migrate_to_sqlite.py`) because the SQLite schema is extracted dynamically from `TB6DATENBANK.FDB` along with 62 legacy staging, temporary report, trigger-cache, and TB6 Windows-desktop-only tables. Most future users will not have legacy Tourenbuch VI backups and need a Firebird-free way to initialize a clean, lean SQLite database from scratch, existing migrated databases need a safe way to prune unsupported legacy tables down to the same canonical schema without compromising the Firebird fidelity gate, and the backend must stop silently creating broken 0-byte database files when `TB6.sqlite` is missing (#41).

## What Changes

- Commit the **47-table lean canonical runtime SQLite schema** (`schema/schema.sql`) with TB6-compatible column definitions, primary keys (all 47 tables have PKs), foreign keys (38 FKs, `ON DELETE RESTRICT`, zero references outside the 47 tables), `NOT NULL` constraints, literal `DEFAULT`s, and the deterministic secondary indexes from #26 — excluding 62 non-canonical tables (40 legacy staging/temp/cache/updater tables + 22 TB6 Windows-desktop-only tables such as `WEGE_VERSIONEN`, `KARTEN`, `KOORDINATEN`, `REPORTS`, and unused desktop bookmark/pitch tables).
- Commit the deterministic UTF-8 reference/lookup seed (`schema/seed_reference.sql`) covering the 27 static lookup tables (~700 rows, zero binary BLOBs, zero personal/catalog rows, omitting user-created `TAGS` with `ID >= 1000` and their `V_TAGTYP` links).
- Add a cross-platform bootstrap CLI (`init_db.py`, with `--help`) to initialize a fresh `TB6.sqlite` (or custom `--db` path) atomically from `schema/` with zero Firebird dependency, verifying foreign-key integrity and running `ANALYZE`, with optional creation of the initial logbook owner (`PERSONEN` + `NUTZER`) and overwrite protection unless `--force` is passed.
- Add a companion standalone cleanup CLI (`clean_db.py`, with `--help`) that prunes an existing migrated SQLite database down to the exact 47-table canonical schema (supporting `--dry-run`, `--output <path>`, and `--in-place` with automatic `.previous` backup, atomic promotion, `PRAGMA foreign_key_check`, `PRAGMA integrity_check`, `VACUUM`, and `ANALYZE`) — keeping `migrate_to_sqlite.py` and `validate_migration_fidelity.py` 100% untouched.
- Harden missing-database handling in `app.py` (with `--help` documenting `TB_DB_PATH` and options): open read connections in read-only URI mode so missing files never silently create a 0-byte `TB6.sqlite`, return HTTP 503 with actionable guidance pointing to `init_db.py` (plus restore/migration) on API requests when the DB is absent, and fail fast in `py app.py` startup when the resolved DB file does not exist.
- Document design rationale in `.github/development-journal.md`, new/changed user-facing CLI workflows in `README.md` and `SETUP.md`, and developer testing workflows (including non-destructive testing of fresh/cleaned canonical databases via `TB_DB_PATH`) in a new `DEVELOPMENT.md`.

## Capabilities

### New Capabilities

- `sqlite-bootstrap`: Lean 47-table canonical runtime SQLite schema and 27-table reference seed, Firebird-free empty-database initialization CLI (`init_db.py`), standalone migrated-database canonicalization CLI (`clean_db.py`), `--help` CLI explorability across new/changed entry points, and safe missing-database handling in `app.py`.

### Modified Capabilities

<!-- None. Full runtime-vs-migration documentation split is tracked separately in #42; existing write-api, logbook-owner, migration-fidelity-validation, and sqlite-secondary-indexes contracts remain intact. -->

## Impact

- **New files**:
  - `schema/schema.sql` — 47-table canonical runtime DDL + secondary indexes
  - `schema/seed_reference.sql` — 27-table deterministic UTF-8 reference seed (~700 rows)
  - `init_db.py` — standalone database bootstrap CLI (zero Firebird/migration imports)
  - `clean_db.py` — standalone SQLite cleanup/pruning CLI targeting the canonical 47-table schema (zero Firebird/migration imports)
  - `test_init_db.py` — unit & integration tests for `init_db.py`, `clean_db.py`, schema/index parity, `--help` flags, and `app.py` interoperability
  - `DEVELOPMENT.md` — developer guide covering non-destructive testing with `TB_DB_PATH`, backend/frontend test loops, and schema maintenance
- **Modified files**:
  - `app.py` — read-only missing-DB guard in `db()`, updated missing-DB wording in `ensure_writable_schema()`, startup preflight check and enriched `--help` in `main()`
  - `test_app_api.py` — tests verifying missing-DB HTTP 503 without creating a 0-byte file, spaces in paths, startup failure on missing DB, and `app.py --help`
  - `.github/development-journal.md` — design rationale for the 47-table canonical core, standalone `clean_db.py` vs. migration fidelity gate, and `TB_DB_PATH` testing
  - `README.md`, `SETUP.md`, `CHANGELOG.md` — user-facing documentation for `init_db.py`, `clean_db.py`, `TB_DB_PATH`, and safe missing-DB behavior
- **Dependencies**: None (Python standard library `sqlite3` only).
- **Decoupling**: Preserves `TB6.sqlite` as the sole contract and keeps Firebird migration + fidelity gate (`migrate_to_sqlite.py` / `validate_migration_fidelity.py`) untouched.
