# Design

## Context

See `proposal.md` — Why.

Currently:
- `migrate_to_sqlite.py` creates all 109 SQLite tables with bare column types (`CREATE TABLE "GIPFEL" ("ID" INTEGER, ...)`) — zero `PRIMARY KEY`, `FOREIGN KEY`, `NOT NULL`, or `INDEX` constraints. However, all 57 foreign keys in `ER_diagram.md` already have 0 orphans and 0 duplicate parent keys in the live `TB6.sqlite`.
- `app.py` opens `TB6.sqlite` with `PRAGMA query_only = ON` and exposes read-only endpoints only. Its database path is a module-level constant (`DB = Path(__file__).parent / "TB6.sqlite"`).
- `compare_sqlite_delta()` in `migrate_to_sqlite.py` skips modified-record checks for tables over `_ROW_DIFF_CAP = 500` rows. Every writable core table exceeds 500 rows (`GIPFEL` 4,710; `WEGE` 16,261; `BEGEHUNGEN` 3,279; `SEILSCHAFT` 5,479).
- `validate_migration_fidelity.py` validates Firebird 2.1 (`isql`) against `TB6.sqlite.candidate` and is strictly scoped to Firebird-to-SQLite fidelity (unchanged by this design).
- No `.github/workflows/` CI workflow exists yet, and `requirements.txt` contains runtime dependencies only.

## Goals / Non-Goals

**Goals:**
- Enforce relational consistency at the SQLite database layer (`PRIMARY KEY`, `FOREIGN KEY ... ON DELETE RESTRICT`, `NOT NULL`) so consistency holds independently of which backend writes to `TB6.sqlite`.
- Keep the backend (`app.py`) and migration pipeline (`migrate_to_sqlite.py`) completely decoupled, sharing only `TB6.sqlite` as the contract.
- Provide transactional CRUD endpoints for `GIPFEL`, `WEGE`, and `BEGEHUNGEN` (with atomic `SEILSCHAFT` management) plus FK-checked two-step deletes (`409 Conflict` warning -> confirmed `force=true` cascade).
- Detect all potential local-write conflicts (accepted-only `deleted` rows and `modified` rows, including edits and concurrent Firebird+SQLite ID collisions on large core tables) and gate promotion on an explicit Stop/Overwrite choice.
- Provide fast, isolated unit tests (`pytest`) with zero Firebird or `TB6.sqlite` dependency, enforced in GitHub Actions on pull requests.

**Non-Goals:**
- No frontend UI forms or modals in `static/` (deferred to a separate change so the app/UI stack can evolve independently).
- No write endpoints for lookup tables (`REGIONEN`, `GEBIETE`, `PERSONEN`, `GRADE`, `BEGART`, `BEGSTIL`, `GIPFELTYPEN`, `WEGETYPEN`) or route tag join tables (`VC`, `VS`, `VA`, `VN`).
- No two-way sync or automatic merge between Firebird and SQLite; migration remains replacement-based with explicit Stop/Overwrite gating.
- No changes to `validate_migration_fidelity.py` or Firebird 2.1 tooling (`isql`/`gbak` remain version 2.1 exclusively).

## Decisions

### 1. Deviation from the prior read-only constraint

**Decision:** Remove the read-only constraint from `openspec/config.yaml` while preserving the fidelity gate (`validate_migration_fidelity.py`) and delta gate (`migration-delta-gate`) intact.

**Rationale:** The read-only constraint existed during initial Firebird reverse-engineering while Tourenbuch VI remained the primary editor. Sunsetting the abandonware Firebird app requires direct SQLite writes; safety is now enforced through SQLite schema constraints, transactional API validation, and the escalated Stop/Overwrite migration conflict gate rather than read-only mode.

### 2. Strict decoupling boundary (`TB6.sqlite` as sole contract)

```
+-----------------------+                          +------------------------+
|    Migration Side     |                          |     App / UI Side      |
|  fdb_restore.py       |       TB6.sqlite         |  app.py (or any future |
|  migrate_to_sqlite.py | ------(produces)-------> |  replacement backend)  |
|  validate_fidelity.py | <---(reads for delta)--- |  static/ (UI)          |
+-----------------------+                          +------------------------+
                            sole shared contract:
                            standard SQLite schema + data
```

**Decision:** Neither `app.py` nor `migrate_to_sqlite.py` imports the other, and `TB6.sqlite` contains only standard migrated Firebird tables with standard SQLite DDL constraints (no migration-specific metadata tables, columns, or triggers).

**Alternatives considered:**
- *Migration-owned SQLite triggers + `_local_writes` table:* Would distinguish local writes from Firebird deletions cleanly, but adds non-Firebird objects to `TB6.sqlite` that fidelity validation and delta comparison would have to filter out. Since deletions rarely happen in either Firebird or SQLite in practice, pure state comparison is simpler and cleaner.
- *App-maintained write markers or reserved ID ranges:* Rejected because any future backend rewrite would have to replicate the convention or silently break conflict detection.

### 3. SQLite DDL constraint generation in `migrate_to_sqlite.py`

**Decision:** Extend `migrate_to_sqlite.py` to query Firebird 2.1 system tables via `isql`:
- Primary keys from `RDB$RELATION_CONSTRAINTS` (`RDB$CONSTRAINT_TYPE = 'PRIMARY KEY'`) + `RDB$INDEX_SEGMENTS`.
- Foreign keys from existing `get_foreign_keys()`.
- Non-null flags from `RDB$RELATION_FIELDS.RDB$NULL_FLAG = 1`.

DDL emission rules:
- Single-column integer primary key named `ID` (or any single `INTEGER` PK): emit inline `"ID" INTEGER PRIMARY KEY` so SQLite aliases it to `rowid` and auto-generates unique monotonically increasing IDs on `INSERT`.
- Composite or non-integer primary keys: emit table-level `PRIMARY KEY ("c1", ...)`.
- Foreign keys: emit table-level `FOREIGN KEY ("col") REFERENCES "parent" ("ref_col") ON DELETE RESTRICT`. Never emit `ON DELETE CASCADE` so silent cascading deletes are impossible from any client or raw SQL.
- `NOT NULL`: emit on columns marked `RDB$NULL_FLAG = 1` in Firebird (excluding cases where legacy data is empty-string-converted-to-NULL; verified against migrated data — if any legacy non-core column converts blank text to NULL in Firebird, avoid breaking bulk load by preserving empty-string vs NULL semantics or limiting `NOT NULL` to non-nullable keys/required columns).
- Bulk loading keeps `PRAGMA foreign_keys = OFF` (tables are created and loaded in alphabetical order, not topological order). After all tables are committed, run `PRAGMA foreign_keys = ON` followed by `PRAGMA foreign_key_check`; abort migration with non-zero exit if any row is returned.

**Why not enforce constraints only in `app.py`?** Application-only checks vanish if the backend is swapped later or if `TB6.sqlite` is edited via another tool.

### 4. Full-table SQLite-native delta comparison and Stop/Overwrite conflict gate

**Decision:** Remove `_ROW_DIFF_CAP = 500` in `compare_sqlite_delta()` and compute modified rows using SQLite `ATTACH DATABASE` directly in SQL:
- Attach the accepted database read-only (`ATTACH DATABASE ... AS acc`) on the candidate connection.
- For each shared table with identifiable PK column(s) and matching column set, query shared PKs where any non-PK column differs using SQLite's `IS NOT` operator (`c."col" IS NOT a."col"` handles `NULL` equality cleanly).
- Return total modified count plus up to 10 sample row diffs (matching the existing report display limit) so memory stays bounded regardless of table size.

**Why this matters (concurrent ID collision edge case):**
If a user logs an ascent in SQLite (getting `ID = 8193`) and also logs a different ascent in classic TB6/Firebird (Firebird generator also assigns `ID = 8193`), the row exists on both sides with different values — appearing in `modified`, not `deleted`. With the old 500-row cap, `BEGEHUNGEN` (3,279 rows) skipped modified checks completely, making that collision invisible. Full SQL diff catches both solo SQLite writes (`deleted`/accepted-only) and concurrent edits/ID collisions (`modified`).

**Prompt escalation:**
- `has_conflict = bool(delta['deleted'] or delta['modified'])`
- When `has_conflict` is `False` (additive-only: only `new` rows and/or `date_anomalies`): keep the existing `Promote candidate to TB6.sqlite? [y/N]:` prompt.
- When `has_conflict` is `True`: print a prominent warning summarizing counts of accepted-only (`deleted`) and `modified` rows at risk of being lost, and prompt:
  `Type 'overwrite' to replace TB6.sqlite (anything else stops) [stop]: `
  Only `response.lower() == 'overwrite'` proceeds (moving prior `TB6.sqlite` to `TB6.sqlite.previous`). Empty input, `stop`, `n`, or a reflexive `y` all abort safely.

### 5. Write API design, aggregate boundaries, and safe two-step deletes (`app.py`)

**Configurable DB path:**
- Resolve DB path via `os.getenv("TB_DB_PATH")` defaulting to `Path(__file__).parent / "TB6.sqlite"`, stored on `app.state.db_path` (overridable cleanly in tests without monkeypatching globals) or a helper function reading `app.state.db_path`.

**Read vs. write connections:**
- `db()` remains read-only (`PRAGMA query_only = ON`) for all `GET` endpoints.
- `write_db()` opens a connection with `PRAGMA foreign_keys = ON`, `PRAGMA busy_timeout = 5000`, and wraps execution in an explicit `BEGIN IMMEDIATE` transaction (auto-commit on normal exit, `ROLLBACK` on exception).

**Startup / cached `PRAGMA` integrity guard:**
- Check `PRAGMA table_info` (PK present) and `PRAGMA foreign_key_list` (FKs present) on `GIPFEL`, `WEGE`, `BEGEHUNGEN`, and `SEILSCHAFT` once per configured DB path (cached on `app.state`, initialized in FastAPI lifespan or lazily on first write if lifespan isn't triggered, and invalidated whenever `app.state.db_path` changes).
- If constraints are missing, write endpoints immediately return `503 Service Unavailable` with a clear message instructing the user to re-run migration; `GET` endpoints continue working normally.

**`BEGEHUNGEN` + `SEILSCHAFT` atomic aggregate:**
- `POST /api/begehungen` accepts `WEG_ID`, `DATUM` (`YYYY-MM-DD`), optional `NOTIZ`, and `seilschaft: list[SeilschaftEntry]` (`PERSON_ID`, optional `ART`, `STIL`, `VERSUCH`, `GRDXBEG`, `NOTIZ`, `POSNR`).
- Inserts `BEGEHUNGEN` (auto-generating `ID`, `BEG_GUID` as 32-char uppercase hex UUID, and `INDATE`/`LASTUPDATE` timestamps matching Firebird format) and all `SEILSCHAFT` rows inside one transaction. Any invalid FK (`WEG_ID`, `PERSON_ID`, `ART`, `STIL`, `GRDXBEG`) raises `sqlite3.IntegrityError`, rolls back the entire transaction, and returns `422` / `400`.
- `PUT /api/begehungen/{beg_id}` updates `BEGEHUNGEN` (`LASTUPDATE` refreshed) and atomically replaces its `SEILSCHAFT` rows when `seilschaft` is provided (delete existing `SEILSCHAFT` for `beg_id` + insert new list inside the same transaction).
- `POST`/`PUT` on `GIPFEL` and `WEGE` follow the same pattern (setting `INDATE`/`LASTUPDATE`, validating required fields and FK references, returning `201` on create, `200` on update, `404` on unknown ID, `422`/`400` on validation or FK failure).

**Two-step FK-checked `DELETE`:**
- Applies uniformly to `DELETE /api/gipfel/{gipfel_id}`, `DELETE /api/wege/{weg_id}`, and `DELETE /api/begehungen/{beg_id}` with query parameter `force: bool = False`.
- Dependency inspection (queried dynamically against core child tables):
  - For `BEGEHUNGEN`: count dependent `SEILSCHAFT` rows.
  - For `WEGE`: count dependent `BEGEHUNGEN`, transitive `SEILSCHAFT`, route link/child tables (`VC`, `VS`, `VA`, `VN`, `VE`, `VI`, `VL`, `MSL`, `WEGE_VERSIONEN`, `ZETTELWEGE`), and variant self-references (`WEGE.VAR_ZU = weg_id`).
  - For `GIPFEL`: count dependent `WEGE` plus all transitive children of those `WEGE` (`BEGEHUNGEN`, `SEILSCHAFT`, route link/child tables, and external `WEGE.VAR_ZU` references).
- If any count > 0 and `force` is `False`: return `409 Conflict` with `{"detail": "...", "dependents": {"WEGE": ..., "BEGEHUNGEN": ..., ...}}`.
- If `force` is `True` (or no dependents exist): delete bottom-up inside one transaction (nulling external `WEGE.VAR_ZU` references if deleting a referenced route, then deleting `SEILSCHAFT` -> `BEGEHUNGEN` -> route child tables -> `WEGE` -> `GIPFEL`) and return `200` with deleted counts. SQLite's `ON DELETE RESTRICT` guarantees atomicity if any unexpected FK reference exists.

**Lookup endpoints:**
- Add `GET /api/begart`, `GET /api/begstil`, `GET /api/gipfeltypen`, and `GET /api/wegetypen` following the existing lookup endpoint conventions in `app.py`.

### 6. CI unit test suite & GitHub Actions PR barrier

**Decision:**
- Add `requirements-dev.txt` (referencing `-r requirements.txt` plus `pytest` and `httpx`).
- Add `test_app_api.py` building isolated `tmp_path` SQLite databases with the exact core PK/FK DDL (`REGIONEN`, `GEBIETE`, `GIPFELTYPEN`, `WEGETYPEN`, `GRADE`, `PERSONEN`, `BEGART`, `BEGSTIL`, `GIPFEL`, `WEGE`, `BEGEHUNGEN`, `SEILSCHAFT`, plus route child tables for cascade tests). Tests cover:
  - CRUD happy paths for `GIPFEL`, `WEGE`, `BEGEHUNGEN` (with `SEILSCHAFT`) and new lookup endpoints
  - Validation errors (empty names, invalid `DATUM` formats, `404` on missing IDs)
  - DB-enforced FK rejections and full transaction rollback on invalid `SEILSCHAFT`
  - Two-step delete: `409 Conflict` dependent counts without `force=true`, atomic cascade deletion with `force=true`, and clean delete when no dependents exist
  - `503` guard on legacy un-constrained SQLite DB while `GET` endpoints succeed
- Add `test_migration_delta.py` using isolated `tmp_path` SQLite databases testing:
  - Full-table modified-record detection on tables with >500 rows (including concurrent ID collisions)
  - Additive-only `[y/N]` prompt vs. escalated `overwrite` prompt on `deleted` or `modified` rows (confirming `y` aborts on conflict)
- Add `.github/workflows/ci.yml` triggering on `pull_request` and `push` to `main` (Python 3.12+, install `requirements-dev.txt`, run `pytest`). Existing `test_fdb_restore.py` is also pure-Python/mocked and runs cleanly in CI.

## Risks / Trade-offs

- **[Existing `TB6.sqlite` files lack PK/FK DDL]** → Mitigation: `app.py`'s startup `PRAGMA` check fails writes fast with `503` and an explicit instruction to re-run `py migrate_to_sqlite.py` once, while read endpoints keep working.
- **[Legacy Firebird `NOT NULL` columns with blank strings converted to `NULL` during export]** → Mitigation: In `migrate_to_sqlite.py`, `export_table_records` converts empty strings to `None` (`val if val else None`). Verify during implementation whether any Firebird `NOT NULL` text columns hold blank strings; if so, either preserve empty strings for `NOT NULL` text columns or restrict emitted `NOT NULL` to key/required columns validated by `validate_migration_fidelity.py`.
- **[Unexpected FK in a non-core table blocking a confirmed `GIPFEL`/`WEGE` delete]** → Mitigation: `ON DELETE RESTRICT` rolls back the transaction cleanly and surfaces a `409` error rather than leaving partial deletes; inspect `PRAGMA foreign_key_list` or cover all known child tables from `ER_diagram.md`.
- **[SQLite `ATTACH` diff on tables with differing schemas between old and new backups]** → Mitigation: Intersect column names between candidate and accepted tables before building the `IS NOT` comparison SQL; fall back gracefully if a table lacks an identifiable PK.

## Migration Plan

1. Update `migrate_to_sqlite.py` and re-run `py migrate_to_sqlite.py` once against the current Firebird database to produce a constraint-enforced `TB6.sqlite` (passing `validate_migration_fidelity.py` and `PRAGMA foreign_key_check`).
2. Update `app.py` with configurable DB path, startup `PRAGMA` guard, lookup endpoints, and write/delete endpoints.
3. Add `test_app_api.py`, `test_migration_delta.py`, `requirements-dev.txt`, and `.github/workflows/ci.yml`; verify `pytest` passes cleanly.
4. Update `openspec/config.yaml` and `MIGRATION_FIDELITY.md`.
5. Rollback: `TB6.sqlite.previous` is retained on every promotion; reverting commits restores read-only behavior with zero data format incompatibility.
