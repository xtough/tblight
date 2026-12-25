# Proposal

## Why

`TB6.sqlite` currently has zero explicit secondary indexes: unlike Firebird 2.1 (which automatically creates indexes for every `FOREIGN KEY` constraint and defines secondary lookup indexes), SQLite does not index foreign-key columns automatically. As a result, core read endpoints (`/api/begehungen`, `/api/wege`, `/api/wege/tree`, `/api/laender/{id}`, `/api/personen`, `/api/stats`) and `ON DELETE RESTRICT` integrity checks perform repeated full table scans across `WEGE` (16,261 rows), `GIPFEL` (4,710 rows), `BEGEHUNGEN` (3,279 rows), `SEILSCHAFT` (5,479 rows), and tag join tables (`VC`, `VS`, `VA`, `VN`), causing multi-hundred-millisecond responses (e.g., ~570 ms for `/api/begehungen`, ~136 ms for `/api/wege`) and leaving query plans fragile against future query changes (issue #26).

## What Changes

- Update `migrate_to_sqlite.py` to emit SQLite secondary indexes after bulk table load and FK verification:
  - Automatically create a secondary index for every migrated Firebird `FOREIGN KEY` column (matching Firebird's built-in FK indexing behavior) unless that column is already the leftmost column of a declared composite/covering index or single-column primary key.
  - Create targeted SQLite query-path and covering indexes for hot non-FK filters and subqueries:
    - `WEGE(GRDX)` for grade range filtering and ordering
    - `BEGEHUNGEN(DATUM)` for chronological sorting, date bounds, and delta-gate date anomaly checks
    - `SEILSCHAFT(PERSON_ID, VERSUCH, BEGEHUNG_ID)` covering owner ascent/attempt filters, `only_mine`, `/api/personen`, and `/api/stats` (superseding a standalone `SEILSCHAFT(PERSON_ID)` FK index)
    - `VC(WEG_ID, C)`, `VS(WEG_ID, S)`, `VA(WEG_ID, A)`, `VN(WEG_ID, N)` covering tag-join lookups (superseding standalone `(WEG_ID)` FK indexes on those four tables)
  - Run `ANALYZE` once after creating all secondary indexes so SQLite populates `sqlite_stat1` for accurate query planning.
- Keep `app.py`, `validate_migration_fidelity.py`, and `compare_sqlite_delta` decoupled and unchanged in contract (verify compatibility with both validation and delta comparison, where `sqlite_*` system tables are already excluded).
- Update unit tests in `test_migration_delta.py` to verify secondary index creation, deduplication of covered FK prefixes, `ANALYZE` / `sqlite_stat1` generation, preservation of zero extra user tables or triggers, and compatibility with `compare_sqlite_delta`.
- Update `MIGRATION_FIDELITY.md` to document secondary index creation and `ANALYZE` in step 1 of the migration gate, and benchmark `EXPLAIN QUERY PLAN` / latency before and after on `TB6.sqlite`.

## Capabilities

### New Capabilities
- `sqlite-secondary-indexes`: Emits SQLite secondary indexes (automatic FK indexes plus targeted query-path and covering indexes) and runs `ANALYZE` during Firebird-to-SQLite migration while preserving compatibility with fidelity validation and the delta gate.

### Modified Capabilities
<!-- No existing capability requirements are changing. -->

## Impact

- **Migration (`migrate_to_sqlite.py`)**: Adds post-load index creation helper(s), runs `ANALYZE` before WAL checkpoint/close, with zero extra Firebird `isql` queries (reuses existing `fks_by_table` metadata).
- **Database contract (`TB6.sqlite`)**: Adds ~59 secondary indexes and SQLite's internal `sqlite_stat1` table (~1.6 MB disk overhead, 6.94 MB → 8.51 MB on the current dataset). No extra user tables, views, or triggers.
- **Backend (`app.py`)**: No code changes required; existing read and write queries automatically benefit from index and covering-index seeks.
- **Validation & Delta Gate (`validate_migration_fidelity.py`, `compare_sqlite_delta`)**: No breaking changes; both already filter `name NOT LIKE 'sqlite_%'` and compare user table data rather than performance indexes.
- **Tests & Docs**: `test_migration_delta.py` (adjust existing `sqlite_master` table assertion to exclude `sqlite_*` internal tables and add dedicated index/ANALYZE/delta tests), `MIGRATION_FIDELITY.md`, `CHANGELOG.md`, and `.github/development-journal.md`.
