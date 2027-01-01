# Tasks

## 1. Shared `klefue.klf` Fetcher, Streaming Parser & Catalog Mapper (`bdb_klf.py`)

- [x] 1.1 Create `bdb_klf.py` with conditional HTTP fetching (`ETag` / `If-Modified-Since` sidecar `klefue.klf.meta.json`), atomic cache writes, cache-path resolution (`TB_BDB_CACHE_DIR` / packaged user-data dir / repo `bdb_cache/`), and partial-dump protection (refusing to overwrite a multi-region cache with a `<= 1`-region dump unless `--allow-partial` is set); add `bdb_cache/` and `*.klf` to `.gitignore` and verify fetch/304/partial-dump/offline tests in `test_bdb_klf.py` pass via `pytest test_bdb_klf.py`.
- [x] 1.2 Implement single-pass streaming Format 2 TSV parsing (`$GEBIET:`, `$TEILGEBIET:`, `$GIPFEL:`, `$WEGE:`, stopping at `$Kommentare:` / `$BENUTZER:`), CP1252 + HTML entity + legacy Czech + underscore decoding, climbing-object filtering (`G`, `M`, `B`, `S`, `A`, `H`, `N`), malformed-row warnings, and `WEGNAME_CZ` fallback; verify parser edge-case unit tests in `test_bdb_klf.py` pass via `pytest test_bdb_klf.py`.
- [x] 1.3 Implement deterministic Brutscher DB -> `format_version: 1` catalog mapping (canonical `LAND` alias normalization, status/type mapping, WGS84 coordinate validation rejecting `(0, 0)` and out-of-range pairs, Saxon + UIAA/numeric grade parsing into `grade`/`grade_ou`/`grade_rp`/`grade_jump` + `grade_original`, `key_bdb` (`WEGID`), `first_ascent_year`, formatted `first_ascent_text`, public `description`, omitted `notes`/`crux`/`tip`/quality/protection, and `sandsteinklettern.de` attribution); verify mapping and `catalog_pkg.validate_package_data` tests in `test_bdb_klf.py` pass via `pytest test_bdb_klf.py`.
- [ ] 1.4 Implement the `bdb_klf.py` CLI (`fetch`, `list`, `export`, `import` with `--klf`, `--region`, `--sector`, `--country`, `--dry-run`, `--mode`, `--yes`, `--no-backup`, and `--help`) wired into `catalog_pkg.export`/`write_package`/`import_catalog`; verify CLI unit and end-to-end tests (fresh DB import, idempotent `KEY_BDB` re-import, `.previous` backup, preserved personal ascents/local `NOTIZ`, missing-region failure) in `test_bdb_klf.py` pass via `pytest test_bdb_klf.py`.

## 2. Maintainer Starter Bundle Integration (`starter_pkg.py`)

- [ ] 2.1 Update `starter_pkg.py` `fetch` and `build` (TB6 slice enrichment mode) to load sectors and filtered climbing summits from cached `klefue.klf` via `bdb_klf` as the primary source (`--source-mode klf` default, `--klf <path>`) while keeping `--source-mode json` working as an optional secondary path; verify KLF-backed and JSON-backed enrichment tests in `test_starter_pkg.py` pass via `pytest test_starter_pkg.py`.
- [ ] 2.2 Add direct-from-BDB bundle building (`starter_pkg.py build --from-bdb --region <name-or-id>`) supporting any BDB region without `--db`, applying regional bounding-box validation when configured (or finite WGS84 validation otherwise), writing per-area GPS coverage JSON/Markdown reports, and outputting deterministic `.tblight.zip` + `.sha256` with `KEY_BDB`, `first_ascent_text`, `description`, and `sandsteinklettern.de` attribution; verify direct-from-BDB build tests in `test_starter_pkg.py` pass via `pytest test_starter_pkg.py`.
- [ ] 2.3 Update `starter_pkg.py verify` to validate both strict `public` TB6-exported slices (zero `BESCHREIBUNG`/`EB_TEXT`) and direct-from-BDB `share` bundles (allowing BDB `BESCHREIBUNG`/`EB_TEXT` while strictly blocking personal tables, `PRIVAT != 'F'`, `NOTIZ`, `CRUX`, `TIPP`, `*_HEINI`, `*_KKF`, GUIDs, missing `sandsteinklettern.de` attribution, invalid coordinates, or FK violations) for both configured and unconfigured regions; verify positive and negative verification-gate tests in `test_starter_pkg.py` pass via `pytest test_starter_pkg.py`.

## 3. Unified Launcher, Windows Release Packaging & Documentation

- [ ] 3.1 Register `bdb` (`bdb_klf.py`) in `MAINTENANCE_SUBCOMMANDS` in `tblight.py` and add `bdb_klf.py` to `APP_PYTHON_FILES` (plus `["bdb", "--help"]` in native smoke checks) in `scripts/build_release.py` for Windows/Linux/macOS, leaving the Windows compatibility wrapper unchanged; verify updated launcher and release-staging tests pass via `pytest test_tblight_cli.py test_release_packaging.py`.
- [ ] 3.2 Update contributor/reference docs (`DEVELOPMENT.md`, `CLAUDE.md`, `CHANGELOG.md`, and `.github/development-journal.md`) to document `tblight bdb` (`bdb_klf.py`), the `klefue.klf` source decision, and `starter_pkg.py build --from-bdb`; verify documented CLI `--help` commands execute cleanly with exit code 0.

## 4. End-to-End Verification

- [ ] 4.1 Run the full Python test suite (`pytest`) and `git status` hygiene check to confirm zero regressions, zero tracked `.klf`/cache/archive artifacts, and clean `app.py` decoupling from migration/BDB modules.
- [ ] 4.2 Perform a live smoke verification against a local cached `klefue.klf` (converting a sample region with `bdb_klf.py export` and `starter_pkg.py build --from-bdb` + `starter_pkg.py verify`) into temporary untracked paths and confirm clean fresh-DB import, idempotency, and zero untracked files afterward.

## Workflow follow-up

- Archive the `add-brutscher-db-connector` change via `openspec archive` after implementation and review are complete.
- Verify the archived specs and `openspec list` state.
