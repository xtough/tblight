# Tasks

## 1. Project Configuration and Dev Dependencies

- [x] 1.1 Update `openspec/config.yaml` to remove the read-only architectural constraint and read-only spec rule, updating the project description to reflect write capabilities and the Firebird sunset roadmap; verify `openspec validate write-capabilities` still passes
- [x] 1.2 Create `requirements-dev.txt` referencing `-r requirements.txt` plus `pytest` and `httpx`, and verify `py -m pytest --version` and `py -c "import httpx"` succeed in the active venv

## 2. Migration SQLite Schema Integrity (`migrate_to_sqlite.py`)

- [x] 2.1 Add Firebird metadata helpers in `migrate_to_sqlite.py` to query `PRIMARY KEY` columns (`RDB$RELATION_CONSTRAINTS` + `RDB$INDEX_SEGMENTS`) and column nullability (`RDB$RELATION_FIELDS.RDB$NULL_FLAG`), alongside existing `get_foreign_keys()`; verify DDL generation unit tests in `test_migration_delta.py` emit `INTEGER PRIMARY KEY`, composite `PRIMARY KEY (...)`, and `FOREIGN KEY (...) REFERENCES ... ON DELETE RESTRICT` (no `ON DELETE CASCADE`)
- [x] 2.2 Update `migrate()` in `migrate_to_sqlite.py` to emit the generated PK/FK/NOT NULL DDL while bulk-loading with `PRAGMA foreign_keys = OFF`, then run `PRAGMA foreign_keys = ON` and `PRAGMA foreign_key_check` after all tables commit and abort with non-zero exit if any violation is found; verify with unit tests in `test_migration_delta.py` that valid data passes and orphaned FK rows fail the check
- [x] 2.3 Document the SQLite PK/FK (`ON DELETE RESTRICT`) DDL generation and post-load `PRAGMA foreign_key_check` behavior in `MIGRATION_FIDELITY.md`, and confirm no custom tracking tables or triggers are added to `TB6.sqlite`

## 3. Migration Full-Table Delta Comparison and Conflict Gate (`migrate_to_sqlite.py`)

- [ ] 3.1 Replace the 500-row `_ROW_DIFF_CAP` modified-record check in `compare_sqlite_delta()` with SQLite `ATTACH DATABASE` + SQL `IS NOT` comparison across shared columns so all user tables with identifiable primary keys (including >500-row `GIPFEL`, `WEGE`, `BEGEHUNGEN`, `SEILSCHAFT`) report modified counts and up to 10 sample diffs; verify via `test_migration_delta.py` using >500-row temporary SQLite fixtures including a simulated concurrent Firebird+SQLite ID collision
- [ ] 3.2 Add conflict detection (`has_local_write_conflict(delta)` true when `delta['deleted']` or `delta['modified']` is non-empty) and escalated `prompt_delta_acknowledgment(delta)` in `migrate_to_sqlite.py`: keep `[y/N]` for additive-only deltas, and print a prominent local-write warning requiring explicit `overwrite` (case-insensitive; empty/`stop`/`n`/`y` all abort) when conflicts exist; verify all prompt branches with unit tests in `test_migration_delta.py`
- [ ] 3.3 Update `MIGRATION_FIDELITY.md` to document full-table modified-record diffing and the Stop/Overwrite conflict prompt behavior; verify the documented commands and prompt wording match `migrate_to_sqlite.py`

## 4. Backend Database Configuration, Integrity Guard, and Lookup Endpoints (`app.py`)

- [ ] 4.1 Make the SQLite database path configurable in `app.py` (via `TB_DB_PATH` env var and `app.state.db_path`, defaulting to `TB6.sqlite`) with zero imports from `migrate_to_sqlite.py`, and add a `write_db()` context manager using `PRAGMA foreign_keys = ON`, `PRAGMA busy_timeout = 5000`, and explicit `BEGIN IMMEDIATE` commit/rollback transactions; verify isolation in `test_app_api.py` against a `tmp_path` SQLite fixture
- [ ] 4.2 Add cached startup/per-DB-path SQLite `PRAGMA` constraint verification in `app.py` checking PK and FK presence on `GIPFEL`, `WEGE`, `BEGEHUNGEN`, and `SEILSCHAFT`, returning HTTP `503` on write requests against un-constrained legacy databases while keeping `GET` requests operational; verify both write-`503` and read-`200` behaviors in `test_app_api.py`
- [ ] 4.3 Add read-only lookup endpoints `GET /api/begart`, `GET /api/begstil`, `GET /api/gipfeltypen`, and `GET /api/wegetypen` in `app.py`; verify HTTP `200` and expected ordered payloads in `test_app_api.py`

## 5. Write API Create and Update Endpoints (`app.py`)

- [ ] 5.1 Implement `POST /api/gipfel` (`201`) and `PUT /api/gipfel/{gipfel_id}` (`200`/`404`) with Pydantic validation and FK error handling (`400`/`422`) in `app.py`; verify create, update, missing-ID `404`, invalid-`GEBIET_ID` rejection, and auto-generated `ID` in `test_app_api.py`
- [ ] 5.2 Implement `POST /api/wege` (`201`) and `PUT /api/wege/{weg_id}` (`200`/`404`) with Pydantic validation (name, `GIPFEL_ID`, optional `GRDX`/`GRDXOU`/`GRDXRP`, `TYP`, `QW`, notes) and FK error handling (`400`/`422`) in `app.py`; verify create, update, `404`, and invalid parent/grade FK rejection in `test_app_api.py`
- [ ] 5.3 Implement `POST /api/begehungen` (`201`) and `PUT /api/begehungen/{beg_id}` (`200`/`404`) managing `BEGEHUNGEN` and its `SEILSCHAFT` list atomically in one transaction (validating `YYYY-MM-DD` `DATUM`, generating `BEG_GUID` and `INDATE`/`LASTUPDATE`, replacing `SEILSCHAFT` on update); verify happy paths, invalid date `422`, and full transaction rollback when a `SEILSCHAFT` entry has an invalid `PERSON_ID`/`ART`/`STIL` in `test_app_api.py`

## 6. Safe Two-Step Delete Endpoints (`app.py`)

- [ ] 6.1 Implement FK dependency counting helper and `DELETE /api/begehungen/{beg_id}`, `DELETE /api/wege/{weg_id}`, and `DELETE /api/gipfel/{gipfel_id}` with `force: bool = False`: return `404` when absent, return `409 Conflict` with per-table dependent counts when dependents exist and `force=false`, and delete dependents bottom-up (including `SEILSCHAFT`, `BEGEHUNGEN`, route child tables, and `WEGE.VAR_ZU` references) in one atomic transaction when `force=true` or no dependents exist
- [ ] 6.2 Add comprehensive delete unit tests in `test_app_api.py` covering clean delete with no dependents, `409` warning with accurate counts on `GIPFEL` (with `WEGE`/`BEGEHUNGEN`/`SEILSCHAFT`), `WEG` (with `BEGEHUNGEN`/route tags/`VAR_ZU`), and `BEGEHUNG` (with `SEILSCHAFT`), confirmed `force=true` atomic cascade, and `404` on non-existent IDs

## 7. CI Pull Request Gate and Integration Verification

- [ ] 7.1 Create `.github/workflows/ci.yml` running `pytest` on `pull_request` and `push` to `main` using `requirements-dev.txt` with no Firebird or `TB6.sqlite` dependency; verify workflow YAML syntax and run `py -m pytest` locally so `test_app_api.py`, `test_migration_delta.py`, and `test_fdb_restore.py` all pass
- [ ] 7.2 Re-run `py migrate_to_sqlite.py` against the local Firebird 2.1 database (when available) to confirm `validate_migration_fidelity.py`, `PRAGMA foreign_key_check`, and the new delta conflict gate work end-to-end on real data, and update `CHANGELOG.md` with user-facing changes
