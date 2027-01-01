# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Safe conditional caching of the Brutscher DB `klefue.klf` catalog source, protecting existing multi-region caches from partial downloads.
- Streaming Format 2 catalog parsing with text decoding and climbing-object filtering; comments and user records are excluded.
- Deterministic BDB catalog conversion with canonical countries, climbing grades, validated GPS, stable route IDs, and attributed public descriptions and first-ascent facts.
- Offline BDB discovery, deterministic export, dry-run import and additive refresh CLI with automatic rolling backups and preserved personal ascents/notes.
- Direct-from-BDB starter bundles for any cached region, without a SQLite source database, including deterministic archives/checksums and per-area GPS coverage reports.
- Fresh-database verification of BDB starter bundles, allowing attributed public prose while rejecting private notes, guidebook data, invalid GPS, manifest mismatches, and non-idempotent imports.
- `tblight bdb` in source and all prebuilt release targets, using the resolved active database path and the isolated bundled runtime.

### Fixed

- Restore Tourenbuch VI backups without a SYSDBA password prompt on unchanged Firebird installations by defaulting to `masterkey`, consistent with migration. Existing password environment overrides remain supported; the migration guides explain custom credentials and older-release prompts.

### Changed

- Starter catalog fetching and SQLite-slice GPS enrichment now use cached `klefue.klf` by default; legacy sector JSON remains available via `--source-mode json`.

- Expand English/German migration guides with step-by-step macOS/Linux instructions, Firebird tool and permission checks, and accurate active database locations. Clearly distinguish the tested Windows/Firebird 2.1.7 path from untested POSIX migration and Tourenbuch VI's original Firebird 1.5 backend, whose full migration remains unsupported by the current SQL/ODS requirements.

## [1.2.0] - 2026-12-30

### Added

- Prebuilt, offline-ready release packages for **Linux** (`linux-x64`) and **macOS** (`macos-arm64` Apple Silicon and `macos-x64` Intel) plus a zero-quarantine one-line POSIX installer (`install.sh`):
  - Assembles self-contained `.tar.gz` + `.sha256` archives (`tblight-<tag>-linux-x64.tar.gz`, `tblight-<tag>-macos-arm64.tar.gz`, `tblight-<tag>-macos-x64.tar.gz`) backed by pinned, SHA-256-verified `astral-sh/python-build-standalone` CPython 3.12 runtimes, prebuilt binary wheels from `requirements.txt`, static `frontend/dist/` assets, canonical SQL schema/seed files, and a unified symlink-aware POSIX launcher (`packaging/posix/tblight`).
  - Isolates the bundled POSIX runtime via `python3 -I` + `tblight_app.pth` across both `serve` and dispatched maintenance/migration subcommands (`tblight.py`), updates POSIX port-conflict hints to `./tblight serve --port <port>`, and documents Windows, macOS, and Linux user-data database paths in `--help`.
  - Publishes `install.sh` (`packaging/posix/install.sh`) alongside release archives for one-line `curl | sh` installation and safe upgrades on macOS and Linux — verifying `.sha256` checksums, avoiding macOS browser `com.apple.quarantine`, symlinking `~/.local/bin/tblight`, preserving portable `TB6.sqlite` files, and creating a clickable non-quarantined `~/Applications/Tourenbuch light.command` launcher on macOS.
  - Consolidates Windows, Linux, and macOS packaging and native smoke tests into `scripts/build_release.py` (with `scripts/build_windows_release.py` kept as a backward-compatible wrapper), adds continuous cross-platform PR CI checks (`--check-wheels` + parallel `windows-latest`/`macos-latest` `platform-test` jobs in `.github/workflows/ci.yml`) while deferring `package-*` assembly strictly to `.github/workflows/release.yml` on `v*` tag promotion, and updates the bilingual end-user installation documentation.

### Fixed

- Allow up to five seconds for running-instance identification on a second launch, avoiding false port-conflict errors while a slower host generates the OpenAPI schema for the first time.

## [1.1.0] - 2026-12-29

### Added

- Interactive summit map, configurable basemaps, guidebook DD/DDM/DMS coordinate input, and click-to-place coordinate picking (#6):
  - Added a typed, non-paginated `GET /api/gipfel/map` endpoint reusing all `/wege` hierarchy and route-content filters (`land_id`, `region_id`, `gebiet_id`, `gruppe_id`, `grdmin`, `grdmax`, `search`, `only_mine`) with single-query set-based `owner_role_cte` live status classification (`led`, `follow`, `attempt`, `unclimbed`, plus owner-less `climbed`/`unclimbed` fallback), positioned/unpositioned coverage counts, unpositioned summit references, and legacy minimal-schema guards; enforced finite WGS84 bounds (`-90 <= GPS_B <= 90`, `-180 <= GPS_L <= 180`) on newly supplied non-null `POST`/`PUT /api/gipfel` coordinates while preserving untouched omitted fields, valid numeric `0`, and explicit `null` clears.
  - Extended `/wege` from `Tree | List` to **`Tree | List | Map`** (`?view=map`) with a lazy-loaded MapLibre GL JS canvas (`maplibre-gl` + Web Worker isolated in on-demand chunks), GeoJSON marker clustering, live 4-state climbing status markers & legend, auto-fit bounding boxes, an unpositioned-summits popover, and localized **"Show on map"** shortcuts in `Land`, `Region`, `Gebiet`, `Gipfelgruppe`, and `Gipfel` detail panes.
  - Defaults to zero-config global **OpenFreeMap** vector tiles (`liberty` / `bright` / `positron` / `fiord`) with a basemap switcher and settings modal supporting **BKG TopPlusOpen** (zero API key, DE/EU), optional user-supplied **Mapy.com `outdoor`** API keys (masked password input), and validated **custom XYZ tile URLs** (`https://` or local `http://localhost`/`127.0.0.1` with `{z}/{x}/{y}`). All map preferences and optional API keys stay strictly in browser `localStorage` (`tb.map.config`) and never enter `TB6.sqlite` or backups; non-map views make zero external requests, and map views degrade cleanly with a recoverable notice when offline.
  - Upgraded `SummitEditor` with a unified **DD / DDM / DMS** guidebook coordinate parser (`N`/`S`/`E`/`W`/`O`, dot or comma decimals, longitude-first with explicit hemispheres, live normalized WGS84 preview, validation, explicit clear) and **click-to-place** coordinate picking directly on the main map (in `view=map`, preserving dirty drafts under `EditorGuard`) or via a lazy-loaded `MapCoordinatePickerModal` (in `Tree`/`List`, initialized to existing coordinates or geocoded sibling summits in the summit's area/region).

### Changed

- Split documentation cleanly into bilingual end-user manuals on GitHub Pages vs. repo-only developer and technical migration docs (#42):
  - Added an isolated VitePress documentation site under `docs/` serving strictly separated English (`/`) and German (`/de/`) end-user guides with start-screen banner, anonymized DE/EN screenshots (fictional pioneers *Oscar Schuster* & *Oliver Perry-Smith* plus the anonymized statistics view), and acknowledgements for **Iven Eissner** (25+ years of original *Tourenbuch* versions) and **Jörg Brutscher** / `sandsteinklettern.de` (Elbsandstein summit geolocations).
  - Consolidated documentation images under `docs/assets/` (retiring `screenshots/`), shortened `README.md` into a project overview, removed Firebird 2.1 from mandatory prerequisites in `SETUP.md`, and extracted all technical Firebird 2.1 migration instructions into `MIGRATION.md`.
  - Added automated Markdown linting (`markdownlint-cli2`, excluding `openspec/**`), offline internal link/anchor verification, VitePress dead-link build checks, and GitHub Pages deployment in `.github/workflows/docs.yml`.

### Fixed

- Added initial logbook owner (`NUTZER`) setup flow for empty databases in the backend API (`POST /api/nutzer`) and web UI (#79):
  - `POST /api/nutzer` (`{"PERSON": <person_id>}`) promotes an existing `PERSONEN` row to the initial `NUTZER` record (HTTP `201`, populating `AVATAR = 'F'` when present), guarded by `NUTZER`/`PERSONEN` schema integrity (`503`), single-owner conflict protection (`409`), and person existence (`404`), while keeping `GET /api/owner` read-only for future multi-user support (#34).
  - The **Persons** (`/personen`) tab displays an inline setup notice when no owner is set, a **Set as logbook owner** action in person detail, and a **Set as logbook owner** checkbox in `+ Person` (pre-checked only when `PERSONEN` is empty), refreshing all owner-scoped views immediately without a reload.
  - Added a compact, session-dismissible ownerless notice in the main layout (suppressed on `/personen`, during loading, and on errors) and an active owner row (or setup link) in the **Database** (`/datenbank`) status card in German and English.

## [1.0.0] - 2026-12-29

### Added

- Prebuilt Windows 11 release package (`tblight-<tag>-win64.zip` + `.sha256`), thin subcommand CLI (`tblight.py` / `tblight.cmd`), and automated GitHub Releases workflow (`.github/workflows/release.yml`, #9):
  - Bundles prebuilt static `frontend/dist/` assets (no Node.js runtime) with the official PSF-signed Python 3.12.10 Windows embeddable package (SHA-256 verified) and prebuilt `win_amd64` wheels for `requirements.txt` inside an isolated `runtime/` directory configured via `python312._pth`.
  - Double-clicking `tblight.cmd` (or running `tblight serve`) binds `127.0.0.1:8000` with auto-reload disabled (avoiding Windows Firewall prompts), auto-opens the default browser once listening, detects an already-running Tourenbuch light instance to open a browser tab cleanly, and reports actionable `--port` guidance on unrelated port conflicts.
  - Resolves `TB6.sqlite` with upgrade-safe precedence (`--db` / `TB_DB_PATH` > portable `TB6.sqlite` next to `tblight.cmd` > `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite`), never ships a pre-created `TB6.sqlite` inside the release archive, and atomically initializes an empty 47-table canonical database on first packaged launch while continuing to fail fast on explicit missing paths and direct `py app.py` runs.
  - Exposes thin CLI subcommands (`serve`, `init`, `backup`, `catalog`, `clean`, and Firebird 2.1 migration tools `restore-fdb`, `migrate`, `validate`) via isolated subprocesses using the bundled Python runtime while keeping `app.py` strictly decoupled from migration modules.
  - Tag-triggered release workflow (`v*`, plus manual `workflow_dispatch` dry runs) gates publication on full backend/frontend checks, verifies embeddable Python SHA-256, runs an end-to-end Windows smoke test against an isolated `LOCALAPPDATA` and hostile `PYTHONPATH`, and publishes release notes extracted from `CHANGELOG.md`.
- Standalone starter catalog package builder and Brutscher DB coordinate enrichment CLI (`starter_pkg.py`, #45, #65):
  - Fetches and caches sector-level summit geolocations from `db-sandsteinklettern.gipfelbuch.de` (`jsongebiet.php`, `jsonteilgebiet.php`, `jsongipfel.php` only, with ISO-8859-1 `land=` encoding, polite throttling, configurable `--app-id` defaulting to `tblight`, and offline cache reuse).
  - Decodes Brutscher DB payloads (`"null"`, underscores, HTML numeric entities, legacy Czech escapes), filters non-climbing POIs (`G/M/B/S/A/H/N`), deterministically matches summits within mapped areas with reviewed overrides (`starter_overrides/saechsische-schweiz.json`), validates WGS84/regional bounding-box plausibility (rejecting `(0,0)`, swapped, or out-of-region pairs), and generates per-area coverage and provenance reports.
  - Builds verified `public`-profile `.tblight.zip` starter archives (with `sandsteinklettern.de` / Jörg Brutscher attribution and `.sha256` checksum), optionally emits a minimal summit-only `.tblight.json` coordinate overlay for local `TB6.sqlite` backfill (`catalog_pkg.py import --mode fill-missing`), and gates publication with an end-to-end fresh `init_db.py` import and privacy/schema/idempotency check (`starter_pkg.py verify`).
  - Published the verified Elbsandstein (`Sächsische Schweiz`) starter catalog (`13` areas, `1,132` summits with `1,121` verified WGS84 coordinates / `99.03%` coverage, `14,093` routes) as a standalone GitHub Release asset (`catalog-elbsandstein-v1`) outside Git.
- Versioned JSON catalog package format (`.tblight.json` / `.tblight.zip`), sanitized CLI export/validation (`catalog_pkg.py`), and additive catalog import/merge engine across CLI, HTTP API (`POST /api/catalog/import/preview`, `POST /api/catalog/import`), and the **Database** (`/datenbank`) tab (#44):
  - Exports PK-independent hierarchical catalog slices (`--region`, `--area`, `--summit`) under strict per-entity field allowlists (`public` default stripping notes and copyrighted guidebook fields; `share` preserving non-private notes/descriptions), omitting personal tables, `PRIVAT = 'T'` subtrees, and internal GUIDs (`WEG_GUID`, `GIP_GUID`).
  - Encodes open lookups (`LAND`, `SKALEN`, `GESTEINE`) by readable name/code with automatic local row creation on import (without strict `LAND.NKZ` validation) and validates fixed built-in reference vocabularies against `seed_reference.sql`.
  - Supports read-only dry-run preview and single-transaction merge in three conflict modes (`add-only`, `fill-missing` default, `update-metadata`), preserving local `NOTIZ` and all personal ascents, preserving/appending `POSNR` sibling order, resolving `WEGE.VAR_ZU` variants and `MSL`/`VA..VS` data, and creating an automatic rolling `<db>.previous` pre-import backup serialized alongside full-database restore.
  - Database view (`/datenbank`) adds a dedicated **Catalog Import** card separated from full-database SQLite Restore, enforcing preview-before-apply with automatic stale-preview clearing on file or mode change, localized DE/EN summaries and warnings, and immediate view refresh.
- Route creation and route editing now include independent route-type selection and a shared collapsible **Alpin / Mehrseillänge** (**Alpine / Multi-pitch**) form section with opt-in on any route, non-binding hints on alpine summits, decimal-comma/dot hour inputs, `A0`..`A5` aid grades, preserved unchanged legacy values, explicit confirmed sole-row removal (distinct from collapsing), and manual confirmed deletion of individual duplicate `MSL` records in route detail with automatic cross-view indicator refresh; per-pitch tables and multi-pitch statistics remain separate (#31).
- Route detail now renders one collapsible **Alpin / Mehrseillänge** (**Alpine / Multi-pitch**) section when `MSL` exists or `TYP = 10`, showing route type, pitches, meters, stored decimal-hour times, UIAA/obligatory/aid grades (preserving `A0` and unresolved IDs), pitch breakdown, multiline notes, and conflicting duplicate records. Compact multi-pitch/alpine/conflict indicators now appear inline across the geographic tree, flat route list, summit routes, flat ascents, climbing-day ascents, and ascent detail from set-based summaries without per-row detail fetches (#31).
- Route-scoped duplicate multi-pitch resolution (`DELETE /api/wege/{id}/msl/{msl_id}`) deletes one chosen conflicting `MSL` row atomically when multiple `MSL` rows exist for that route, preserving route type, remaining `MSL` rows, and ascents; route and hierarchy deletion continues cascading all supported `MSL` rows while safely refusing nonempty unsupported legacy `SL`/`SLBEGEHUNGEN` dependents even with `force=true` (#31).
- Route detail (`GET /api/wege/{id}`) now exposes resolved route type (`TYP_TEXT`) and lossless route-level multi-pitch metadata (`msl` states `unavailable`, `absent`, `single`, and `conflict`), paired with a typed `GET /api/gradeuiaa` lookup and atomic nested `msl` create/update/clear/remove support on `POST`/`PUT /api/wege` (#31). Route type stays independent of multi-pitch data, aid grade `0` (`A0`) and untouched legacy decimal-comma times are preserved, edited decimal-hour times normalize to dot notation, duplicate records return HTTP 409 on MSL edits without blocking ordinary route edits, and missing optional schema only affects MSL writes.
- Climbing-day ascents and saved rope-team members now support persisted drag-and-drop. Participant drafts can be reordered without writing until Save; saved-team reordering preserves participant IDs and metadata (#23).
- Geographic parent-child tables and flat route results now support handle-based sibling reordering without altering unrelated tables or submitting filtered/page-only permutations (#23).
- Geographic tree siblings now expose accessible drag handles and drop indicators. Reordering persists relative to same-scope anchors; countries/groups remain alphabetical, and failures preserve committed order and selection (#23).
- Historical ascents without a valid exact date clearly disable editing while retaining safe deletion. Uncertain exact dates stay locked; notes/team edits preserve historical date/source metadata (#23).
- Ascent forms offer Today, Last used date, and Repeat last rope team. Successful choices are shared across route/day entry points until reload; repeated teams omit notes and manual grades (#23).
- Ascents can now be logged from route or climbing-day detail and edited or safely deleted through their existing detail links. Both entry points share date, route, numbering, note, and rope-team validation; writes refresh related views and preserve draft protection (#23).
- Geographic detail panes now require recoverable two-step deletion confirmation and select a surviving parent afterward. Unsaved edit/create drafts are protected during pane closing, replacement, navigation, browser Back/Forward, and unload; pending writes cannot be discarded, and read-query refetch failures no longer unmount drafts (#23).
- Route detail editing now exposes scalar metadata, both guidebooks, and all seven attribute collections with raw-ID selection and explicit clearing. Parent summit choices are paginated and unfiltered by route content; unresolved values and untouched collections remain preserved (#23).
- Summit detail editing now covers descriptive metadata, coordinates, ratings, flags, area/group choices, and recurring closure dates. Area changes require explicit handling of incompatible groups; inline group creation retains the summit draft and survives cancellation. Day/month controls reject leap day and preserve untouched legacy bounds (#23).
- Country, region, area, and summit-group detail panes now support inline metadata editing with unfiltered parent choices, preserved zero/unresolved ratings, explicit nullable-field clearing, and warnings for occupied group moves; compatible filters and selected IDs remain intact (#23).
- Geographic explorer creation actions add countries at root and regions, areas, groups, summits, and routes from their parent detail pane. Forms prefill parent/group context, retain failed drafts, and select saved records while explaining exclusion by active filters (#23).
- Unfiltered geographic trees and country lookups now include empty countries, regions, areas, groups, and summits so fresh databases can be populated. Geographic scope preserves empty branches; search, grade, and resolved owner-only filters still prune by matching routes (#23).
- Hierarchy deletion cleans only target-typed tags and source keys, refuses unknown foreign-key dependents even when forced, and handles large subtrees with bounded SQL parameters (#23).
- Country, region, area, and summit-group deletion APIs report descendant counts before confirmation and atomically delete the selected subtree, including route attributes and multi-pitch data; surviving variant links are cleared while unrelated persons, day notes, and hierarchy records remain intact (#23).
- Six typed sibling/day/participant reorder APIs accept before/after anchors, validate complete scopes, preserve IDs/metadata and hidden siblings, and persist positions atomically; cross-scope/self/missing targets are rejected (#23).
- Positioned hierarchy records and ascents now append last on creation or parent/group/day changes, including hidden or null-position siblings; rope-team creation follows submitted list order, and ordinary edits retain stored order (#23).
- Ascent writes derive participant lead flags from role metadata and omitted ascent grades from route/style (base, o.U., or RP with base fallback); explicit valid grade overrides and participant notes are preserved (#23).
- Ascent writes support historical numbering (`GEZ`, unset or 1..99) and stored position; optional-field updates preserve notes, positions, uncertain-date/TB5 metadata, and omitted rope teams while dates remain strict ISO (#23).
- Route writes atomically replace any supplied requirement, character, suitability, information, location, inclination, and protection collections using stable lookup IDs; omitted collections remain unchanged, empty collections clear memberships, and duplicate/invalid IDs roll back the entire edit (#23).
- Route scalar writes now cover jump/original grades, protection and aspect, flags/status, first-ascent fields, and both guidebooks' ratings/grades; edits preserve omitted fields and source keys, including valid zero protection (#23).
- Summit writes now cover optional groups, child-friendliness, notable/marked flags, status, and recurring closure bounds; omission-preserving edits retain source metadata and reject area/group mismatches unless membership is explicitly cleared or replaced (#23).
- Country and region create/update APIs with complete detail responses, validated names/country codes/flags/parents, nullable region country, and omission-preserving metadata updates (#23).
- Area and summit-group create/update APIs validate parents, rock/scale/quality lookups, preserve omitted fields and zero ratings, and support explicit nullable-field clearing (#23).
- Validated region/area re-parenting and atomic summit-group moves preserve descendant IDs and metadata, moving member summits into the group's destination area without detaching routes or ascents (#23).
- Edit-ready geographic details expose stored positions, country typical and area marked flags; route attribute memberships include stable lookup IDs and positions while retaining existing labels (#23, API groundwork).
- Typed read-only edit dropdown APIs cover rock types, scales, quality, protection, jump grades, aspect, closure status, guidebook ratings, all seven route attributes, and area-scoped summit groups; binary symbols are excluded and missing optional lookups return empty collections (#23, API groundwork).
- Upper hierarchy and summit read-detail metadata parity (#38):
  - Region/area/group notable flags, area/group ratings, group/summit child-friendliness hints, and summit alternate name/type, quality, coordinates, and notable/marked/private flags; valid zero ratings and coordinates remain visible while empty fields stay hidden.
  - Recurring summit closure bounds display localized day/month intervals, including partial and year-crossing ranges; unknown positive status still shows a warning. APIs preserve raw metadata/area rock and scale IDs and support missing optional columns/lookups.
  - Live personal summit discovery ordinals and successful ascent counts; repeated climbs do not inflate summit ordinals, and undated successes count without inventing a discovery date.
- Ascent read-detail and list metadata parity (#53):
  - Historical route ascent numbering (`GEZ`), read-only uncertain-date text (`DU_TEXT`), and notes attached to the correct rope-team member; empty note columns and absent numbering remain hidden.
  - Live personal successful-ascent and cumulative lead counters in date/day-position order, excluding attempts, foreign records, and undated ascents.
  - Distinct original route grades in flat and day rows (for example `IV [4-]`), suppressing duplicates without changing filters, ordering, or navigation.
- Full TB6/TB7 `WEGE` route metadata parity in `WegDetailPanel`, `GET /api/wege/{id}`, and inline route rows (`WegeTree`, `WegeList`, `GipfelDetailPanel`) (#30):
  - Surfaced alternate route name (`NAME2`), jump grade (`GRDSP` via `GRDSPRUNG`), overall protection rating (`SI`, preserving `0 = ±`), guidebook ratings (*Standardführer* `*_HEINI` and *Kompaktführer* `*_KKF` including warnings `!`, stars/classic `°`, and grade deviations), compass aspect (`AUSRICHTUNG`), sun/shade (`VL`/`LAGE`), suitability (`VE`/`E`), rock condition (`VI`/`INFO`), guidebook route number (`NR`), first-ascent text (`EB_TEXT`), personal route note (`NOTIZ`), active closure warning badge (`STATUS > 0`), and notable/marked/private flags (`B`/`X`/`PRIVAT`) while keeping empty fields hidden in read mode.
  - Added bidirectional clickable variant links (`parent_weg` via `WEGE.VAR_ZU` and child `varianten`) to jump directly between parent routes and variants in the hierarchy explorer.
  - Added inline jump grades (`2 / II`, standalone `3`) and bracketed original grades (`IV [4-]`, omitting duplicates) across the route tree, flat route list, and summit detail routes table via a shared `<RouteGrade>` component.
- Dedicated **Personen** / **Persons** navigation tab (`/personen`) with full `PERSONEN` CRUD (prerequisite for `#23` and `#3`) (#33):
  - Enriched `GET /api/personen` (backward-compatible) with `LAST_DATUM`, `IS_OWNER`, `IS_SEILPARTNER`, and `IS_NUTZER`, and added `GET /api/personen/{id}` returning person metadata, owner-scoped shared climbing summary statistics (successful ascents, lead/follow split, attempts, active date span, highest grade, top areas), and newest-first shared ascents (returning HTTP 200 `{}` when missing).
  - Added `POST /api/personen`, `PUT /api/personen/{id}`, and `DELETE /api/personen/{id}` guarded by `PERSONEN` primary-key schema checks, validating at least one of `NAME` or `VORNAME` and ISO `YYYY-MM-DD` dates (`GEB`/`GEST`), unconditionally refusing deletion of `NUTZER`-linked persons with HTTP `409`, and performing two-step `SEILSCHAFT` deletion (`force=true`) that preserves `BEGEHUNGEN` for remaining rope-team members.
  - Responsive split master-detail UI with URL-addressable search (`?q=`), *"Nur meine Seilpartner"* / *"Only my rope partners"* filter toggle (`?partners=1`, off by default so newly created persons remain visible immediately), sort selector (`Name`, `Begehungen`, `Zuletzt geklettert`), clickable shared ascents opening `BegehungDetailPanel` (`?beg=<id>`) or linking to routes in `/wege`, and in-place `+ Person` creation, inline editing, and confirmed deletion.
- End-to-end type-safe API contract between the FastAPI backend and React + TypeScript 7 frontend (#10):
  - Added explicit Pydantic response models (`api_models.py`) wired onto all `/api/` endpoints in `app.py` (including discriminated-union tree responses, enumerated `level` parameters, and binary OpenAPI media types for `/api/backup`), preserving existing payloads and HTTP 200 `{}` missing-detail behavior.
  - Added offline OpenAPI 3.1 schema export (`scripts/export_openapi.py`, no server or database file required) and build-time TypeScript code generation (`openapi-typekit`) paired with a typed `fetch` client (`openapi-typekit-fetch`), replacing hand-written API interfaces so backend/frontend contract drift fails `typecheck` and CI automatically.
  - Updated setup scripts and GitHub Actions CI to export the OpenAPI schema once (`test` uploads the artifact; `frontend` downloads it and runs codegen without installing Python) while keeping all generated files git-ignored.
- Temporal drill-down of ascents (`Year → Month → Day`) under `/begehungen` with clean path URLs (`/begehungen`, `/begehungen/{year}`, `/begehungen/{year}/{month}`, `/begehungen/{year}/{month}/{day}`), lazy collapsible 3-level tree, interactive timeline breadcrumb, responsive split detail pane, and *Tree | List* toggle (`?view=list`) preserving legacy `/begehungen?jahr={year}` links (#4):
  - Default-on *"Only my ascents"* (*Nur meine Begehungen*) toggle across both Tree and List modes; unchecking (`?all=1`) includes non-owner/historical records visibly marked as *fremd* / *other*.
  - Offline GitHub-style calendar heatmap on the Year detail pane (52/53 weeks × 7 weekdays, 5 intensity levels, localized month/weekday labels via `Intl.DateTimeFormat`, clickable active days navigating directly to the Day view).
  - Day detail pane listing ascents chronologically by `BEGEHUNGEN.POSNR` (`NULL`s last, then `ID`) alongside inline creation, editing, and deletion of personal day notes (`TAGESNOTIZ`) backed by `POST`/`PUT`/`DELETE /api/tagesnotizen` and new read endpoints `GET /api/begehungen/tree` and `GET /api/begehungen/zeit/{year}[/{month}[/{day}]]`.
- Live Lead / Follow / Attempts breakdown computed from `SEILSCHAFT` joined to `BEGART.V` (without relying on stale `COUNT_GIPFELBEST`): displayed on temporal bucket counts and in `/statistik` (`GET /api/stats` adds `N_LEAD`, `N_FOLLOW`, `N_ATTEMPTS` in `summary` and stacked Lead + Follow series with legend on *Ascents per year* and *Grade distribution*) (#13).
- Atomic online SQLite backup and safe validated full-database restore across CLI (`backup_db.py backup` / `restore`), REST API (`GET /api/backup/status`, `GET /api/backup?format=zip|sqlite`, `POST /api/backup/restore`), and a new **Datenbank** / **Database** web UI tab (`/datenbank`) (#43):
  - Creates corruption-safe snapshots using SQLite's online backup API (`sqlite3.Connection.backup()`) as `.sqlite.zip` (with `manifest.json` timestamp, table/record summary, and SHA-256 checksum) or raw `.sqlite`.
  - Validates restore candidates (`stage -> validate -> .previous -> promote`: magic-byte detection, safe ZIP extraction with size cap `TB_MAX_BACKUP_BYTES`, manifest SHA-256 check, `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, and core PK/FK schema integrity), automatically snapshots the active database to rolling `<db>.previous`, atomically replaces it, and resets cached backend schema-integrity state.
  - Web UI requires explicit confirmation via an accessible warning dialog clearly stating that full-database restore replaces both catalog and personal logbook data, and immediately refreshes cached views after restore.
- Firebird-free SQLite database bootstrap (`init_db.py`) from committed canonical schema (`schema/schema.sql`, 47 runtime tables + 40 secondary indexes) and UTF-8 reference lookup seed (`schema/seed_reference.sql`, 27 static lookup tables), supporting optional initial logbook owner creation, overwrite protection (`--force`), atomic staging, and `--help` (#41).
- Standalone migrated-database cleanup CLI (`clean_db.py`) to prune 62 non-canonical legacy staging, report, trigger-cache, and TB6 desktop tables down to the 47 canonical runtime tables with `--dry-run`, `--output`, `--in-place` (saving `<db>.previous` before atomic replacement), `VACUUM` + `ANALYZE`, and `--help` (#41).
- Developer guide (`DEVELOPMENT.md`) documenting non-destructive testing of fresh and cleaned canonical databases via `TB_DB_PATH`, test/lint workflows, and canonical schema maintenance (#41).
- Non-modal split master-detail layout in the unified geographic hierarchy view (`/wege`) supporting inspection of every level (`Land`, `Region`, `Gebiet`, `Gipfelgruppe`, `Gipfel`, `Weg`) alongside the tree or list on wide viewports (with a slide-over drawer fallback on narrow viewports), backed by new `GET /api/laender/{id}`, `GET /api/regionen/{id}`, `GET /api/gebiete/{id}`, and `GET /api/gipfelgruppen/{id}` detail endpoints (#2).
- Interactive filter breadcrumb (`All › Land › Region › Gebiet › [Gipfelgruppe] › Gipfel › Weg`) and URL-addressable selection (`?sel=<level>:<id>`, keeping legacy `?weg=<id>` links working) with browser Back/Forward history across hierarchy drill-down steps (#2).
- *"Only my ascents"* (*Nur meine Begehungen*) filter toggle in `/wege` (`?mine=1`, backend `only_mine=true` on `GET /api/wege` and `GET /api/wege/tree`), scoped to the active `NUTZER` and including both successful ascents and attempts (#2).
- Lazy collapsible geographic hierarchy tree in the *Wege* view (`Land → Region → Gebiet → [Gipfelgruppe] → Gipfel → Wege`) with a *Baum | Liste* (*Tree | List*) toggle, cascading *Land* / *Region* / *Gebiet* filters, and backing `GET /api/laender` and `GET /api/wege/tree` endpoints.
- Route quality (`QW`) column in the *Wege* list table and route rows in the *Wege* tree.
- Original grade (`GRDO`) with its area's grading scale (`SKALEN`) in the route detail panel when present.
- The web UI is available in German and English. It starts in the browser's language (German if the browser prefers neither) and has a *DE | EN* switch in the header that changes the language instantly and is remembered for later visits. Names, tags, grades and other logbook data are shown as stored in either language.
- The app now knows whose logbook the database is: the person linked to TB6's database user record (`NUTZER`). The new endpoint `/api/owner` returns that person.
- Route details mark ascents that aren't the owner's (for example historical first ascents) as *fremd*. Clicking any ascent there opens its details.
- The ascent list tags the owner's attempts with *Versuch*, and the person filter shows how many successful ascents each person shares with the owner.
- New web UI built with React, TypeScript and Vite, replacing the hand-written page. It has the same four views (*Gebiete & Gipfel*, *Wege*, *Begehungen*, *Statistik*) and is still served by `py app.py` on one address.
- Every screen has its own URL: filters, page numbers and open detail panels are part of the address, so reload, bookmarks, shared links and the browser's Back/Forward buttons work (Back closes an open detail panel).
- Failed data requests show an error message with a *retry* button instead of an empty page.
- The web UI works without internet access; the chart library is bundled instead of loaded from a CDN.
- `py app.py --api-only` starts only the API (for frontend development with `npm run dev`).
- Write API endpoints in `app.py` for creating, updating, and safely deleting `GIPFEL`, `WEGE`, and `BEGEHUNGEN` (with `SEILSCHAFT` rope-team entries managed atomically in a single transaction), plus read-only lookup endpoints (`/api/begart`, `/api/begstil`, `/api/gipfeltypen`, `/api/wegetypen`).
- Two-step foreign-key-aware delete safety: `DELETE` on `GIPFEL`, `WEGE`, and `BEGEHUNGEN` checks dependent child records first and returns HTTP `409 Conflict` with per-table counts unless explicitly confirmed with `force=true` (atomic bottom-up cascade).
- Startup/per-DB-path SQLite `PRAGMA` integrity guard in `app.py`: write endpoints return HTTP `503` against older un-constrained `TB6.sqlite` files while read endpoints remain operational; DB path is now configurable via `TB_DB_PATH` / `app.state.db_path`.
- Database-enforced SQLite schema integrity in `migrate_to_sqlite.py`: emits Firebird `PRIMARY KEY` (`INTEGER PRIMARY KEY`), `FOREIGN KEY ... ON DELETE RESTRICT`, `NOT NULL`, and literal `DEFAULT` constraints into migrated SQLite DDL and verifies `PRAGMA foreign_key_check` after bulk load.
- Escalated migration local-write conflict gate: `compare_sqlite_delta` now performs full-table SQLite-native modified-record diffing (removing the 500-row blind spot on large core tables and catching concurrent Firebird+SQLite ID collisions); any accepted-only (`deleted`) or `modified` rows trigger a prominent warning requiring explicit `overwrite` (default: stop).
- Isolated pytest suites (`test_app_api.py`, `test_migration_delta.py`) and GitHub Actions PR CI workflow (`.github/workflows/ci.yml`) requiring no Firebird installation or committed `TB6.sqlite`.
- `fdb_restore.py`: CLI utility to restore a `TB*.fbk.zip` Firebird backup archive to `TB6DATENBANK.FDB`. Auto-discovers backup files, offers to back up any existing database before overwriting, and applies the correct `gbak` charset flags for TB6 archives.
- Migration delta gate: after fidelity validation passes, `migrate_to_sqlite.py` now compares the candidate against the accepted `TB6.sqlite` (new records, deleted records, modified records, and retroactive BEGEHUNGEN date anomalies) and requires explicit user confirmation before promoting. First migration (no accepted database present) skips the gate automatically.

### Changed

- Geographic tree branches, parent-detail children, and flat routes now follow stored sibling positions (nulls last, ID tie-breaker), keeping countries/groups alphabetical and flat routes grouped by hierarchy. Ascent lists remain newest-date-first with stored day order, and participants use stored order (#23).
- Renamed the application from *Tourenbuch 6* to **Tourenbuch light** in the web UI (browser tab title and header brand), backend OpenAPI/CLI metadata, and documentation (#32).
- Unified the separate *Gebiete & Gipfel* (`/gebiete`) and *Wege* (`/wege`) views into a single *Gebiete & Wege* / *Areas & routes* geographic hierarchy explorer (now the default route for `/`), reducing the header to three tabs while keeping `/gebiete` and `/gebiete/{gebietId}` bookmarks working via automatic redirects (#2).
- Numbers follow the UI language: `3.279` in German, `3,279` in English. The statistics summary now groups digits too, and area cards say *1 Weg* instead of *1 Wege*.
- Statistics only count the owner's successful ascents, as TB6 does: historical first ascents by other people and the owner's attempts are left out. The first year is no longer 1886, and the owner no longer appears as their own top rope partner.
- The ascent list only shows the owner's ascents, including attempts. Ascent counts on summits, routes and persons only count the owner's successful ascents. Databases without a `NUTZER` record behave as before.
- **BREAKING:** setup now requires **Node.js 24 LTS or newer**. `scripts/setup_env.ps1` / `scripts/setup_env.sh` check the Node.js version, install the frontend dependencies from the lockfile and build the web UI. `py app.py` stops with instructions when the UI build is missing.
- The *Top Seilpartner* and *Meistbesuchte Gebiete* charts now show their bars (they were empty before), and numbers use German formatting throughout.
- Documentation consistency pass across README.md, SETUP.md, and MIGRATION_FIDELITY.md:
  - README now links to MIGRATION_FIDELITY.md, lists all five environment variables with defaults, and describes the candidate→accepted promotion flow and `TB6.sqlite.previous` rollback artefact.
  - SETUP.md canonical command sequence now starts with `fdb_restore.py` (step 0).
  - MIGRATION_FIDELITY.md code fences corrected from `powershell` to `bash`.
  - All command examples use `py` (Windows-canonical) consistently.

### Fixed

- Catalog package import (`catalog_pkg.py`) now disambiguates multiple routes on the same summit that share a legacy `KEY_BDB` or `KEY_TT` by exact normalized route name before applying fallback selection, keeping re-imports strictly idempotent (#44, #65).
- Statistics now accept climbing partners without a first or last name, using null-safe trimmed display names without changing counts or owner filtering (#63).
- Preserved legacy summit-list reads when optional group membership is absent, and corrected stored-order SQL interpolation in ownerless person detail reads (#23).
- Hardened frontend static-file serving in `app.py` (`frontend()`) to lexically normalize and enforce strict build-root containment (`os.path.normpath` + trailing separator) before any filesystem access, reject embedded null bytes, escaping symlinks, sibling-prefix paths, and normalized missing assets under `/assets/` with HTTP `404`, and restricted `.github/workflows/ci.yml` to least-privilege `permissions: contents: read` (resolving all 5 CodeQL code-scanning alerts, #50).
- Missing-database safety in `app.py`: read connections now open in read-only URI mode (`?mode=ro`) after checking file existence so a missing `TB6.sqlite` never silently creates a 0-byte file; API requests return HTTP `503` and `py app.py` startup fails fast with actionable instructions pointing to `py init_db.py`, plus enriched `py app.py --help` output documenting `TB_DB_PATH` (#41).
- Missing SQLite secondary indexes on foreign-key and hot query paths: `migrate_to_sqlite.py` now emits deterministic secondary indexes for all migrated foreign keys plus targeted query-path/covering indexes (`WEGE(GRDX)`, `BEGEHUNGEN(DATUM)`, `SEILSCHAFT(PERSON_ID, VERSUCH, BEGEHUNG_ID)`, and `VC`/`VS`/`VA`/`VN(WEG_ID, <tag>)`) and runs `ANALYZE` after bulk load, eliminating full table scans across core endpoints (#26).
- Area search placeholder in the *Gebiete & Gipfel* view now reads *Gebiet…* / *Area…* to match its area-name-only search behavior (#15).
- Route details now return and display the Saxon *ohne Unterstützung* (`o.U.`, `GRAD_OU_TEXT`) and *Rotpunkt* (`RP`, `GRAD_RP_TEXT`) grades from `/api/wege/{id}`, and fix the misleading "Onsight" label to *Ohne Unterstützung (o.U.)* / *Without support (o.U.)* (#17).
- Route quality (`WEGE.QW`) now uses TB6's distinct monotonic `Q` scale (`--`, `-`, `~`, `★`, `★★`, `★★★`) instead of showing three stars for both `0` and `1` (#16).

### Removed

- The legacy vanilla JS web page (`static/index.html`, `static/app.js`, `static/style.css`) and its `/static` URL.

[Unreleased]: https://github.com/xtough/tblight/compare/v1.2.0...HEAD
[1.2.0]: https://github.com/xtough/tblight/compare/v1.1.0...v1.2.0
[1.1.0]: https://github.com/xtough/tblight/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/xtough/tblight/releases/tag/v1.0.0
