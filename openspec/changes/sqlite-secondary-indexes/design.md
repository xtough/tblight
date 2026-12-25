# Design

## Context

See `proposal.md` for motivation and observed latency impact.

In the current migration pipeline (`migrate_to_sqlite.py`), `migrate()` already queries Firebird 2.1 metadata once upfront (`get_primary_keys()`, `get_foreign_keys()`, `get_not_null_columns()`, `get_column_defaults()`), emits `CREATE TABLE` DDL with `PRIMARY KEY`, `FOREIGN KEY ... ON DELETE RESTRICT`, `NOT NULL`, and safe literal `DEFAULT`s, bulk-inserts all rows with `PRAGMA foreign_keys=OFF`, verifies `PRAGMA foreign_key_check`, and checkpoints WAL back to `journal_mode=DELETE`.

Inspection of `TB6DATENBANK.FDB` (`RDB$INDICES` + `RDB$INDEX_SEGMENTS`) shows why Firebird had fast lookups while `TB6.sqlite` did not:
- Firebird automatically creates an index for every `FOREIGN KEY` constraint (`RDB$FOREIGN*`, `FK_*`) — 57 FKs across user tables. SQLite does not auto-index foreign-key columns.
- Firebird also defines ~100 explicit secondary and `UNIQUE` indexes, including many on legacy/import/temp tables (`IMPORT_TB5_*`, `SPELL_*`, `LESEZEICHEN`, `KOMMENTARE`, `TTKATALOGGIPFEL`), redundant duplicates of FK indexes (e.g., `WEGE_IDX_GIPFEL` duplicating `RDB$FOREIGN44`), and `UNIQUE` indexes on text columns (`WEGE_IDX_GIPFELWEG`, `GIPFEL_IDX_GEBGIPFEL`, `PERSONEN_IDX1`).
- Firebird does **not** define SQLite's needed covering index `SEILSCHAFT(PERSON_ID, VERSUCH, BEGEHUNG_ID)` (only separate single-column indexes on `PERSON_ID` and `VERSUCH`).

Constraints:
- `TB6.sqlite` remains the sole contract between migration and `app.py`; no index creation or schema migration logic belongs in `app.py`.
- `validate_migration_fidelity.py` and `compare_sqlite_delta` already exclude `sqlite_*` tables (`AND name NOT LIKE 'sqlite_%'`) and compare user table data rather than indexes.

## Goals / Non-Goals

**Goals:**
- Eliminate full table scans on all FK joins, correlated subqueries, owner ascent filters, tag lookups, grade/date filters, and `ON DELETE RESTRICT` parent-delete checks in `TB6.sqlite`.
- Reuse Firebird FK metadata already loaded by `migrate_to_sqlite.py` (zero additional Firebird `isql` calls).
- Populate `sqlite_stat1` via `ANALYZE` after bulk load and index creation so SQLite's query planner selects optimal join and covering-index plans.
- Keep index creation deterministic, deduplicated, unit-testable without Firebird, and fast during migration.

**Non-Goals:**
- Mirroring all Firebird `RDB$INDICES` (legacy/import/spell tables, unused columns, or Firebird `UNIQUE` constraints).
- Adding schema-migration or on-startup `CREATE INDEX` logic to `app.py` (development version < 1.0.0; `TB6.sqlite` is rebuilt via `migrate_to_sqlite.py`).
- Rewriting SQL queries in `app.py` (e.g., changing `strftime('%Y', b.DATUM) = ?` to a range predicate is outside this change; if needed for #4 temporal drill-down, it can be addressed there while `BEGEHUNGEN(DATUM)` is already in place).
- Requiring secondary indexes in `app.py`'s `inspect_schema_integrity()` write-safety gate (indexes are a performance optimization, not a relational integrity requirement).

## Decisions

### Decision 1: Auto-index all migrated Firebird FKs + declarative SQLite query-path/covering list

**Choice:** Build secondary indexes in two ordered layers inside `migrate_to_sqlite.py`:
1. **Declarative SQLite query-path and covering indexes** (`SQLITE_EXTRA_INDEXES`), applied whenever the target table and all listed columns exist in the migrated schema:
   - `WEGE(GRDX)`
   - `BEGEHUNGEN(DATUM)`
   - `SEILSCHAFT(PERSON_ID, VERSUCH, BEGEHUNG_ID)` (covering `owner_ascent_filter`, `owner_attempt_filter`, `only_mine`, `/api/personen`, `/api/stats`)
   - `VC(WEG_ID, C)`, `VS(WEG_ID, S)`, `VA(WEG_ID, A)`, `VN(WEG_ID, N)` (covering `GROUP_CONCAT` and route-detail tag queries)
2. **Automatic FK indexes** derived from `fks_by_table` (already fetched by `get_foreign_keys()`), emitting a single-column index on `(col)` for every migrated FK unless `(table, col)` is already covered as:
   - the sole column of that table's primary key (`len(pk_cols) == 1 and pk_cols[0] == col`), or
   - the leftmost column of an index already emitted in layer 1 (or an earlier FK on the same column).

**Rationale:**
- Directly bridges the Firebird-vs-SQLite semantic gap (Firebird indexes every FK automatically; SQLite does not) with zero extra `isql` queries and zero manual maintenance for FK columns.
- Automatically speeds up `ON DELETE RESTRICT` parent-delete checks across `WEGE.VAR_ZU` and all 10 `WEG_CHILD_TABLES` (`VC`, `VS`, `VA`, `VN`, `VE`, `VI`, `VL`, `MSL`, `WEGE_VERSIONEN`, `ZETTELWEGE`) as well as future feature queries (#29 `GIPFEL.TYP`, #30 `VE`/`VI`/`VL`, #31 `MSL`, #33 `PERSONEN`).
- Replacing single-column FK indexes with covering indexes on `SEILSCHAFT` and `VC`/`VS`/`VA`/`VN` yields the exact same total index count (59 indexes) while upgrading those hot paths to `USING COVERING INDEX` seeks (no table B-tree lookup).

**Alternatives considered:**
- *Mirror all Firebird `RDB$INDICES`*: Rejected. Imports ~100 unnecessary indexes on `IMPORT_TB5_*`, `SPELL_*`, `TMP_*`, `LESEZEICHEN`, and dead columns; copies Firebird's own redundant duplicates; introduces collation-sensitive `UNIQUE` constraints not covered by `write-api`; still misses SQLite's `SEILSCHAFT(PERSON_ID, VERSUCH, BEGEHUNG_ID)` covering index.
- *Hardcoded curated list of only the 15 indexes in issue #26*: Rejected. Saves only ~0.78 MB on disk (+11.4% vs +22.6% on a 6.94 MB file) while leaving `WEGE(VAR_ZU)`, `VE/VI/VL/MSL/WEGE_VERSIONEN/ZETTELWEGE(WEG_ID)`, and other FKs unindexed for `ON DELETE RESTRICT` checks and upcoming features.

### Decision 2: Deterministic index naming (`idx_<TABLE>_<COL1>[_<COL2>...]`)

**Choice:** Name every emitted secondary index `idx_{table}_{'_'.join(cols)}` (quoted in DDL as `CREATE INDEX "idx_..." ON "<table>" ("<col1>", ...)`), ordered deterministically (sorted by table name, declarative extra indexes first, then FKs sorted by column name).

**Rationale:**
- Human-readable in `EXPLAIN QUERY PLAN` output (e.g., `SEARCH SEILSCHAFT USING COVERING INDEX idx_SEILSCHAFT_PERSON_ID_VERSUCH_BEGEHUNG_ID`).
- Zero collision risk within a table because duplicate `(table, cols)` and redundant leftmost-prefix FK columns are skipped.
- Pure helper `build_secondary_index_sqls(tables_columns, pks_by_table, fks_by_table, extra_indexes=SQLITE_EXTRA_INDEXES)` is completely decoupled from Firebird `isql` and trivial to unit test.

### Decision 3: Create indexes post-load, then run `ANALYZE` before WAL checkpoint

**Choice:** In `migrate(sqlite_db)`:
1. Bulk-load all tables with `PRAGMA foreign_keys=OFF` (existing flow, fast sequential inserts without per-row B-tree maintenance).
2. Run `verify_sqlite_foreign_keys(sq)` to fail fast on any relational integrity violation before building indexes (`PRAGMA foreign_key_check` looks up parent primary keys, which are already `INTEGER PRIMARY KEY` rowids).
3. Execute all `CREATE INDEX` statements, `sq.commit()`.
4. Execute `ANALYZE`, `sq.commit()`.
5. Checkpoint WAL and switch back to `PRAGMA journal_mode=DELETE`.

**Rationale:**
- Building secondary B-trees after bulk load avoids O(N log N) incremental index maintenance during inserts and produces compact, well-balanced index pages.
- Running `ANALYZE` after all indexes exist populates `sqlite_stat1` with accurate table and index cardinality statistics, which SQLite persists in the database file.

### Observed Benchmark Evidence (read-only in-memory copy of live `TB6.sqlite`)

| Query path | Before (no secondary indexes) | After (59 indexes + `ANALYZE`) | Speedup / Plan change |
|---|---|---|---|
| `/api/begehungen` page 1 | 572.1 ms (3 SCANs) | 11.1 ms (0 SCANs) | **51x faster**, covering index on `SEILSCHAFT` + FK index |
| `/api/laender/1` regionen subquery | 23.3 ms (3 SCANs) | 0.04 ms (0 SCANs) | **580x faster**, FK seeks on `REGIONEN`/`GEBIETE`/`GIPFEL`/`WEGE` |
| `/api/personen` | 19.9 ms (3 SCANs) | 1.4 ms (1 SCAN on 93-row `PERSONEN`) | **14x faster**, covering index on `SEILSCHAFT` |
| `/api/wege` page 1 | 135.9 ms (4 SCANs) | 44.3 ms (1 unavoidable `SCAN w`) | **3.1x faster**, covering indexes on `BEGEHUNGEN`, `SEILSCHAFT`, `VC`, `VS` |
| `/api/wege?only_mine=true` | 73.0 ms (4 SCANs) | 22.3 ms (0 SCANs) | **3.3x faster**, zero table scans |
| `/api/wege` grade filter (`10..15`) | full `SCAN w` | 2.1 ms (`SEARCH w USING INDEX idx_WEGE_GRDX`) | Index range scan |
| File size (`TB6.sqlite`) | 6,938,624 bytes | 8,507,392 bytes | +1.57 MB (+22.6%) |

## Risks / Trade-offs

- **`sqlite_stat1` appears in `sqlite_master` (`type='table'`)** → Any query checking `SELECT name FROM sqlite_master WHERE type='table'` without `AND name NOT LIKE 'sqlite_%'` will now see `sqlite_stat1`. Verified via repo-wide grep: `validate_migration_fidelity.py`, `migrate_to_sqlite.py` (`compare_sqlite_delta`), and `app.py` (`_existing_tables`) already exclude `sqlite_%`. Only one unit test (`test_migration_delta.py:129`) lacks that filter and must be updated to filter `name NOT LIKE 'sqlite_%'` while explicitly asserting `sqlite_stat1` is present.
- **Slightly larger `TB6.sqlite` file (+1.57 MB / +22.6%) and minor write overhead** → Negligible on a ~8.5 MB local SQLite file with low-frequency manual climbing log writes; outweighed by 3x–580x read speedups and indexed `ON DELETE RESTRICT` checks.
- **Stale `sqlite_stat1` after heavy local SQLite writes** → For a personal climbing logbook adding tens to hundreds of ascents per year, initial cardinality distributions remain accurate for years; re-running `ANALYZE` or `PRAGMA optimize` can be added later if ever needed.
- **Existing local `TB6.sqlite` without indexes** → Users obtain the new indexes the next time they run `py migrate_to_sqlite.py`. Existing unindexed databases remain 100% compatible with `app.py` and `compare_sqlite_delta`.

## Migration Plan

1. Implement `SQLITE_EXTRA_INDEXES`, `build_secondary_index_sqls()`, and `create_secondary_indexes()` + `ANALYZE` in `migrate_to_sqlite.py`.
2. Update `test_migration_delta.py` and run full backend (`pytest`) test suite.
3. Run `py migrate_to_sqlite.py` against local `TB6DATENBANK.FDB` (when available) to verify fidelity validation (`validate_migration_fidelity.py`), delta-gate compatibility (`compare_sqlite_delta` reports zero row diffs when data is unchanged), and live `EXPLAIN QUERY PLAN` / endpoint latency improvements.
4. Update `MIGRATION_FIDELITY.md`, `CHANGELOG.md`, and `.github/development-journal.md`.
5. Rollback: if ever needed, revert `migrate_to_sqlite.py` and restore `TB6.sqlite.previous` (automatically preserved by `promote_candidate()`).
