# Spec Delta

## ADDED Requirements

### Requirement: Primary KLF dump source for starter coordinate enrichment
The starter package CLI SHALL support reading summit coordinates and sector metadata from a local cached `klefue.klf` dump as its primary Brutscher DB source (via `fetch` or an explicit `--klf` path), while retaining the existing sector-batched JSON cache loader as an optional secondary source.

#### Scenario: Enriching a TB6 SQLite slice from cached `klefue.klf`
- **WHEN** a maintainer builds a starter package from a local `TB6.sqlite` using a cached `klefue.klf` file (without sector JSON files present)
- **THEN** the CLI loads sectors and filtered climbing summits offline from `klefue.klf`, runs the same deterministic area-scoped matching, coordinate validation, overrides, and per-area coverage reporting, and makes zero HTTP requests

#### Scenario: Optional legacy JSON sector cache remains usable
- **WHEN** a maintainer explicitly selects the JSON cache source against an existing sector JSON cache directory
- **THEN** the CLI continues to load cached `teilgebiete_*.json` and `gipfel_*.json` payloads offline without regression

### Requirement: Direct-from-Brutscher-DB starter package build
The starter package CLI SHALL support building a deterministic `.tblight.zip` archive, `.sha256` checksum, and per-area GPS coverage report directly from a cached `klefue.klf` file for any Brutscher DB region without requiring a local `TB6.sqlite` source database, preserving `KEY_BDB`, validated WGS84 coordinates, public first-ascent facts, public route descriptions, and `sandsteinklettern.de` attribution.

#### Scenario: Building a starter bundle directly from `klefue.klf` without `TB6.sqlite`
- **WHEN** a maintainer runs `starter_pkg.py build --from-bdb --region <name-or-id> --klf <path>`
- **THEN** the CLI converts the target region from `klefue.klf`, validates summit coordinates (against the region's bounding box when configured or finite WGS84 ranges otherwise), emits per-area GPS coverage reports, and writes a deterministic `.tblight.zip` + `.sha256` with `sandsteinklettern.de` attribution and zero personal tables, user comments, or private notes

#### Scenario: Direct-from-BDB bundle preserves public first-ascent and route description fields
- **WHEN** a direct-from-BDB starter package is built from `klefue.klf` routes containing first-ascent metadata and route descriptions
- **THEN** the built archive retains `key_bdb`, `first_ascent_year`, `first_ascent_text`, and `description` while omitting `notes`, `crux`, `tip`, `$Kommentare`, `$BENUTZER`, and all guidebook-specific ratings

## MODIFIED Requirements

### Requirement: Release-readiness verification gate before publication
The build workflow SHALL provide an automated verification command that validates a generated `.tblight.zip` against its expected profile allowlist (`public` for `TB6.sqlite` slices, or `share` with zero personal/private/guidebook-rating fields for direct-from-BDB bundles), checks coordinate ranges and regional plausibility, imports into a fresh `init_db.py` canonical database with zero `PRAGMA foreign_key_check` violations, and confirms imported counts and GPS coverage match the manifest.

#### Scenario: Valid starter package passes fresh-database verification gate
- **WHEN** the maintainer runs the verification command on a freshly built `saechsische-schweiz.tblight.zip`
- **THEN** the command initializes a clean temporary SQLite database via `init_db.py`, imports the `.tblight.zip` cleanly, checks zero personal/private rows, zero FK violations, zero invalid coordinates, and exits with status 0

#### Scenario: Valid direct-from-BDB starter package passes verification gate
- **WHEN** the maintainer runs the verification command on a direct-from-BDB `.tblight.zip` containing `first_ascent_text` and `description` from `sandsteinklettern.de`
- **THEN** the command verifies `sandsteinklettern.de` attribution, zero personal tables, zero `PRIVAT != 'F'`, zero `NOTIZ`/`CRUX`/`TIPP`/`*_HEINI`/`*_KKF`/GUID values, valid WGS84/regional coordinates, clean idempotent import into a fresh `init_db.py` database, and exits with status 0

#### Scenario: Package failing privacy, schema, or coordinate checks blocks publication
- **WHEN** a candidate `.tblight.zip` contains an unexpected field, personal/private data, a disallowed `NOTIZ`/`CRUX`/`TIPP`/guidebook field, a `(0, 0)` or out-of-region coordinate, or fails clean import into a fresh `init_db.py` database
- **THEN** the verification command exits non-zero with a clear diagnostic report so publication is blocked

### Requirement: Out-of-Git artifact hygiene and standalone GitHub Release publication
Raw Brutscher DB cache files (including cached `.klf` dumps), coverage review reports, generated `.tblight.json`/`.tblight.zip` starter packages, and `.sha256` checksum files SHALL remain excluded from Git via `.gitignore`, and verified starter `.tblight.zip` (plus `.sha256`) archives SHALL be published as standalone GitHub Release assets under dedicated catalog release tags decoupled from application code releases once operator permission is confirmed.

#### Scenario: Local build and cache artifacts remain untracked by Git
- **WHEN** a maintainer fetches Brutscher DB caches (`.klf` or JSON) and builds a starter package in the workspace
- **THEN** `git status` reports zero untracked raw cache files, coverage reports, or generated `.tblight.zip` artifacts

#### Scenario: Standalone GitHub Release exposes direct browser download of verified archive
- **WHEN** operator permission is confirmed and a verified starter `.tblight.zip` and checksum file are uploaded to a dedicated catalog release tag (such as `catalog-elbsandstein-v1`)
- **THEN** users can download the `.tblight.zip` directly from GitHub Releases and import it via the Database (`/datenbank`) UI or `catalog_pkg.py import` without affecting app release reproducibility
