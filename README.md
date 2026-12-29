# Tourenbuch light

[![CI](https://github.com/xtough/tblight/actions/workflows/ci.yml/badge.svg)](https://github.com/xtough/tblight/actions/workflows/ci.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/xtough/tblight/badges/coverage.json)](https://github.com/xtough/tblight/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/xtough/tblight)](https://github.com/xtough/tblight/releases/latest)
[![License: BSD-3-Clause](https://img.shields.io/badge/License-BSD_3--Clause-blue.svg)](LICENSE)

**Tourenbuch light** is a lightweight, SQLite-backed web application and unofficial reverse-engineering / data-migration reimplementation of the 2012-era *Tourenbuch VI* climbing logbook application.

Reference source page:

- <http://www.gipfelbuch.de/tourenbuch/>

![Tourenbuch light — Statistics view](screenshots/tblight-statistics.png)

## Project Scope

- Self-contained prebuilt Windows 11 release package (`tblight-<tag>-win64.zip`, no Python or Node.js required; see Quick Start below) and thin subcommand CLI (`tblight.py` / `tblight.cmd`)
- Firebird-free canonical SQLite database bootstrap (`init_db.py`), migrated-database cleanup (`clean_db.py`), and atomic SQLite backup & validated restore (`backup_db.py`, `/api/backup/*`, `/datenbank`)
- Firebird 2.1 to SQLite migration tooling (`fdb_restore.py`, `migrate_to_sqlite.py`)
- Read/write API and a web UI (React single-page app) for browsing and analysis
- Migration fidelity validation and promotion gate

## Quick Start (Windows 11 Prebuilt Release)

End users on Windows 11 do **not** need to install Python or Node.js (only **Firebird 2.1** if migrating an existing Tourenbuch VI backup):

1. Download `tblight-vX.Y.Z-win64.zip` (and optionally `tblight-vX.Y.Z-win64.zip.sha256`) from [GitHub Releases](https://github.com/xtough/tblight/releases).
2. Extract the archive to any folder and double-click **`tblight.cmd`**.
   - **First launch note (Windows SmartScreen)**: Downloaded `.cmd` archives carry Windows' Mark of the Web and may show a one-time SmartScreen prompt — choose **More info -> Run anyway**. The bundled `runtime\python.exe` is officially signed by the Python Software Foundation.
3. On first start, `tblight.cmd` automatically initializes an empty canonical SQLite database, starts the local backend on `http://127.0.0.1:8000`, and opens your default web browser.
   - Keep the console window open while using the app; close it (or press `Ctrl+C`) to stop cleanly.
   - Double-clicking `tblight.cmd` again while Tourenbuch light is already running simply opens a new browser tab.
   - To enable personal filters (*"Only my ascents"*), lead/follow statistics, summit progress, and day notes on a fresh database, open the **Persons** (`/personen`) tab (or follow the first-run notice) to create yourself with **Set as logbook owner** enabled or promote an existing person.
   - To start with pre-populated climbing areas (such as *Sächsische Schweiz*), download a standalone `.tblight.zip` starter package from GitHub Releases and import it on the **Database** (`/datenbank`) tab.

### Database Location & Safe Upgrades

The release archive never includes a pre-created `TB6.sqlite` file, so extracting a new version never overwrites your logbook. Database path resolution follows this precedence:

1. Explicit `--db <path>` flag or `TB_DB_PATH` environment variable (fails fast if missing; never silently creates a file at a typoed path).
2. **Portable mode**: if a `TB6.sqlite` file exists directly next to `tblight.cmd`, that file is used.
3. **Default (upgrade-safe)**: `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` — stays outside OneDrive-synced `Documents\` and is automatically reused when you extract a newer release into a new folder.

### Packaged CLI Subcommands (`tblight.cmd`)

Run `tblight.cmd` from PowerShell or Command Prompt to access maintenance and Firebird 2.1 migration tools using the bundled Python runtime:

```powershell
# Start server on a custom port without opening a browser
.\tblight.cmd serve --port 8001 --no-browser

# Inspect all commands and options
.\tblight.cmd --help
.\tblight.cmd serve --help
.\tblight.cmd backup --help

# Migrate an existing Tourenbuch VI backup (requires Firebird 2.1 installed)
.\tblight.cmd restore-fdb "TB Sicherung.fbk.zip"
.\tblight.cmd migrate --tbbackup .\TB6DATENBANK.FDB
.\tblight.cmd clean --in-place
```

For contributor source builds (Windows, macOS, Linux), see [SETUP.md](SETUP.md) and [DEVELOPMENT.md](DEVELOPMENT.md).

## Starting from Scratch (No Firebird Required)

`init_db.py` creates a fresh canonical `TB6.sqlite` (47 runtime tables, 27 pre-seeded reference lookup tables, secondary indexes, and query-planner statistics) with zero Firebird dependency:

```bash
# create an empty canonical TB6.sqlite (refuses to overwrite an existing DB without --force)
py init_db.py

# optionally create the initial logbook owner in the same step
py init_db.py --owner-first-name "Ada" --owner-last-name "Lovelace" --owner-nickname "Ada"

# inspect all options
py init_db.py --help
```

If you initialize an empty database without `--owner-*` flags, you can set up the initial logbook owner (`NUTZER`) directly in the web UI under **Persons** (`/personen`) — either by checking **Set as logbook owner** when creating a person or by clicking **Set as logbook owner** on an existing person — or via the REST API (`POST /api/nutzer` with `{"PERSON": <person_id>}`, returning HTTP `201` on initial setup and HTTP `409` once a `NUTZER` record exists; `GET /api/owner` stays read-only). The **Database** (`/datenbank`) status card also displays the active logbook owner or links directly to `/personen` when unset.

## Pruning a Migrated Database (`clean_db.py`)

`migrate_to_sqlite.py` migrates all 109 Firebird tables so `validate_migration_fidelity.py` can verify 1:1 fidelity. Once migrated, `clean_db.py` can optionally prune the 62 non-canonical legacy staging, report, trigger-cache, and TB6 desktop tables down to the 47 canonical runtime tables:

```bash
# inspect non-canonical tables and row counts without modifying anything
py clean_db.py --dry-run

# write a cleaned copy to a separate file
py clean_db.py --db ./TB6.sqlite --output ./TB6_clean.sqlite

# clean in place (saves a backup at TB6.sqlite.previous before replacing)
py clean_db.py --db ./TB6.sqlite --in-place

# inspect all options
py clean_db.py --help
```

## Backing Up and Restoring SQLite (`backup_db.py` & `/datenbank`)

`backup_db.py` creates corruption-safe online backups of the entire SQLite database (using `sqlite3.Connection.backup()`, safe even while `app.py` is running or WAL journals are active) and performs validated full-database restores following `stage -> validate -> .previous -> promote`:

```bash
# create a zipped online backup with manifest.json and SHA-256 checksum (default)
py backup_db.py backup --output ./TB6-backup.sqlite.zip

# create a raw .sqlite online backup
py backup_db.py backup --format sqlite --output ./TB6-backup.sqlite

# restore a backup (validates checksum, integrity_check, foreign_key_check, and core PK/FK schema;
# snapshots existing TB6.sqlite to TB6.sqlite.previous before replacing)
py backup_db.py restore --input ./TB6-backup.sqlite.zip --yes

# inspect all options
py backup_db.py --help
py backup_db.py backup --help
py backup_db.py restore --help
```

The same online backup and confirmed full-database restore workflow is also available in the web UI under the **Datenbank** / **Database** tab (`/datenbank`) and via the REST API (`GET /api/backup/status`, `GET /api/backup?format=zip|sqlite`, `POST /api/backup/restore`).

## Importing and Exporting Catalog Packages (`catalog_pkg.py` & `/datenbank`)

`catalog_pkg.py` exports sanitized climbing catalog slices into PK-independent versioned JSON packages (`.tblight.json` or `.tblight.zip` with `manifest.json` + SHA-256 checksum) and merges them additively into an existing `TB6.sqlite` without replacing personal ascents or local notes:

```bash
# export a sanitized public region slice (strips personal tables, PRIVAT='T' subtrees, notes, and guidebook fields)
py catalog_pkg.py export --region "Sächsische Schweiz" --output ./saechsische-schweiz.tblight.zip

# validate a catalog package against the strict field allowlist and checksum
py catalog_pkg.py validate --input ./saechsische-schweiz.tblight.zip --profile public

# preview an additive import without modifying the database
py catalog_pkg.py import --input ./saechsische-schweiz.tblight.zip --mode fill-missing --dry-run

# apply an additive import (snapshots TB6.sqlite to TB6.sqlite.previous first; modes: add-only | fill-missing | update-metadata)
py catalog_pkg.py import --input ./saechsische-schweiz.tblight.zip --mode fill-missing --yes

# inspect all options
py catalog_pkg.py --help
```

Additive catalog import with mandatory dry-run preview is also available in the web UI under the **Datenbank** / **Database** tab (`/datenbank`) and via the REST API (`POST /api/catalog/import/preview`, `POST /api/catalog/import`).

## Restoring a Firebird Backup

`fdb_restore.py` restores a `TB*.fbk.zip` backup archive to `TB6DATENBANK.FDB`.
Requires Firebird 2.1 `gbak` on PATH.

```bash
# auto-discover backup in current directory
py fdb_restore.py

# or specify a file explicitly
py fdb_restore.py "TB Sicherung 20260613_1207.fbk.zip"
```

The script will:

1. Prompt to back up any existing `TB6DATENBANK.FDB` before overwriting
2. Extract the `.fbk` from the ZIP to a temp file
3. Invoke `gbak` with the correct charset flags for TB6 archives
4. Clean up the temp file on success or failure

SYSDBA password is read from `ISC_PASSWORD` or `ISQL_PASSWORD` env vars, or prompted securely if neither is set.

## Usage

- Clone the tblight git repository to your machine
- Install the prerequisites: Python 3.11+, **Node.js 24 LTS or newer** (builds the web UI), and Firebird 2.1 client tools for migration
- Restore `TB6DATENBANK.FDB` from your Tourenbuch VI backup using `fdb_restore.py` (see above)
- Create the local Python environment named `tb`, install all dependencies and build the web UI:
  - PowerShell: `./scripts/setup_env.ps1`
  - bash/zsh: `./scripts/setup_env.sh`
- Activate the environment:
  - PowerShell: `.\\tb\\Scripts\\Activate.ps1`
  - bash/zsh: `source tb/bin/activate`
- Optionally set environment variables if defaults do not match your environment:
  - `TBBACKUP` — path to Firebird input file (default: `TB6DATENBANK.FDB` in repo root)
  - `TB_FIREBIRD_HOST` — Firebird host (default: `localhost`)
  - `TB_FIREBIRD_USER` — Firebird user (default: `SYSDBA`)
  - `TB_FIREBIRD_PASS` — Firebird password (default: `masterkey`)
  - `TB_ISQL_PATH` — explicit path to `isql` executable (default: resolved from PATH)
- Run `py init_db.py` to create a fresh `TB6.sqlite` without Firebird, **or** run `py migrate_to_sqlite.py` to migrate Firebird → SQLite and promote to `TB6.sqlite`
- Optionally set `TB_DB_PATH` to point `app.py` (and `init_db.py` / `clean_db.py` / `backup_db.py`) at a non-default SQLite file, and `TB_MAX_BACKUP_BYTES` (default `268435456` / 256 MiB) to adjust the restore upload/extraction size limit
- Run `py app.py` (see `py app.py --help`) to start the local server (API and web UI); startup exits cleanly with instructions if the database file is missing
- Open your browser on <http://localhost:8000>

The web UI starts in your browser's language if it is German or English, and in German otherwise. Switch the language with the *DE | EN* buttons at the right of the header; the choice is remembered in this browser.

A prebuilt package that doesn't need Node.js is planned (see issue #9). Until then, the web UI is built locally from source by the setup script.

### Geographic Write API

The backend supports creating (`POST /api/<resource>`) and updating (`PUT /api/<resource>/<id>`) countries, regions, areas, and summit groups. Responses contain complete detail data (201 for create, 200 for update). Interactive API documentation is available at <http://localhost:8000/docs>.

| Resource | Required fields | Optional metadata |
| --- | --- | --- |
| `laender` | `LAND`, `NKZ` | `TYPISCH` |
| `regionen` | `REGION` | `LAND_ID`, `NAME2`, `B`, `NOTIZ` |
| `gebiete` | `GEBIET`, `REGION_ID` | `NAME2`, `GESTEIN`, `SKALA`, `Q`, `B`, `NOTIZ` |
| `gipfelgruppen` | `GRUPPE`, `GEBIET_ID` | `QGR`, `KINDFGR`, `B`, `NOTIZ` |

Names and country codes cannot be blank. Flags use `T`/`F`; optional ratings and parent/lookup choices use their stored IDs, including valid zero ratings. Omitted optional fields on update retain their current values; explicit `null` clears nullable fields. Region country is nullable. Unknown update targets return 404, invalid values/references return 422, and databases missing required write columns or PK/FK constraints return 503 without modifying data.

Changing a region's country or an area's region preserves its descendants. Moving a summit group to a different area atomically moves its member summits to that area, preserving membership, route/ascent IDs, and other metadata. Inline geographic/ascent CRUD and drag-and-drop reordering are available.

In `/wege`, use **+ Land** / **+ Country** at root, or the child-add actions in the selected parent's detail pane. An area can add a group or ungrouped summit; a group adds a summit with its area/group already selected; a summit adds a route. Creation asks for the name (and country code for countries), then selects the saved record without removing active filters. If filters exclude it, a status message explains why it is absent from the master view. Failed saves retain the draft; cancellation makes no write. A failed view refresh after a successful write never retries creation automatically.

Use **Bearbeiten** / **Edit** in country, region, area, and group detail to update metadata and parent choices without leaving the explorer. Unchanged optional fields are omitted, preserving stored values even when their lookup labels cannot be resolved; selecting no value explicitly clears nullable fields. Moving an occupied group explains that its summits move too. Save retains the selected ID, updates its ancestors, and clears only incompatible geographic filters; text, grade, owner, and compatible scope filters remain. Failed saves retain the draft, and Cancel makes no write.

| Geographic UI action | Entry point | Behavior |
| --- | --- | --- |
| Create | Root country button or parent detail's child-add buttons | Prefilled parent/group, selected saved record, feedback if active filters exclude it |
| Edit | **Bearbeiten / Edit** in any geographic detail pane | Complete raw metadata initialization; changed optional fields only; basic/advanced route fields |
| Save | **Speichern / Save** | Validated atomic write and refreshed related views without leaving the explorer |
| Cancel or navigate away | **Abbrechen / Cancel**, close, replacement, or browser navigation | Dirty drafts require discard confirmation; pending writes cannot be discarded; failures retain drafts |
| Delete | **Löschen / Delete** in any geographic detail pane | Initial confirmation, separate dependency confirmation, protected-dependency refusal, surviving-parent selection |

Countries, regions, areas, summit groups, summits, and routes all use this workflow. Database names, notes, and lookup labels remain as stored in both UI languages. Positioned siblings can also be reordered using drag handles.

Unfiltered geographic browsing includes empty countries, regions, areas, groups, and summits, with zero route counts. Geographic scope alone retains an empty branch, allowing a fresh database to be populated. Route search, grade filters, and owner-only filtering (when an owner exists) still hide branches without matching routes. `GET /api/laender` includes empty countries for parent selection.

### Safe Hierarchy Deletion

`DELETE /api/laender/<id>`, `/api/regionen/<id>`, `/api/gebiete/<id>`, and `/api/gipfelgruppen/<id>` remove a geographic subtree. With descendants, the initial request returns **409** and per-table counts without changing data. After reviewing those counts, explicitly repeat with `?force=true` to delete atomically. Empty targets delete without a force flag; missing IDs return 404.

**Deleting a summit group deletes its member summits and their routes/ascents—it does not merely detach them.** Cascades include participants, all route attributes, multi-pitch metadata, and target-linked tags/source keys. Surviving routes referring to deleted routes as variants have those links cleared, with counts reported. Other persons, day notes, hierarchy branches, and shared source/lookup tables remain intact. Unknown foreign-key dependents block deletion even with `force=true`; the warning includes `blocked: true`. Failures roll back the complete operation.

Back up valuable logbook data through the existing Database tab or `backup_db.py` before destructive work. Deletion does not automatically create a backup. The geographic UI requires an initial confirmation and, when dependencies are reported, a separate cascade confirmation. Protected dependencies cannot be forced. Success selects a surviving parent; failure retains the current context. Typed API documentation is available under `/docs`.

Unsaved geographic drafts require confirmation before closing, cancelling, replacing the editor, or navigating away (including browser Back/Forward). Pending writes cannot be discarded. Successful saves clear the guard before their own navigation; failed read-query refetches retain the editor snapshot instead of losing the draft. Browser unload protection uses the router's native blocker.

### Summit and Route Write APIs

`POST /api/gipfel` / `PUT /api/gipfel/<id>` require `GIPFEL` and `GEBIET_ID`. Optional summit metadata includes alternate name, height/GPS coordinates, type, quality, note/privacy, `GRUPPE_ID`, child-friendliness (`KINDF`), notable/marked flags (`B`/`X`), and closure status/bounds (`STATUS`, `SPERRDATAB`, `SPERRDATBIS`). A selected group must belong to the selected area. When moving a summit to a different area, explicitly clear or replace an incompatible group; it is never silently detached.

Summit detail **Edit** exposes these fields inline, with unfiltered area choices and area-scoped groups. You can clear a group or create one inline without losing the summit draft; that separately saved group remains if summit editing is cancelled. Seasonal closure controls use day and month only, including partial/year-crossing intervals, and reject 29 February. Unchanged metadata and invalid historical bounds are preserved; explicitly clearing a bound sends null.

Closure bounds are recurring **non-leap-year day numbers**, not full dates: `1..365`, with `0` or `null` unset. Partial bounds and year-crossing intervals are valid (for example `46..45`, 15 February through 14 February). They preserve stored closure metadata, not a live legal-access assessment.

`POST /api/wege` / `PUT /api/wege/<id>` require `WEG` and `GIPFEL_ID`. In addition to existing descriptions, grades, type, variant, quality, notes, and privacy, route writes support `GRDSP`, `GRDO`, `SI`, `AUSRICHTUNG`, `B`, `X`, `STATUS`, `NR`, `EB_TEXT`, `EBEG`, and both guidebooks' `A_*`, `W_*`, `GRDX_*`, `GRDXOU_*`, `GRDXRP_*`, `GRDSP_*` fields (`HEINI` / `KKF`). Zero quality and `SI=0` are valid; zero grade/jump/guidebook/status values are unset sentinels, not protection ratings.

Route detail **Edit** provides basic grade/quality/protection/note fields plus an expandable metadata/guidebook section and seven attribute selectors. Parent summits can be selected by area and paginated without a fixed choice limit. Unchanged fields and memberships are omitted on save; unknown selected IDs remain visible. Attribute data without raw IDs stays read-only rather than guessing from labels. Variant parent references and `EBEG` are exposed as raw numeric fields. Save returns to updated detail while retaining selection and compatible filters.

Route attribute collections accept ordered arrays of unique **lookup IDs**, not join-row IDs:

| Payload collection | Stored membership |
| --- | --- |
| `anforderung` | `VA.A` → `A.ID` |
| `charakter` | `VC.C` → `C.ID` |
| `eignung` | `VE.E` → `E.ID` |
| `info` | `VI.I` → `INFO.ID` |
| `lage` | `VL.L` → `LAGE.ID` |
| `neigung` | `VN.N` → `N.ID` |
| `sicherung` | `VS.S` → `S.ID` |

Omitting a collection preserves its rows; `[]` clears it; explicit `null`, duplicate IDs, or nonexistent lookup IDs are rejected. Scalar changes and all supplied collections commit atomically. Ordinary updates preserve omitted scalar fields and source GUIDs/keys, while explicit null clears nullable metadata. New fields require corresponding write columns/constraints; otherwise the API returns 503 without modifying the database. Route and summit moves retain attached routes/ascents and their IDs.

### Alpine / Multi-pitch Metadata (MSL)

`GET /api/wege/<id>` exposes resolved `TYP_TEXT` alongside raw `TYP` and a typed `msl` object:

- `status`: `unavailable` (missing `MSL` table or `WEG_ID` column), `absent` (no rows), `single` (one row, including sparse all-null rows), or `conflict` (multiple rows for the same route, all returned in ascending `ID` order without silently picking one).
- `records`: raw `ID`, `WEG_ID`, `NSL`, `L`, stored time strings `TZ`/`TK`/`TA`, `EINSTUFUNG`, `GRDXUIAA`/`GRDXAUIAA`/`GRDAUIAA` (preserving `0` = `A0`), plain-text notes `ZUSTIEG`/`EINSTIEG`/`ABSTIEG`/`SICHERUNG`, read-only `APUNKT`, and resolved `GRAD_UIAA_TEXT` / `GRAD_OBL_UIAA_TEXT` from `GRADEUIAA` (unknown references retain raw IDs with `null` labels).
- `GET /api/gradeuiaa` returns ordered `GRDXUIAA`/`GRDUIAA` reference rows (for example `14 = VI+`, `15 = VII-`, `16 = VII`), or `[]` when `GRADEUIAA` is absent.

`POST /api/wege` and `PUT /api/wege/<id>` accept an optional nested `msl` payload in the same atomic transaction as route fields and attributes:

- Omitting `msl` preserves all stored `MSL` rows (including on databases without `MSL` or routes with duplicate `MSL` rows).
- Passing an object (for example `{"NSL": 11, "L": 400, "TZ": "0,5", "GRDXUIAA": 15, "GRDAUIAA": 0}`, or `{}` for a sparse row) creates one row when absent or updates only the supplied subfields on the sole existing row, preserving row `ID`, read-only `APUNKT`, and omitted subfields. Passing `null` for a subfield clears it.
- Passing `"msl": null` removes the sole `MSL` row (or is a no-op when absent). Route type (`TYP`) and `MSL` remain independent: adding, editing, or removing `MSL` never changes `TYP`.
- Newly supplied or changed values are validated: `NSL` and `L` must be positive 64-bit integers; `TZ`/`TK`/`TA` accept nonnegative decimal hours with comma or dot (`"1,5"` / `"1.5"` → `"1.5"`, blank clears to `null`, untouched legacy strings stay unchanged); `GRDXUIAA`/`GRDXAUIAA` must exist in `GRADEUIAA`; `GRDAUIAA` is `null` or `0..5` (`0 = A0`). Invalid values return **422**, duplicate `MSL` conflicts return **409**, and missing/incompatible `MSL` or `GRADEUIAA` schema returns **503**—rolling back the entire route save.

When a route unexpectedly has multiple `MSL` rows (`msl.status = "conflict"`), normal `MSL` edits and removal are refused with **409** while ordinary route edits omitting `msl` remain available. To resolve a conflict manually, delete one chosen duplicate via `DELETE /api/wege/<weg_id>/msl/<msl_id>`:

- Returns **200** with `{"deleted": {"MSL": 1}}`, preserving the route, route type, surviving `MSL` rows, and ascents.
- Returns **404** if the route or `MSL` row does not exist or belongs to another route, **409** if no duplicate conflict remains or unsupported foreign-key dependents block deletion, and **503** if `MSL` write schema/constraints are unavailable.
- Selected-row deletion is irreversible and has no `force` flag; back up valuable logbook data via the Database tab or `backup_db.py` first.
- Route and hierarchy subtree deletion counts and cascades all supported `MSL` rows (including duplicates) regardless of `WEGE.TYP`, while refusing or rolling back with **409** (even with `force=true`) when nonempty unsupported legacy `SL` / `SLBEGEHUNGEN` dependents exist.

Inline route and ascent responses (`GET /api/wege`, `/api/wege/tree?level=wege`, `/api/gipfel/<id>` routes, `/api/begehungen`, `/api/begehungen/zeit/<y>/<m>/<d>` items, and `/api/begehungen/<id>`) include `TYP`, `TYP_TEXT`, `MSL_COUNT`, `MSL_NSL`, and `MSL_L` from a grouped 1:1 `MSL` summary:

- `MSL_COUNT` is `null` when `MSL` schema is unavailable, `0` when absent, `1` for a single row (exposing `MSL_NSL`/`MSL_L` when populated), or `> 1` on duplicate conflicts (leaving `MSL_NSL`/`MSL_L` as `null` rather than picking a row, and never duplicating displayed routes, ascents, counts, or page boundaries).

In the web UI, route detail displays one collapsible **Alpin / Mehrseillänge** (**Alpine / Multi-pitch**) section whenever `MSL` exists or `TYP = 10` (never from summit type alone): it shows route type, populated pitches, climbing meters, decimal-hour approach/climbing/descent times as stored, UIAA/obligatory/aid ratings (preserving `A0` and identifying unresolved IDs as `#<id>`), grade breakdown, multiline approach/start/descent/protection notes, and all conflicting rows on duplicate `MSL`. Compact indicators (`11 SL · 400 m` / `11 p · 400 m`, `Alpin` / `Alpine`, `MSL` / `Multi-pitch` for sparse rows, or `MSL-Konflikt (n)`) appear inline across the geographic tree, flat route list, summit route table, flat ascent list, climbing-day ascents, and ascent detail without per-row route-detail requests.

Both route creation from a summit pane (**+ Weg / + Route**) and route detail **Bearbeiten / Edit** expose independent route-type selection and the shared **Alpin / Mehrseillänge** form section:

- Offered open when `MSL` exists, `TYP = 10`, or the selected summit is an alpine summit (`GIPFEL.TYP = 2`, showing a non-binding hint), and opt-in on any route.
- Collapsing or hiding the section never removes stored data; removing a sole `MSL` row requires clicking **MSL-Daten entfernen… / Remove MSL metadata…**, confirming the removal intent (undoable before Save), and saving—leaving route type and ascents unchanged.
- Unchanged fields, legacy decimal-comma times, and unresolved legacy UIAA IDs remain preserved on save; failed saves retain the draft with an error, and dirty navigation uses the existing confirmation guard.
- When duplicate `MSL` rows exist, normal `MSL` editing is disabled while ordinary route edits remain available. In route detail, each conflicting record provides a **Datensatz #\<id\> löschen / Delete record #\<id\>** action with explicit confirmation; once one row remains, normal `MSL` editing resumes and all route/ascent indicators refresh.
- Scope exclusions: per-pitch `SL`/`SLBEGEHUNGEN` models/UI, separate alpine ascent editors, original-grade conversion, and multi-pitch statistics/analytics remain out of scope.

### Ascent Write API

`POST /api/begehungen` / `PUT /api/begehungen/<id>` require `WEG_ID` and a valid exact `YYYY-MM-DD` `DATUM`. Optional fields include `NOTIZ`, historical route ascent number `GEZ` (`null`/`0` unset, `1..99` numbered), and `POSNR` (unchanged positions only on ordinary updates; use reorder to move). Stored uncertain-date fields (`DU`/`DU_TEXT`), TB5 metadata, and source GUIDs are read-only and preserved by ordinary updates. Historical records without a valid exact date cannot be saved through this strict-date API; no fuzzy-date editor or conversion is provided.

`seilschaft` is an ordered participant list: each member requires `PERSON_ID` and role ID `ART`, and can include style ID `STIL`, attempt flag `VERSUCH` (`T`/`F`), participant `NOTIZ`, `POSNR`, and `GRDXBEG`. Omitting the list on update preserves existing members; supplying a list replaces them atomically; `[]` clears participants without deleting the ascent.

The backend derives member `V` from `BEGART.V`, even if a conflicting flag is sent. An omitted `GRDXBEG` derives from the route and style: no style/`af` uses base `GRDX`, `af (o.U.)` uses `GRDXOU`, and `RP`/`flash`/`o.s.` uses `GRDXRP`, with base fallback when the style-specific grade is unset. Without a usable Saxon grade the result is null, not a conversion of `GRDO`. An explicit valid grade overrides derivation; explicit null remains null. Attempts stay attempts. Invalid references or a later participant failure roll back the whole ascent/team write.

This implements write-time derivation for #23, not #5's deferred statistics enhancements or #3's ranked partner picker; route-level multi-pitch editing is described under *Alpine / Multi-pitch Metadata (MSL)* above.

### Log and Edit Ascents

Use **+ Begehung / + Ascent** in either a route detail pane (route prefilled) or a climbing-day pane (date prefilled). Both use the same editor for exact date, unfiltered searchable/paginated route choice, historical route number `GEZ`, notes, and rope-team members. Add/remove members, choose person/role/style, mark attempts, and optionally override the ascent grade. Existing grades, including empty grades, are preserved until you explicitly choose automatic grading. Editing only ascent metadata leaves the existing team unchanged.

Save opens the ascent through its existing detail link and refreshes related route, temporal, person, and statistics data. Route logging follows the existing link to Begehungen; browser Back returns to the route. Day logging keeps the day and active filters. Open an ascent row to **Bearbeiten / Edit** or **Löschen / Delete**; deleting requires confirmation and returns to the surviving day, while date edits move the selected day context when needed. Failed saves retain drafts and errors; Cancel and navigation never automatically write.

**Heute / Today**, **Zuletzt verwendetes Datum / Last used date**, and **Letzte Seilschaft wiederholen / Repeat last rope team** reuse only successful saves during the current app session. Today uses the local calendar. The other helpers are initially disabled, shared across both entry points, and reset on reload. Repeat copies people, roles, styles, attempts, and order—not notes or manual grade overrides. Grades derive afresh for the target route. Failed/cancelled saves do not update helpers.

Uncertain dates and TB5/source metadata stay read-only. If a historical ascent has a valid exact stored date, that date is locked while supported metadata remains editable. Without a valid exact date, Edit is disabled with an explanation; confirmed deletion remains available. No fuzzy-date conversion, per-pitch ascent editor, or ranked partner picker is provided.

### Stored Ordering and Reorder API

Geographic siblings use existing `POSNR` ascending, nulls last, then ID. Countries and summit groups have no position column and remain alphabetical; area children keep groups first, then ungrouped summits. Flat routes retain hierarchy grouping instead of comparing positions from unrelated parents. Ascent lists are newest-date-first with ascending day order; participants use ascent-scoped order. Supported databases without optional position columns retain their legacy read order.

New positioned records and parent/group/date moves append last among **all** destination siblings, including records hidden by filters or pagination. Null-position siblings are normalized without changing their relative order. Creation ignores client-supplied numeric positions; explicit team replacement uses the submitted list order. Ordinary edits preserve position.

`POST /api/<resource>/reorder` accepts `id`, `anchor_id`, and `placement` (`before`/`after`), plus the following scope:

| Resource | Scope |
| --- | --- |
| `regionen` | `parent_id`: country ID, or `null` for countryless regions |
| `gebiete` | `parent_id`: region ID |
| `gipfel` | `parent_id`: area ID; `gruppe_id`: group ID or `null` for ungrouped summits |
| `wege` | `parent_id`: summit ID |
| `begehungen` | `datum`: exact ISO date, across all routes and owners |
| `seilschaft` | `parent_id`: ascent ID |

For example, move route 12 before route 10 in summit 3: `POST /api/wege/reorder` with `{"id":12,"anchor_id":10,"placement":"before","parent_id":3}`. Both records must belong to that scope. The response contains `entity`, committed `ordered_ids`, and scope fields. The server updates the complete scope atomically, preserving hidden siblings, metadata, and IDs. Missing targets return 404, self/cross-scope/invalid-date requests 422, and unavailable write schema 503. Reordering is not re-parenting. Failed updates roll back; refreshed live ascent/lead counters and summit discovery ordinals follow the new day order without changing totals or historical numbering.

Use the **⠿** handle in the geographic tree, parent-child or route tables, climbing-day ascents, and rope-team collections. Drag by mouse or touch to a before/after drop indicator. For keyboard use, focus the handle, press Enter, use arrow keys to choose a valid position (Tab switches drop targets), and press Enter to drop; Escape cancels. React Aria supplies screen-reader instructions and localized drop feedback in the selected UI language. Handles do not open rows; row actions, expansion, filters, and selection remain separate.

Drops never re-parent or cross a summit group, route parent, climbing day, or ascent team. Countries and summit groups have no handles. Self and unsupported targets are rejected without writing. The server uses complete scopes, even when siblings are hidden on another page or by filters. Persisted moves wait for successful storage and refresh; failures keep the committed order with a retryable error. Participant **draft** moves only change form order until Save; persisted team moves preserve existing participant IDs and metadata. All interactions use the already installed React Aria library, without an additional drag-and-drop dependency or internet service.

### Migration Promotion

`migrate_to_sqlite.py` produces a candidate at `TB6.sqlite.candidate` and runs the
fidelity gate before promotion. On success:

- `TB6.sqlite.candidate` → `TB6.sqlite` (new accepted database)
- Previous `TB6.sqlite` → `TB6.sqlite.previous` (rollback artefact)

If validation fails, `TB6.sqlite` is left untouched and the candidate remains at
`TB6.sqlite.candidate` for diagnosis.

`validate_migration_fidelity.py` can also be run standalone to re-validate an
already-accepted `TB6.sqlite` without running a new migration.

## Cross-Platform Setup & Development

For environment variables, compatibility notes, and canonical commands on Windows/macOS/Linux, see [SETUP.md](SETUP.md).
For developer workflows, non-destructive testing with `TB_DB_PATH`, and schema maintenance, see [DEVELOPMENT.md](DEVELOPMENT.md).
For the fidelity gate, check classification, and validation report format, see [MIGRATION_FIDELITY.md](MIGRATION_FIDELITY.md).

## Versioning & Releases

**Tourenbuch light** adheres to [Semantic Versioning (SemVer)](https://semver.org/) (`vMAJOR.MINOR.PATCH`). Release notes are maintained in [CHANGELOG.md](CHANGELOG.md), and prebuilt packages are published on [GitHub Releases](https://github.com/xtough/tblight/releases). For supported versions and security reporting, see [SECURITY.md](SECURITY.md).

## Contributing

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines on reporting issues, setting up your environment, running checks, and submitting pull requests.

## Important Notice

This project is an independent reconstruction effort for compatibility, preservation, and interoperability purposes.
It is not affiliated with but endorsed by the original Tourenbuch author, Iven Eissner, the owner of gipfelbuch.de.

## License

Licensed under the [BSD 3-Clause License](LICENSE).
