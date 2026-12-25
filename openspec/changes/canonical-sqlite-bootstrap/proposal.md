# Proposal

## Why

Today, `TB6.sqlite` can only be produced by running the Firebird 2.1 migration pipeline (`fdb_restore.py` -> `migrate_to_sqlite.py`) because the SQLite schema is extracted dynamically from `TB6DATENBANK.FDB`. Most future users of Tourenbuch light will not have legacy Tourenbuch VI backups and need a Firebird-free way to initialize a clean, schema-valid SQLite database from scratch, while the backend must stop silently creating broken 0-byte database files when `TB6.sqlite` is missing (#41).

## What Changes

- Commit the canonical runtime SQLite schema (`schema/schema.sql`) covering the 69 runtime tables with TB6-compatible column definitions, primary keys, foreign keys (`ON DELETE RESTRICT`), `NOT NULL` constraints, literal `DEFAULT`s, and the deterministic secondary indexes from #26 (excluding the 40 legacy TB5/staging/temp/cache tables such as `IMPORT_*` and `TMP_REPORT_*`).
- Commit the deterministic reference/lookup seed (`schema/seed_reference.sql`) covering the 31 static lookup tables (countries, grading scales, difficulty tables, summit/route/ascent types, quality/protection/status scales, route attribute dictionaries, and built-in system tags — pure UTF-8 SQL with zero binary BLOBs and zero personal/user-created rows).
- Add a cross-platform CLI (`init_db.py`) to initialize a fresh `TB6.sqlite` (or custom `--db` path) atomically from `schema/` with zero Firebird dependency, verifying foreign-key integrity and running `ANALYZE`, with optional creation of the initial logbook owner (`PERSONEN` + `NUTZER`) and refusal to overwrite an existing database unless `--force` is explicitly provided.
- Harden missing-database handling in `app.py`: open read connections in read-only mode so missing files never silently create a 0-byte `TB6.sqlite`, return HTTP 503 with an actionable error message pointing to `init_db.py` (as well as restore/migration options) on API requests when the database is absent, and fail fast with clear instructions in `py app.py` startup when the configured database file does not exist.

## Capabilities

### New Capabilities

- `sqlite-bootstrap`: Canonical runtime SQLite schema and reference lookup seed, Firebird-free empty-database initialization CLI with optional initial logbook owner setup and overwrite protection, and safe missing-database handling in the backend.

### Modified Capabilities

<!-- None. Documentation split is tracked separately in #42; existing write-api, logbook-owner, and sqlite-secondary-indexes contracts remain intact. -->

## Impact

- **New files**:
  - `schema/schema.sql` — canonical runtime DDL + secondary indexes
  - `schema/seed_reference.sql` — deterministic reference/lookup seed data
  - `init_db.py` — standalone database bootstrap CLI (zero Firebird or migration imports)
  - `test_init_db.py` — unit & integration tests covering bootstrap, owner seeding, overwrite protection, schema/index parity, and `app.py` interoperability against a freshly initialized database
- **Modified files**:
  - `app.py` — read-only missing-DB guard in `db()`, updated missing-DB error wording in `ensure_writable_schema()`, startup preflight check in `main()`
  - `test_app_api.py` — tests verifying missing-DB requests return HTTP 503 without creating a 0-byte file and startup fails cleanly when the database file is absent
- **Dependencies**: None (uses Python standard library `sqlite3` only).
- **Decoupling**: Preserves `TB6.sqlite` as the sole contract; `app.py` and `init_db.py` never import migration or Firebird modules.
