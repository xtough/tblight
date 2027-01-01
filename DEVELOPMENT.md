# Developer Guide

This guide covers local development loops, non-destructive testing of canonical SQLite databases alongside an existing `TB6.sqlite`, and schema maintenance for **Tourenbuch light**.

For initial environment bootstrap (`setup_env.ps1` / `setup_env.sh`), see [SETUP.md](SETUP.md).

## Non-Destructive Testing of Canonical Databases (`TB_DB_PATH`)

You do **not** need to move, rename, or touch your real `TB6.sqlite` to test fresh or cleaned databases. Both `app.py` and the database CLIs honor the `TB_DB_PATH` environment variable (and `init_db.py` / `clean_db.py` also accept `--db <path>` and refuse to overwrite existing files without `--force`).

### Testing a Fresh Empty Database (`init_db.py`)

#### PowerShell

```powershell
# 1. Initialize a fresh canonical database alongside your real TB6.sqlite
py init_db.py --db ./TB6_fresh.sqlite --owner-first-name "Ada" --owner-last-name "Lovelace" --owner-nickname "Ada"

# 2. Run the app against the fresh database for this shell session only
$env:TB_DB_PATH = "./TB6_fresh.sqlite"
py app.py

# 3. Verify safe missing-database handling (exits non-zero, creates no 0-byte file)
$env:TB_DB_PATH = "./does_not_exist.sqlite"
py app.py

# 4. Return to your real TB6.sqlite
Remove-Item Env:TB_DB_PATH
py app.py
```

#### bash / zsh

```bash
# 1. Initialize a fresh canonical database alongside your real TB6.sqlite
py init_db.py --db ./TB6_fresh.sqlite --owner-first-name "Ada" --owner-last-name "Lovelace" --owner-nickname "Ada"

# 2. Run the app against the fresh database for this command only
TB_DB_PATH=./TB6_fresh.sqlite py app.py

# 3. Verify safe missing-database handling (exits non-zero, creates no 0-byte file)
TB_DB_PATH=./does_not_exist.sqlite py app.py
```

### Testing Cleanup of a Migrated Database (`clean_db.py`)

Inspect what would be pruned from a migrated database without modifying anything, or write a cleaned copy to a separate file and run `app.py` against it:

```powershell
# Inspect non-canonical tables and row counts (read-only)
py clean_db.py --db ./TB6.sqlite --dry-run

# Write a cleaned canonical copy without modifying TB6.sqlite
py clean_db.py --db ./TB6.sqlite --output ./TB6_clean.sqlite

# Verify the app against the cleaned copy
$env:TB_DB_PATH = "./TB6_clean.sqlite"
py app.py
```

Remember to remove temporary local test files (`TB6_fresh.sqlite`, `TB6_clean.sqlite`) or keep them untracked outside git.

## Exploring CLI Options

All runtime and database CLIs provide self-describing `--help` output without touching any database:

```bash
py tblight.py --help
py tblight.py serve --help
py init_db.py --help
py clean_db.py --help
py backup_db.py --help
py backup_db.py backup --help
py backup_db.py restore --help
py app.py --help
```

## Local Release Assembly, Wheel Check & Smoke Test

You can verify PyPI binary wheel availability across all four release targets (`win64`, `linux-x64`, `macos-arm64`, `macos-x64`) from any OS, or assemble and end-to-end smoke-test the native prebuilt release archive locally (requires a current `frontend/dist/` build from `npm run build` in `frontend/`):

```powershell
# Dry-run binary wheel availability check across all 4 release targets (~3 seconds)
py scripts/build_release.py --check-wheels

# Assemble and natively smoke-test the archive for your host OS/architecture
py scripts/build_release.py --version v0.0.0-dev --smoke-test

# Explicit target override (e.g. win64, linux-x64, macos-arm64, macos-x64)
py scripts/build_release.py --target win64 --version v0.0.0-dev --smoke-test

# Preview GitHub Release notes extracted from CHANGELOG.md
py scripts/extract_changelog.py --tag v1.2.0
```

`release_build/` is git-ignored and never committed. Automated GitHub Releases run in `.github/workflows/release.yml` on `v*` tags (and support manual `workflow_dispatch` dry runs without publishing, with an optional `include_macos_x64` toggle). Pull-request CI (`.github/workflows/ci.yml`) runs `--check-wheels` plus lightweight native `platform-test` jobs (`windows-latest`, `macos-latest`) without assembling release archives.

The native smoke test selects a free loopback port and keeps the first server running while checking a second launch on the **same port**. Running-instance identification allows up to five seconds for the first `/openapi.json` request, since FastAPI generates that schema lazily; API readiness alone does not warm the schema.

To validate a release fix centrally before publishing, dispatch the Release workflow on the fix branch with `version=v1.2.0` and `include_macos_x64=true`. This builds and smoke-tests all four targets without publishing. Rerunning a failed tag-triggered job still checks out the original tagged commit, not a subsequently merged fix. If a version has never been published, explicitly authorize moving its tag to the verified merged commit before triggering a new tag-based release; do not move tags for published releases.

## Brutscher DB Catalog Connector & Starter Bundles

`tblight bdb` uses the static Format 2 `daten/klefue.klf` dump as advised by the
Brutscher DB operator. One conditional GET replaces per-sector PHP/MySQL requests;
no `app=` registration or new dependency is needed. Data is credited to
`sandsteinklettern.de` (Jörg Brutscher). The connector remains decoupled from the
web backend and Firebird migration.

```bash
py tblight.py bdb --help
py bdb_klf.py fetch --help
py tblight.py bdb fetch
py tblight.py bdb list --country Deutschland
py tblight.py bdb export --region 19 --output starter_build/saechsische-schweiz.tblight.zip
py tblight.py bdb import --region 19 --dry-run
py tblight.py bdb import --region 19 --mode fill-missing --yes
```

`list`, `export`, and `import` are strictly offline. Select countries by name/code,
regions by name/slug/ID, or sectors by name/ID; repeat `--region` or `--sector` for
multiple selections. Missing scopes fail without changing the output or database.
Import inherits the active `TB_DB_PATH`, supports `add-only`, `fill-missing` (default),
and `update-metadata`, and creates a rolling `<db>.previous` snapshot unless
`--no-backup` is passed. Ascents and local notes remain untouched.

Cache precedence: `--klf <file>` / `--cache-dir` / `TB_BDB_CACHE_DIR`, then
`bdb_cache/klefue.klf` in source checkouts or `<OS user-data>/bdb_cache/klefue.klf`
in packaged mode. Fetch records HTTP validators in `klefue.klf.meta.json`, reuses
unchanged caches on HTTP 304, and refuses to replace a multi-region cache with a
single-region dump unless `--allow-partial` is explicit. Structurally invalid
downloads are always rejected. Cache files stay out of Git.

Maintainers can build directly from any cached BDB region without a SQLite source:

```bash
py starter_pkg.py fetch --help
py starter_pkg.py build --help
py starter_pkg.py verify --help
py starter_pkg.py fetch
py starter_pkg.py build --from-bdb --region 19
py starter_pkg.py verify starter_build/out/saechsische-schweiz.tblight.zip
```

The starter cache defaults to `starter_build/cache/bdb/klefue.klf`; `--klf <file>`
reads an explicit local dump without HTTP. Existing SQLite slice builds also use
KLF by default; `--source-mode json` retains the optional legacy sector cache
workflow (its HTTP fetch path still needs an operator-registered `--app-id`).
Direct builds emit deterministic `.tblight.zip` + `.sha256` and per-area coverage
JSON/Markdown reports. Known regions use curated GPS bounds; others use finite
WGS84 ranges. Rejected pairs require review or explicit `--allow-unresolved`
(the invalid pairs remain omitted).

BDB bundles use the existing `share` profile to retain public route descriptions
and first-ascent facts, plus stable `KEY_BDB` IDs. SQLite slices remain strict
`public` exports. Verification checks both manifest and payload attribution,
privacy, GPS plausibility, counts, foreign keys, and fresh-DB import idempotency.
Comments, users, private notes, GUIDs, and guidebook ratings are never included.
Publishing starter Release assets remains a separate maintainer step, subject to
operator permission; this workflow does not publish catalog data automatically.

## Running Tests & Checks

### Backend (`pytest`)

Activate the `tb` virtual environment first (`.\\tb\\Scripts\\Activate.ps1` or `source tb/bin/activate`):

```bash
py -m pytest -v
py -m pytest -v --cov   # with line coverage report (configured in pyproject.toml)
```

Targeted test suites:

- `test_app_api.py` — FastAPI read/write API, backup/restore endpoints (`/api/backup/*`), owner scoping, hierarchy tree/details, SPA serving, missing-DB guard
- `test_backup_db.py` — atomic online SQLite backup (`.sqlite` / `.sqlite.zip` with `manifest.json` & SHA-256), validated restore (`stage -> validate -> .previous -> promote`), ZIP hardening, and `backup_db.py` CLI confirmation/`--help`
- `test_init_db.py` — canonical 47-table schema & 27-table reference seed, `init_db.py`, `clean_db.py`, secondary-index parity
- `test_migration_delta.py` — Firebird migration delta gate, conflict detection, secondary-index builder
- `test_fdb_restore.py` — Firebird backup archive restoration
- `test_bdb_klf.py` — conditional KLF cache, streaming privacy filtering, mapping, offline CLI, and additive import
- `test_starter_pkg.py` — KLF/JSON enrichment, direct BDB bundles, and privacy/GPS/fresh-DB verification
- `test_tblight_cli.py`, `test_release_packaging.py` — isolated launcher dispatch and shared release staging

### Frontend (Hot Reload & CI Checks)

Run the API and Vite dev server side by side (Vite proxies `/api` to `http://localhost:8000`):

```bash
py app.py --api-only
```

```bash
cd frontend
npm run dev
```

Frontend verification commands (all run in CI):

```bash
cd frontend
npm run codegen     # export OpenAPI 3.1 schema (locally) & generate schema.generated.ts
npm run typecheck   # TypeScript 7 (tsc --noEmit) against generated API contract
npm run lint        # oxlint
npm run test            # Vitest + Testing Library
npm run test:coverage   # Vitest + V8 coverage report (frontend/coverage/)
npm run build           # production build into frontend/dist/
```

When running the frontend suite alongside other heavy work on Windows, use `npm run test -- --maxWorkers=2` to bound jsdom worker contention. This changes scheduling only, not assertions or timeouts; the full suite passed with bounded workers after an unbounded concurrent run hit timing failures.

### OpenAPI Contract & Code Generation

`app.py` and `api_models.py` are the single source of truth for all `/api/` request parameters, request bodies, and response shapes:

- `py scripts/export_openapi.py` exports `frontend/src/api/openapi.generated.json` offline (no running server or `TB6.sqlite` required).
- `npm run codegen` (automatically invoked before `dev`, `typecheck`, `test`, and `build`) refreshes `openapi.generated.json` from `app.py` locally and runs `openapi-typekit` to generate `frontend/src/api/schema.generated.ts`. Both generated files are git-ignored.
- Codegen uses `--default-non-nullable false`: a default value does not make an optional request property required. OpenAPI's `required` arrays remain authoritative, allowing omission-preserving edits and backend-default flags without hand-written type overrides.
- Pass `--from-file` (or set `TB_SKIP_OPENAPI_EXPORT=1` / `CI=true`) to generate TypeScript types from an already-exported `openapi.generated.json` without invoking Python — this is how `setup_env.*` and CI avoid exporting the schema twice (`test` exports once as an artifact; `frontend` downloads it and runs `openapi-typekit` only).

## Canonical Schema Maintenance

- `schema/schema.sql` defines the **47 canonical runtime tables** (with TB6-compatible column definitions, PKs, FKs `ON DELETE RESTRICT`, `NOT NULL`, literal `DEFAULT`s, and the 40 deterministic secondary indexes matching `sqlite-secondary-indexes`).
- `schema/seed_reference.sql` defines the **27 static reference lookup tables** (~700 pure UTF-8 rows, zero BLOBs, excluding user-created `TAGS` with `ID >= 1000` and their `V_TAGTYP` rows).
- `clean_db.py` reads the canonical table set directly from `schema/schema.sql` as its single source of truth.
- `test_init_db.py` verifies secondary-index parity between `schema/schema.sql` and `migrate_to_sqlite.build_secondary_index_sqls()`, foreign-key integrity, and `app.py` read/write interoperability. Always run `py -m pytest test_init_db.py -v` after editing `schema/`.

## Documentation & GitHub Pages (`docs/`)

End-user documentation (English and German) lives under `docs/` and is built with an isolated VitePress package (`docs/package.json`) so `frontend/` dependencies remain untouched:

```bash
cd docs
npm ci               # install VitePress and markdownlint-cli2 (isolated from frontend/)
npm run dev          # local live preview of the bilingual docs site
npm run lint         # markdownlint-cli2 across docs/** and core root docs (excludes openspec/**)
npm run check-links  # offline relative file, image, and heading-anchor verification
npm run build        # production VitePress build (enforces ignoreDeadLinks: false)
```

To regenerate anonymized DE/EN documentation screenshots from a minimal synthetic database (featuring fictional Elbsandstein pioneers *Oscar Schuster* and *Oliver Perry-Smith*), use `scripts/capture_doc_screenshots.py`:

```bash
py scripts/capture_doc_screenshots.py --serve --port 8765
```
