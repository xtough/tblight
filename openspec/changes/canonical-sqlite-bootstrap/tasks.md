# Tasks

## 1. Canonical 47-Table Runtime SQLite Schema & Reference Seed

- [x] 1.1 Generate and commit `schema/schema.sql` containing the 47 canonical runtime tables (PK, FK `ON DELETE RESTRICT`, `NOT NULL`, literal `DEFAULT`s, excluding all 62 legacy/staging/temp/cache and TB6-desktop-only tables) and all deterministic secondary indexes matching `sqlite-secondary-indexes` (#26); verify loading `schema/schema.sql` into an in-memory SQLite DB with `PRAGMA foreign_keys = ON` succeeds with 0 errors and all 47 tables have PKs and 38 FKs.
- [x] 1.2 Generate and commit `schema/seed_reference.sql` in UTF-8 containing the 27 static reference/lookup tables (~700 rows) in FK-safe order (omitting user-created `TAGS` with `ID >= 1000` and their `V_TAGTYP` links, zero BLOBs, zero personal/catalog rows); verify loading `schema/schema.sql` + `schema/seed_reference.sql` into an in-memory SQLite DB passes `PRAGMA foreign_key_check` with 0 violations and preserves German umlauts.

## 2. Empty-Database Bootstrap CLI (`init_db.py`)

- [x] 2.1 Implement standalone `init_db.py` (zero Firebird/migration imports) with `--help`, `--db`, `--force`, `--owner-first-name`, `--owner-last-name`, and `--owner-nickname`, writing atomically via a same-directory temp file + `os.replace()`, enforcing `PRAGMA foreign_keys = ON`, verifying `PRAGMA foreign_key_check`, and running `ANALYZE`; verify `py init_db.py --help` exits 0 and `py init_db.py --db <temp>` creates a valid database.
- [x] 2.2 Add unit and integration tests for `init_db.py` in `test_init_db.py` covering `--help`, fresh DB creation, exact 47-table canonical set and absence of all 62 non-canonical tables, 27 populated lookup tables (including UTF-8 umlauts), empty personal/catalog tables, secondary-index parity against `migrate_to_sqlite.build_secondary_index_sqls()`, `sqlite_stat1` presence, owner creation + incomplete-owner rejection, overwrite protection vs. `--force`, paths with spaces, and `app.py` read/write interoperability (`GET /api/grade`, `/api/begart`, `/api/begstil`, `/api/gipfeltypen`, `/api/wegetypen`, `/api/owner`, `/api/stats`, `POST /api/gipfel`); verify `py -m pytest test_init_db.py -v` passes.

## 3. Standalone Canonical Cleanup CLI (`clean_db.py`)

- [x] 3.1 Implement standalone `clean_db.py` (zero Firebird/migration imports) reading the 47 canonical table names from `schema/schema.sql`, supporting `--help`, `--db`, mutually exclusive `--dry-run` / `--output <dst>` / `--in-place`, and `--force`, copying safely via `sqlite3.Connection.backup()` to a temp file, dropping non-canonical tables, verifying `PRAGMA foreign_key_check` and `PRAGMA integrity_check`, running `VACUUM` + `ANALYZE`, saving `<path>.previous` for `--in-place`, and promoting atomically via `os.replace()`; verify `py clean_db.py --help` exits 0 and `--dry-run` reports non-canonical tables without modifying the source DB.
- [x] 3.2 Add unit tests for `clean_db.py` in `test_init_db.py` covering `--help`, `--dry-run` (lists non-canonical tables and row counts, leaves source unchanged), `--output` (preserves source, preserves all canonical rows, removes non-canonical tables, passes integrity/FK checks, refuses overwrite without `--force`), and `--in-place` (writes `.previous` backup and atomically replaces source); verify `py -m pytest test_init_db.py -v` passes.

## 4. Safe Missing-Database Handling & CLI Help in `app.py`

- [ ] 4.1 Update `app.py` to add `database_missing_problem(db_path)`, open read connections via read-only URI (`?mode=ro`) after checking existence so missing files return HTTP 503 without creating a 0-byte DB, update `ensure_writable_schema()` missing-DB wording to point to `py init_db.py` (plus restore/migration), add a startup preflight check in `main()` that prints the error to stderr and exits 1 when the DB file is absent, and enrich `main()`'s `--help` output to document `TB_DB_PATH` and options; verify `py app.py --help` exits 0 and `py app.py` against a non-existent `TB_DB_PATH` exits non-zero without creating a file.
- [ ] 4.2 Add unit tests in `test_app_api.py` covering `app.py --help`, `GET` and `POST` requests against a non-existent DB path (HTTP 503 with `init_db.py` guidance, no file created on disk), read requests against a path containing spaces, and `app.main()` returning non-zero without creating a file when the DB is missing; verify `py -m pytest test_app_api.py -v` passes.

## 5. Documentation, Journal & Full-Suite Verification

- [ ] 5.1 Record the design rationale in `.github/development-journal.md` (47-table canonical schema boundary including verified `WEGE_VERSIONEN`/`KARTEN`/`KOORDINATEN` findings, standalone `clean_db.py` preserving the Firebird fidelity gate, `--help` CLI contract, and `TB_DB_PATH` non-destructive testing); verify diff is concise and accurate.
- [ ] 5.2 Update user-facing documentation in `README.md` and `SETUP.md` covering `py init_db.py`, `py clean_db.py`, `TB_DB_PATH`, `--help`, and safe missing-DB behavior, and create `DEVELOPMENT.md` (linked from `README.md` and `SETUP.md`) documenting non-destructive testing of fresh/cleaned canonical SQLite databases via `TB_DB_PATH` alongside existing `TB6.sqlite`, test/lint commands, and schema maintenance; verify documented commands match actual CLI flags.
- [ ] 5.3 Update `CHANGELOG.md` under `[Unreleased]` with concise user-facing entries for `init_db.py`, `clean_db.py`, and safe missing-DB handling in `app.py`, and run the full test suite (`py -m pytest -v`) verifying zero regressions.

## Workflow follow-up

- Archive the change with `/opsx:archive` after implementation and review are complete.
