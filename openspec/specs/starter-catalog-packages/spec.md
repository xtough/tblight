# starter-catalog-packages Specification

## Purpose

Provides a standalone, maintainer-only workflow to fetch and cache sector-level summit geolocations from Brutscher DB, deterministically enrich and validate curated `public`-profile starter catalog packages (starting with Elbsandstein / Sächsische Schweiz), verify end-to-end import into a fresh canonical database, and publish verified `.tblight.zip` assets via standalone GitHub Releases while keeping raw caches and catalog artifacts out of Git.

## Requirements

### Requirement: Sector-batched Brutscher DB coordinate fetch with local caching
The enrichment CLI SHALL retrieve summit coordinate data from `db-sandsteinklettern.gipfelbuch.de` exclusively at the country, region, and sector levels (`jsongebiet.php`, `jsonteilgebiet.php`, `jsongipfel.php`) with a configurable polite `app=` identifier and inter-request delay, and SHALL store raw responses in a local cache directory so subsequent runs operate completely offline without contacting the server.

#### Scenario: Initial Elbsandstein fetch retrieves sector payloads with throttling
- **WHEN** a maintainer fetches coordinates for `Sächsische Schweiz` into an empty cache directory with a configured `app=` identifier and delay
- **THEN** the CLI fetches only the region list, sector list, and per-sector summit JSON payloads (never `jsonwege.php` or `jsonkomment.php`), waits between requests, and writes deterministic cache files on disk

#### Scenario: Cached run performs zero network requests
- **WHEN** a maintainer runs enrichment or rebuild against an already populated local cache directory without `--refresh`
- **THEN** the CLI reads all Brutscher DB payloads from local cache and makes zero HTTP requests

#### Scenario: Country query parameter uses ISO-8859-1 URL encoding
- **WHEN** the CLI requests `jsongebiet.php` for a country name containing non-ASCII characters or spaces
- **THEN** the `land` query parameter is URL-encoded using ISO-8859-1 as required by the Brutscher DB server

### Requirement: Brutscher DB payload decoding and climbing-object filtering
The enrichment CLI SHALL normalize Brutscher DB JSON payloads by handling `"null"` empty responses, replacing underscores with spaces in names, decoding HTML numeric character entities and legacy Czech character escapes, and filtering summit candidates to recognized climbing object types (`G`, `M`, `B`, `S`, `A`, `H`, `N`).

#### Scenario: Non-climbing points of interest are excluded from matching
- **WHEN** a `jsongipfel.php` sector response contains non-climbing objects (such as parking lots, viewpoints, or huts) alongside climbing summits
- **THEN** the non-climbing objects are ignored during summit matching and cannot create false matches or false ambiguities

#### Scenario: Encoded names and empty responses are decoded safely
- **WHEN** a Brutscher DB response contains literal `"null"`, underscores in names, HTML numeric entities (`&#NNN;`), or legacy Czech escapes (`\u008a`, `\u008e`, `\u009a`, `\u009e`)
- **THEN** `"null"` is treated as an empty list and all names are decoded to clean UTF-8 strings before matching

### Requirement: Deterministic area-scoped summit coordinate matching
The enrichment CLI SHALL match catalog summits to Brutscher DB candidates only within their explicitly mapped area/sector using normalized exact names (`GIPFEL` and `NAME2` against `gipfelname_d` and `gipfelname_cz`) plus optional reviewed manual overrides, and SHALL reject ambiguous matches instead of guessing.

#### Scenario: Unique normalized name match assigns coordinates
- **WHEN** a catalog summit in a mapped area (such as `Steine` mapped to `Gebiet der Steine`) matches exactly one valid Brutscher DB climbing object by normalized primary or secondary name
- **THEN** the summit receives the candidate's validated WGS84 coordinates and is recorded as matched with its Brutscher summit ID in the report

#### Scenario: Multiple matching candidates are rejected as ambiguous
- **WHEN** a catalog summit matches more than one Brutscher DB climbing object in the mapped sector and no explicit reviewed override disambiguates them
- **THEN** the CLI leaves the summit's coordinates unchanged (`null` if previously unset), records the candidates as `ambiguous` in the review report, and does not guess

#### Scenario: Reviewed manual override resolves a known spelling variant
- **WHEN** a maintainer supplies an explicit reviewed override mapping a specific `(area, summit)` to a verified Brutscher `gipfel_ID` or verified WGS84 pair
- **THEN** the CLI applies that override deterministically and records the override provenance in the coverage report

### Requirement: WGS84 coordinate validation and regional plausibility checks
The enrichment CLI SHALL map Brutscher `ngrd` to `gps_lat` (`GPS_B`) and `vgrd` to `gps_lon` (`GPS_L`), treat missing, non-numeric, `0`, or `(0, 0)` source values as `null`, and reject any coordinate pair that is non-finite, out of WGS84 range, swapped, or outside the configured regional bounding box.

#### Scenario: Zero or missing source coordinates remain null
- **WHEN** a matched Brutscher DB summit has empty, unparseable, `0`, or `(0, 0)` values for `ngrd` or `vgrd`
- **THEN** the summit's `gps_lat` and `gps_lon` remain `null` and the summit is reported as `missing` rather than storing fabricated `0,0` coordinates

#### Scenario: Swapped or out-of-region coordinates are rejected
- **WHEN** a Brutscher DB candidate reports swapped latitude/longitude (such as `lat = 14.1, lon = 50.9` for Elbsandstein) or coordinates outside the region's plausibility bounding box
- **THEN** the CLI rejects the coordinates, leaves the summit's coordinates untouched, and records the summit as `rejected` with the validation reason in the report

### Requirement: Per-area coverage, provenance, and ambiguity reporting
Every enrichment run SHALL emit a structured per-area coverage report recording counts and item lists for `matched`, `preserved_existing`, `missing`, `ambiguous`, and `rejected` summits together with coordinate source provenance, and SHALL fail release-gate checks when unresolved `ambiguous` or `rejected` entries remain unless explicitly acknowledged.

#### Scenario: Coverage report summarizes every area and lists unresolved summits
- **WHEN** enrichment completes for `Sächsische Schweiz`
- **THEN** the CLI writes a human-readable and machine-readable coverage report listing per-area totals, overall coordinate coverage percentage, provenance metadata, and every `missing`, `ambiguous`, and `rejected` summit for review

### Requirement: Shrink-wrapped public starter package build with attribution
The starter package build workflow SHALL export the target region from a local SQLite database using the strict `public` catalog profile, enrich summit coordinates from the validated Brutscher DB matches, set explicit `source` and `attribution` metadata crediting `sandsteinklettern.de` (Jörg Brutscher), and output a deterministic `.tblight.zip` archive plus a matching SHA-256 checksum file.

#### Scenario: Built Elbsandstein package carries public profile and attribution
- **WHEN** the maintainer builds the Elbsandstein starter package from a local `TB6.sqlite` and cached Brutscher DB data
- **THEN** the resulting `.tblight.zip` passes strict `public`-profile allowlist validation with zero personal tables, zero private rows, zero internal GUIDs, zero notes/guidebook ratings, and includes `sandsteinklettern.de` attribution in both `manifest.json` and `catalog.tblight.json`

#### Scenario: Existing verified coordinates in source catalog are preserved
- **WHEN** a summit in the exported slice already carries a verified non-null coordinate pair (such as `Querkopf`) and no force-overwrite flag is set
- **THEN** the build preserves the existing verified coordinate pair (or reports any significant discrepancy against Brutscher DB in the coverage report) without silent data loss

### Requirement: Optional summit-only coordinate overlay export for local backfill
The enrichment CLI SHALL support emitting a minimal summit-only `.tblight.json` package (`format_version: 1`, `profile: "public"`, `routes: []`) containing only matched hierarchy names and validated `gps_lat`/`gps_lon` values so existing local `TB6.sqlite` databases can backfill coordinates via `catalog_pkg.py import --mode fill-missing`.

#### Scenario: Coordinate overlay backfills personal database without altering routes or ascents
- **WHEN** a maintainer imports the generated summit-only `.tblight.json` into a populated `TB6.sqlite` using `catalog_pkg.py import --mode fill-missing`
- **THEN** `GIPFEL.GPS_B` and `GIPFEL.GPS_L` are populated on matched summits where previously null while all existing routes, notes, personal ascents, and existing coordinates remain untouched

### Requirement: Release-readiness verification gate before publication
The build workflow SHALL provide an automated verification command that validates a generated `.tblight.zip` against the strict `public` allowlist, verifies coordinate ranges and regional plausibility across all summits, imports the archive into a fresh temporary `init_db.py` canonical database, confirms `PRAGMA foreign_key_check` passes with zero violations, and verifies imported counts and GPS coverage match the package manifest.

#### Scenario: Valid starter package passes fresh-database verification gate
- **WHEN** the maintainer runs the verification command on a freshly built `saechsische-schweiz.tblight.zip`
- **THEN** the command initializes a clean temporary SQLite database via `init_db.py`, imports the `.tblight.zip` cleanly, checks zero personal/private rows, zero FK violations, zero invalid coordinates, and exits with status 0

#### Scenario: Package failing privacy, schema, or coordinate checks blocks publication
- **WHEN** a candidate `.tblight.zip` contains an unexpected field, personal/private data, a `(0, 0)` or out-of-region coordinate, or fails clean import into a fresh `init_db.py` database
- **THEN** the verification command exits non-zero with a clear diagnostic report so publication is blocked

### Requirement: Out-of-Git artifact hygiene and standalone GitHub Release publication
Raw Brutscher DB cache files, coverage review reports, generated `.tblight.json`/`.tblight.zip` starter packages, and `.sha256` checksum files SHALL remain excluded from Git via `.gitignore`, and the verified Elbsandstein `.tblight.zip` (plus `.sha256`) SHALL be published as standalone GitHub Release assets under a dedicated catalog release tag decoupled from application code releases once operator permission is confirmed.

#### Scenario: Local build and cache artifacts remain untracked by Git
- **WHEN** a maintainer fetches Brutscher DB caches and builds the Elbsandstein starter package in the workspace
- **THEN** `git status` reports zero untracked raw cache files, coverage reports, or generated `.tblight.zip` artifacts

#### Scenario: Standalone GitHub Release exposes direct browser download of verified archive
- **WHEN** operator permission is confirmed and the verified `saechsische-schweiz.tblight.zip` and checksum file are uploaded to a dedicated catalog release tag (such as `catalog-elbsandstein-v1`)
- **THEN** users can download the `.tblight.zip` directly from GitHub Releases and import it via the Database (`/datenbank`) UI or `catalog_pkg.py import` without affecting app release reproducibility
