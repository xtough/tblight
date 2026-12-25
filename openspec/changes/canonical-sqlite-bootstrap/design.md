# Design

## Context

See `proposal.md` for motivation and scope.

Inspecting a migrated `TB6.sqlite` shows 109 tables total:
- **40 legacy/staging/temp/cache tables**: `COUNT_GIPFELBEST`, `DB_DATENUPDATELOG`, `DB_INTERNA`, `DB_INTERNA_UPDATELOG`, `DB_URL`, `IMPORT_*` (20 tables), `SPELL_*` (4 tables), `TBO_IMPORTAUSSCHLUSS`, `TMP_*` (7 tables), `TOPGIPFEL_SSZ`, `TTKATALOGGIPFEL`, `V_MINBEG_GIPFEL`.
- **69 runtime tables** with 57 foreign keys (`ON DELETE RESTRICT`) and zero foreign keys pointing into any of the 40 legacy tables.
- **31 static reference/lookup tables** totaling ~754 rows (`A`, `AUSRICHTUNG`, `BEGART`, `BEGSTIL`, `C`, `E`, `GESTEINE`, `GIPFELTYPEN`, `GRADE`, `GRADEUIAA`, `GRDSPRUNG`, `INFO`, `LAGE`, `LAND`, `MONATSNAMEN`, `N`, `ORTSTYPEN`, `PHRASEN`, `Q`, `QUELLEN`, `S`, `SI`, `SKALEN`, `STATUS`, `TAGS`, `VERSUCH`, `V_TAGTYP`, `WEGETYPEN`, `WERTUNGHEINI`, `WERTUNGKKF`, `ZIELTYPEN`). All BLOB columns (`SYMBOL`, `G_SYMBOL`, `W_SYMBOL`, `K_SYMBOL`, `SYMBOL_G`, `SYMBOL_W`) across all 31 tables are `NULL` in migrated databases, so the entire reference seed is pure UTF-8 SQL text.
- In `TAGS`, rows with `ID < 1000` (19 rows) are TB6's built-in system tags, while rows with `ID >= 1000` (e.g., `1003`/`1004` in migrated personal databases) are user-created tags.

In `app.py`, `db()` currently calls `sqlite3.connect(get_db_path())` without `mode=ro` or an existence check, which causes SQLite to silently create a 0-byte file on disk if `TB6.sqlite` is absent and fail with `sqlite3.OperationalError: no such table`. `main()` checks for a missing frontend build (`frontend_build_problem`) but performs no check for a missing database file.

## Goals / Non-Goals

**Goals:**
- Provide a Firebird-free, deterministic, single-command bootstrap (`py init_db.py`) producing a `TB6.sqlite` that is 100% schema- and index-compatible with `app.py` and future backup/restore (#43) and catalog import/export (#44) tooling.
- Keep `schema/schema.sql` and `schema/seed_reference.sql` plain, readable, diffable SQL files in git with zero binary blobs and zero personal/private data.
- Preserve strict decoupling: `TB6.sqlite` remains the sole contract; neither `app.py` nor `init_db.py` imports `migrate_to_sqlite.py` or requires Firebird 2.1.
- Eliminate the 0-byte file creation footgun in `app.py` while keeping `app.py` error messages clear for fresh users.

**Non-Goals:**
- Restructuring `README.md`/`SETUP.md` vs. `MIGRATION.md` (tracked in #42).
- Adding UI or API write endpoints for `LAND`/`REGIONEN`/`GEBIETE`/`GIPFELGRUPPEN` (#23) or UI user management (#34).
- Adding SQLite backup/restore (#43) or catalog package import/export (#44).
- Changing `migrate_to_sqlite.py` or `validate_migration_fidelity.py` behavior (Firebird migration fidelity gate remains untouched).

## Decisions

### 1. Committed plain SQL files (`schema/schema.sql` + `schema/seed_reference.sql`) over Python-embedded DDL or a committed binary `.sqlite` template

- **Choice**: Commit two deterministic UTF-8 SQL files under `schema/`:
  - `schema/schema.sql`: `CREATE TABLE` statements for all 69 runtime tables (in topological/dependency-safe order, matching the exact column names, SQLite types, `PRIMARY KEY`, `NOT NULL`, literal `DEFAULT`, and `FOREIGN KEY ... ON DELETE RESTRICT` clauses emitted by `migrate_to_sqlite.py`), followed by the exact secondary `CREATE INDEX` statements matching `sqlite-secondary-indexes` (#26).
  - `schema/seed_reference.sql`: `INSERT` statements for the 31 static reference/lookup tables in FK-safe order (`ZIELTYPEN` and `TAGS` parent rows before `TAGS` child rows and `V_TAGTYP`), omitting user-created `TAGS` (`ID >= 1000`) and their `V_TAGTYP` links.
- **Why**: Plain SQL is human-readable, diffable in code review, version-controlled cleanly without binary bloat, and directly executable via `sqlite3.Connection.executescript()` with zero third-party dependencies.
- **Alternatives considered**:
  - *Committed empty `TB6.sqlite` binary template*: rejected because binary files are opaque in git diffs, violate the repo's no-generated-binaries discipline, and make schema edits error-prone.
  - *Generating schema dynamically from Python dicts / ORM models*: unnecessary abstraction (KISS) when the schema is already established by TB6 compatibility.

### 2. Include all 69 runtime tables (excluding the 40 legacy/staging/temp/cache tables)

- **Choice**: Include all 69 non-legacy TB6 runtime tables — not just the ~20 tables `app.py` currently queries — while excluding the 40 `IMPORT_*`, `TMP_*`, `SPELL_*`, `DB_INTERNA*`, `DB_DATENUPDATELOG`, `DB_URL`, `TBO_*`, `TTKATALOGGIPFEL`, `TOPGIPFEL_SSZ`, `COUNT_GIPFELBEST`, and `V_MINBEG_GIPFEL` tables.
- **Why**: Upcoming features already on the backlog use additional TB6 runtime tables (`MSL` / `SL` #31, `FKEY` / `QUELLEN` #37/#46/#47, `TAGS` / `VTAG` #8, `VE`/`VI`/`VL` #30, `KOORDINATEN` #6, `TAGESNOTIZ`, etc.). Including all 69 runtime tables now avoids schema migrations later (respecting the no-migration-code rule during `< 1.0.0` development) while dropping the 40 dead TB5/Firebird-report staging tables.
- **Alternative considered**: *Minimal 20-table subset matching today's `test_app_api.py` `CONSTRAINED_SCHEMA`*: rejected because it would force repeated schema additions as #6, #8, #30, #31, #38, #44–#47 land, and break parity between migrated and bootstrapped databases.

### 3. Secondary index parity via `schema/schema.sql` + automated parity test

- **Choice**: Emit the exact deterministic secondary indexes (`SQLITE_EXTRA_INDEXES` + FK single-column indexes not covered by single-column PKs or composite leftmost prefixes) directly in `schema/schema.sql`, and verify parity in `test_init_db.py` by asserting that `init_db.py`'s output contains every index produced by `build_secondary_index_sqls()` for the runtime tables plus populated `sqlite_stat1` after `ANALYZE`.
- **Why**: Keeps `init_db.py` completely decoupled from `migrate_to_sqlite.py` at runtime (no cross-module import between bootstrap and migration) while tests catch any index drift automatically.

### 4. Atomic creation and overwrite guard in `init_db.py`

- **Choice**:
  - CLI interface:
    - `--db <path>` (default: `TB_DB_PATH` env var if set, else `<repo>/TB6.sqlite`)
    - `--force` (allow overwriting an existing target file; default is refuse with non-zero exit)
    - `--owner-first-name`, `--owner-last-name`, `--owner-nickname` (optional; if any owner flag is given, both first and last name must be non-empty after stripping, otherwise exit non-zero before touching disk)
  - Execution flow:
    1. Validate arguments and target overwrite guard (`--force`) before creating any files.
    2. Create a temporary SQLite file in the target's parent directory (same filesystem so `os.replace()` is atomic).
    3. Execute `schema/schema.sql`, then `schema/seed_reference.sql` inside a transaction with `PRAGMA foreign_keys = ON`.
    4. If owner flags were supplied, insert `PERSONEN` (`ID = 1`, `PERS_GUID = uuid4()`, `VORNAME`, `NAME`, `SPITZNAME`, `X = 'F'`) and `NUTZER` (`ID = 1`, `PERSON = 1`, `AVATAR = 'F'`).
    5. Run `PRAGMA foreign_key_check` (fail and clean up temp file on any violation), `ANALYZE`, and close connection.
    6. Atomically promote via `os.replace(tmp_path, target_path)`. On any error, unlink `tmp_path` so no partial DB is left behind.
- **Why**: Atomic staging + `os.replace()` prevents partial/corrupted databases on error or interruption and mirrors the safe-promotion pattern used elsewhere in the repository.

### 5. Read-only missing-DB guard and startup preflight in `app.py`

- **Choice**:
  - Add a small helper `database_missing_problem(db_path: Path) -> Optional[str]` mirroring `frontend_build_problem(dist: Path)`: checks `db_path.is_file()` and returns an actionable message naming the missing path and pointing to `py init_db.py` (alongside backup restore and Firebird migration).
  - In `db()`: check `database_missing_problem(target)` first — if missing, raise `HTTPException(status_code=503, detail=problem)` without opening SQLite. When present, open via URI `f"{target.resolve().as_uri()}?mode=ro"` (`uri=True`) + `PRAGMA query_only = ON`, making it impossible for read requests to create a 0-byte file.
  - In `ensure_writable_schema()`: update the missing-DB error detail to reference `py init_db.py` as well as restore/migration (instead of telling every user to run `py migrate_to_sqlite.py`).
  - In `main()`: run `database_missing_problem(get_db_path())` before `uvicorn.run(...)` (for both default and `--api-only` modes); if missing, print the error to `stderr` and return `1`.
- **Alternative considered**: *Auto-initializing an empty DB on `app.py` startup*: rejected because a typo in `TB_DB_PATH` would silently create a brand-new empty DB and confuse users into thinking their logbook disappeared. Explicit `py init_db.py` is safer and clearer.

## Risks / Trade-offs

- **Risk**: Schema drift between `schema/schema.sql` and `migrate_to_sqlite.py` (especially secondary indexes). → **Mitigation**: `test_init_db.py` validates that every runtime table's PK/FK/index structure matches `build_secondary_index_sqls()`, passes `app.inspect_schema_integrity()`, and passes live FastAPI read/write smoke tests.
- **Risk**: Encoding issues on Windows when loading German umlauts in `schema/seed_reference.sql` (`Sächsische Schweiz`, `Österreich`, `Schrägriss`, etc.). → **Mitigation**: Always read `schema/*.sql` with explicit `encoding="utf-8"` in `init_db.py` and verify non-ASCII seed values in unit tests.
- **Risk**: Personal/user data accidentally included when extracting `schema/seed_reference.sql` from a migrated `TB6.sqlite`. → **Mitigation**: Explicitly restrict seed extraction to the 31 static lookup tables, filter `TAGS` to built-in rows (`ID < 1000`, filtering `V_TAGTYP` accordingly), and assert in `test_init_db.py` that all personal/catalog tables have 0 rows and no personal names exist.
- **Risk**: `sqlite3` URI mode (`?mode=ro`) on Windows paths with spaces or special characters (`#`, `?`). → **Mitigation**: `Path.resolve().as_uri()` (already used in `inspect_schema_integrity()` on line 58 of `app.py`) properly percent-encodes spaces and special characters on Windows/macOS/Linux; cover paths with spaces in unit tests.
