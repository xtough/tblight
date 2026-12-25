# Design

## Context

See `proposal.md` for motivation and scope.

Inspecting a migrated `TB6.sqlite` shows 109 tables total (~70,373 rows in a representative migrated logbook):
- **47 canonical runtime tables** (38 foreign keys `ON DELETE RESTRICT`, **0** foreign keys pointing outside the 47 tables, every table has a `PRIMARY KEY`):
  - *Catalog (7)*: `LAND`, `REGIONEN`, `GEBIETE`, `GIPFELGRUPPEN`, `GIPFEL`, `WEGE`, `MSL` (#31)
  - *Route attribute join tables (7)*: `VA`, `VC`, `VE`, `VI`, `VL`, `VN`, `VS` (`app.py` / #30)
  - *Personal logbook & owner (5)*: `PERSONEN`, `NUTZER`, `BEGEHUNGEN`, `SEILSCHAFT`, `TAGESNOTIZ`
  - *Tagging & tick lists (4)*: `TAGS`, `VTAG`, `V_TAGTYP`, `ZIELTYPEN` (#8)
  - *External source keys (2)*: `QUELLEN`, `FKEY` (#37 / #46 / #47)
  - *Static reference/lookup tables (22 + `LAND`, `TAGS`, `V_TAGTYP`, `ZIELTYPEN`, `QUELLEN` = 27 seeded tables, ~700 UTF-8 rows, all BLOB `SYMBOL` columns are `NULL`)*: `GRADE`, `GRADEUIAA`, `GRDSPRUNG`, `SKALEN`, `GESTEINE`, `GIPFELTYPEN`, `WEGETYPEN`, `BEGART`, `BEGSTIL`, `Q`, `SI`, `STATUS`, `AUSRICHTUNG`, `WERTUNGHEINI`, `WERTUNGKKF`, `A`, `C`, `E`, `INFO`, `LAGE`, `N`, `S`.
  - In `TAGS`, rows with `ID < 1000` (19 rows) are TB6's built-in system tags; rows with `ID >= 1000` are user-created tags and are excluded from the reference seed along with their `V_TAGTYP` rows.
- **62 non-canonical tables** (~26,964 dead rows in a representative migrated logbook):
  - *40 legacy staging/temp/cache/updater tables*: `IMPORT_*` (20), `TMP_*` (7), `SPELL_*` (4), `DB_INTERNA`, `DB_INTERNA_UPDATELOG`, `DB_DATENUPDATELOG`, `DB_URL`, `TBO_IMPORTAUSSCHLUSS`, `TTKATALOGGIPFEL`, `TOPGIPFEL_SSZ`, `COUNT_GIPFELBEST`, `V_MINBEG_GIPFEL`.
  - *22 TB6 Windows-desktop-only tables*:
    - `WEGE_VERSIONEN`: Verified from migrated data (`ANGELEGT` chains directly into `WEGE.LASTUPDATE` with identical column layout) to be a Firebird `BEFORE UPDATE` snapshot trigger audit log (e.g. 21 identical snapshots of one route created during sibling reordering); SQLite has no triggers to maintain it.
    - `KARTEN` & `KOORDINATEN`: 2006 raster GIF maps (`SSZ-GRZ.GIF`) and `(X, Y)` pixel offsets on those GIFs (not GPS coordinates; real GPS coordinates live on `GIPFEL.GPS_B` / `GIPFEL.GPS_L`).
    - `REPORTS`, `MONATSNAMEN`, `VERSUCH`, `PHRASEN`: Windows FastReport `.fr3` registry, German month names for FastReport SQL joins (web UI uses `Intl`), PK-less 1-row `('T', 'Versuch')` lookup, and 5 canned German dropdown phrases.
    - `ZETTELWEGE`, `LESEZEICHEN`, `MARKIERUNGEN`: Three overlapping TB6 desktop bookmark/tick-list tables (all 0 rows), superseded by `TAGS`/`VTAG` (#8).
    - `BILDER`, `AUTOREN`, `KOMMENTARE`, `PERSONENGRUPPEN`, `VPG`: Local Windows photo paths, imported comments, and person groups (all 0 rows).
    - `SL`, `SLBEGEHUNGEN`, `VSLA`, `VSLC`, `VSLS`: Pitch-by-pitch logging (all 0 rows; alpine multi-pitch summary `MSL` is retained for #31).
    - `ALPORTE`, `ORTSTYPEN`: Unlinked alpine parking/hut table (no FK to any catalog or ascent table).

In `app.py`, `db()` currently calls `sqlite3.connect(get_db_path())` without `mode=ro` or an existence check, which causes SQLite to silently create a 0-byte file on disk if `TB6.sqlite` is absent and fail with `sqlite3.OperationalError: no such table`. `main()` checks for a missing frontend build (`frontend_build_problem`) but performs no check for a missing database file.

## Goals / Non-Goals

**Goals:**
- Define a lean, FK-closed **47-table canonical schema** (all 47 tables have PKs) that is easy to extend later without carrying 62 dead TB6 tables into every fresh database or area package.
- Provide `init_db.py` (fresh bootstrap) and `clean_db.py` (prune migrated SQLite DBs to the same 47-table canonical set), both completely Firebird-free, atomic, and self-documenting via `--help`.
- Preserve strict decoupling and the Firebird fidelity gate: `migrate_to_sqlite.py` and `validate_migration_fidelity.py` remain untouched.
- Eliminate the 0-byte file creation footgun in `app.py` and document both user workflows (`README.md`, `SETUP.md`) and non-destructive developer testing (`DEVELOPMENT.md`, `.github/development-journal.md`).

**Non-Goals:**
- Full separation of `README.md`/`SETUP.md` vs. a dedicated `MIGRATION.md` (tracked in #42).
- Adding UI/API write endpoints for `LAND`/`REGIONEN`/`GEBIETE`/`GIPFELGRUPPEN` (#23) or UI user management (#34).
- Adding full SQLite backup/restore UI/CLI (#43) or versioned JSON catalog package import/export (#44).

## Decisions

### 1. Lean 47-table canonical schema (`schema/schema.sql`) + 27-table UTF-8 seed (`schema/seed_reference.sql`)

- **Choice**: Commit two deterministic UTF-8 SQL files under `schema/`:
  - `schema/schema.sql`: `CREATE TABLE` statements for the 47 canonical tables (matching exact TB6 column names, SQLite types, `PRIMARY KEY`, `NOT NULL`, literal `DEFAULT`, and `FOREIGN KEY ... ON DELETE RESTRICT` clauses), followed by all deterministic secondary `CREATE INDEX` statements matching `sqlite-secondary-indexes` (#26).
  - `schema/seed_reference.sql`: `INSERT` statements for the 27 static reference/lookup tables (~700 rows) in FK-safe order (`ZIELTYPEN` and parent `TAGS` before child `TAGS` and `V_TAGTYP`), omitting user-created `TAGS` (`ID >= 1000`) and their `V_TAGTYP` links.
- **Why**: Adding a table later is trivial; dropping unused legacy tables after live databases and area packages exist in the wild is painful. Plain SQL is human-readable, diffable, binary-free, and directly executable via stdlib `sqlite3`.
- **Alternatives considered**:
  - *69 tables (keeping desktop leftovers like `WEGE_VERSIONEN`, `KARTEN`/`KOORDINATEN`, `REPORTS`, `ZETTELWEGE`, `SL*`)*: rejected because none of those 22 tables are maintained or read by Tourenbuch light, and `WEGE_VERSIONEN` / `KARTEN` / `KOORDINATEN` carry Firebird-trigger and 2006 GIF-map assumptions that do not belong in new SQLite databases.
  - *Minimal ~20-table subset*: rejected because upcoming backlog features (#6, #8, #30, #31, #37, #38, #44–#47) already rely on `MSL`, `TAGS`/`VTAG`, `FKEY`/`QUELLEN`, and the full `VA..VS` / `SI` / `STATUS` / `GRDSPRUNG` / `AUSRICHTUNG` / `GRADEUIAA` lookup set.

### 2. Standalone `clean_db.py` over a `--skip-legacy` option in `migrate_to_sqlite.py`

- **Choice**: Implement a standalone SQLite-to-SQLite tool (`clean_db.py`) that parses the canonical table names directly from `schema/schema.sql` (single source of truth!) and drops every user table not in that set.
- **Why**: Preserves the core architectural invariant (`validate_migration_fidelity.py` validates 1:1 Firebird→SQLite fidelity on `migrate_to_sqlite.py` output without special-case exclusions). A standalone `clean_db.py` also works on any already-migrated `TB6.sqlite` without needing Firebird 2.1 installed, lets users inspect what would be dropped via `--dry-run`, and guarantees exact schema parity between freshly initialized and cleaned migrated databases.
- **Execution flow of `clean_db.py`**:
  1. Require an explicit mode: `--dry-run`, `--output <dst>`, or `--in-place` (mutually exclusive via `argparse`).
  2. Read canonical table names from `schema/schema.sql` (`CREATE TABLE "<NAME>"`).
  3. Inspect source DB read-only (`?mode=ro`); list non-canonical user tables (`name NOT LIKE 'sqlite_%'`) and their row counts.
  4. In `--dry-run`: print summary and exit 0 without writing.
  5. Otherwise: check overwrite guard (`--force` required if `--output <dst>` already exists). Copy source DB safely via `sqlite3.Connection.backup()` into a same-directory temporary SQLite file, disable FK enforcement only while dropping non-canonical tables (none of the 47 canonical tables reference them), re-enable `PRAGMA foreign_keys = ON`, verify `PRAGMA foreign_key_check` (0 violations) and `PRAGMA integrity_check` (`ok`), run `VACUUM` + `ANALYZE`, and close.
  6. Promote atomically:
     - `--output <dst>`: `os.replace(tmp_path, dst)`.
     - `--in-place`: back up original `<src>` to `<src>.previous` (via `sqlite3.Connection.backup()` or `shutil.copy2` after closing), then `os.replace(tmp_path, src)`. Clean up `tmp_path` on any failure.
- **Alternative considered**: *Adding `--canonical-only` to `migrate_to_sqlite.py`*: rejected because it would break or require relaxing `validate_migration_fidelity.py`'s strict table-parity gate and would not help users who already migrated and uninstalled Firebird.

### 3. Atomic creation, owner seeding, and `--help` across CLIs (`init_db.py`, `clean_db.py`, `app.py`)

- **Choice**:
  - `init_db.py`: `--db <path>` (default: `TB_DB_PATH` env var else `<repo>/TB6.sqlite`), `--force`, `--owner-first-name`, `--owner-last-name`, `--owner-nickname`, plus `-h`/`--help` with concise usage examples. Stages into a same-directory temp file, applies `schema/schema.sql` + `schema/seed_reference.sql` (explicit `encoding="utf-8"`), optionally inserts `PERSONEN` (`ID=1`) + `NUTZER` (`ID=1`), verifies `PRAGMA foreign_key_check` (0 violations), runs `ANALYZE`, and atomically promotes with `os.replace()`.
  - `clean_db.py`: `--db <path>`, `--dry-run` / `--output <dst>` / `--in-place`, `--force`, plus `-h`/`--help` with usage examples.
  - `app.py`: enrich `argparse` description/epilog in `main()` so `py app.py --help` documents `--api-only`, `TB_DB_PATH`, and startup behavior.
- **Why**: Consistent, discoverable CLI UX across every entry point using Python stdlib `argparse` (zero new dependencies).

### 4. Read-only missing-DB guard and startup preflight in `app.py`

- **Choice**:
  - Add `database_missing_problem(db_path: Path) -> Optional[str]` mirroring `frontend_build_problem(dist: Path)`: returns an actionable message naming the missing path and pointing to `py init_db.py` (alongside backup restore and Firebird migration).
  - In `db()`: check `database_missing_problem(target)` first — raise `HTTPException(status_code=503, detail=problem)` without opening SQLite. When present, open via URI `f"{target.resolve().as_uri()}?mode=ro"` (`uri=True`) + `PRAGMA query_only = ON`, making 0-byte file creation impossible.
  - In `ensure_writable_schema()`: update missing-DB wording to mention `py init_db.py` alongside restore/migration.
  - In `main()`: run `database_missing_problem(get_db_path())` before `uvicorn.run(...)` (in both default and `--api-only` modes); if missing, print to `stderr` and return `1`.

### 5. Documentation placement (`README.md`, `SETUP.md`, `DEVELOPMENT.md`, `.github/development-journal.md`)

- **Choice**:
  - `README.md` & `SETUP.md`: document `py init_db.py`, `py clean_db.py`, `TB_DB_PATH`, and `--help` concisely for end users without pre-empting the full runtime-vs-migration split in #42.
  - `DEVELOPMENT.md` (new): dedicated developer guide documenting non-destructive testing of fresh/cleaned canonical databases via `TB_DB_PATH` (PowerShell + bash/zsh), backend/frontend test & lint commands, and schema/seed parity verification. Linked from `README.md` and `SETUP.md`.
  - `.github/development-journal.md`: record the 47-table canonical schema boundary (including verified `WEGE_VERSIONEN` / `KARTEN` / `KOORDINATEN` rationale), standalone `clean_db.py` over modifying `migrate_to_sqlite.py`, and the `TB_DB_PATH` testing convention.

## Risks / Trade-offs

- **Risk**: Schema or index drift between `schema/schema.sql` and `migrate_to_sqlite.py`. → **Mitigation**: `test_init_db.py` verifies secondary-index parity against `migrate_to_sqlite.build_secondary_index_sqls()`, `app.inspect_schema_integrity()`, and live FastAPI read/write tests.
- **Risk**: A user runs `clean_db.py --in-place` and later wants to re-run `validate_migration_fidelity.py` against the cleaned `TB6.sqlite`. → **Mitigation**: `clean_db.py --in-place` always writes `<path>.previous` before replacing, and `README.md`/`clean_db.py --help` note that fidelity validation compares against full uncleaned Firebird migrations (`migrate_to_sqlite.py` runs validation automatically before promotion).
- **Risk**: Encoding issues on Windows loading German umlauts in `schema/seed_reference.sql`. → **Mitigation**: Explicit `encoding="utf-8"` when reading/writing SQL files and unit tests asserting non-ASCII lookup values.
- **Risk**: Personal data leaking into `schema/seed_reference.sql`. → **Mitigation**: Only the 27 static lookup tables are seeded, `TAGS` is filtered to built-in rows (`ID < 1000`, filtering `V_TAGTYP` accordingly), and `test_init_db.py` asserts all personal/catalog tables have 0 rows.
- **Risk**: `sqlite3` URI mode (`?mode=ro`) on Windows paths with spaces or special characters. → **Mitigation**: Use `Path.resolve().as_uri()` (matching `inspect_schema_integrity()`) and cover paths with spaces in unit tests.
