# Tasks

## 1. Canonical Runtime SQLite Schema & Reference Seed

- [ ] 1.1 Generate and commit `schema/schema.sql` containing the 69 runtime tables (PK, FK `ON DELETE RESTRICT`, `NOT NULL`, literal `DEFAULT`s, excluding the 40 legacy/staging/temp/cache tables) and all deterministic secondary indexes matching `sqlite-secondary-indexes` (#26); verify `sqlite3.connect(':memory:').executescript(...)` loads cleanly with `PRAGMA foreign_keys = ON`.
- [ ] 1.2 Generate and commit `schema/seed_reference.sql` in UTF-8 containing the 31 static reference/lookup tables in FK-safe order (omitting user-created `TAGS` with `ID >= 1000` and their `V_TAGTYP` links, zero BLOBs, zero personal/catalog rows); verify applying `schema/schema.sql` + `schema/seed_reference.sql` to an in-memory SQLite DB passes `PRAGMA foreign_key_check` with 0 violations and preserves non-ASCII German strings.

## 2. Empty-Database Bootstrap CLI (`init_db.py`)

- [ ] 2.1 Implement standalone `init_db.py` (zero Firebird/migration imports) supporting `--db`, `--force`, `--owner-first-name`, `--owner-last-name`, and `--owner-nickname`, writing atomically via a same-directory temp file + `os.replace()`, enforcing `PRAGMA foreign_keys = ON`, verifying `PRAGMA foreign_key_check`, and running `ANALYZE`; verify running `py init_db.py --db <temp>` succeeds and exits 0.
- [ ] 2.2 Add comprehensive unit and integration tests in `test_init_db.py` covering fresh DB creation, absence of all 40 legacy tables, populated 31 lookup tables (including UTF-8 umlauts), empty personal/catalog tables, secondary-index parity against `migrate_to_sqlite.build_secondary_index_sqls()`, `sqlite_stat1` presence, owner creation + incomplete-owner validation, overwrite protection vs. `--force`, paths with spaces, and `app.py` read/write interoperability (`GET /api/grade`, `/api/begart`, `/api/begstil`, `/api/gipfeltypen`, `/api/wegetypen`, `/api/owner`, `/api/stats`, and `POST /api/gipfel`); verify `py -m pytest test_init_db.py -v` passes.

## 3. Safe Missing-Database Handling in `app.py`

- [ ] 3.1 Update `app.py` to add `database_missing_problem(db_path)`, open read connections via read-only URI (`?mode=ro`) after checking existence so missing files return HTTP 503 without creating a 0-byte DB, update `ensure_writable_schema()` missing-DB wording to point to `py init_db.py` (plus restore/migration), and add a startup check in `main()` that prints the error to stderr and returns exit code 1 when the DB file is absent; verify `py app.py` against a non-existent `TB_DB_PATH` exits non-zero without creating a file.
- [ ] 3.2 Add unit tests in `test_app_api.py` covering `GET` and `POST` requests against a non-existent DB path (HTTP 503 with `init_db.py` guidance, target file still absent on disk), read requests against a path containing spaces, and `app.main()` returning non-zero without creating a file when the DB is missing; verify `py -m pytest test_app_api.py -v` passes.

## 4. Verification & Changelog

- [ ] 4.1 Run the full backend test suite (`py -m pytest -v`) and verify zero regressions across all existing and new tests.
- [ ] 4.2 Update `CHANGELOG.md` under `[Unreleased]` with a concise user-facing entry for Firebird-free empty-database initialization (`init_db.py`) and safe missing-DB handling in `app.py`; verify formatting matches Keep a Changelog.

## Workflow follow-up

- Archive the change with `/opsx:archive` after implementation and review are complete.
