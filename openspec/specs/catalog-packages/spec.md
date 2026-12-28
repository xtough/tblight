# catalog-packages Specification

## Purpose

Provides a versioned, PK-independent, human-readable JSON interchange format for climbing catalog slices (`.tblight.json` and `.tblight.zip`), sanitized CLI export and validation, and a transactional additive import/merge engine available via both CLI and HTTP API.

## Requirements

### Requirement: Versioned hierarchical JSON catalog package format
The system SHALL represent catalog packages as UTF-8 versioned JSON (`format_version: 1`) in `.tblight.json` or `.tblight.zip` (with `manifest.json` and SHA-256 checksums). Packages SHALL nest catalog entities hierarchically (`countries -> regions -> areas -> summit_groups / summits -> routes -> msl / attributes`), omit local integer PKs and internal GUIDs (`WEG_GUID`, `GIP_GUID`), and use deterministic formatting.

#### Scenario: Zipped package carries verifiable manifest and payload
- **WHEN** a catalog slice is exported to `.tblight.zip`
- **THEN** the archive contains a `manifest.json` declaring `format_version: 1`, `app: "tourenbuch-light"`, package metadata (`source`, `attribution`, `profile`, scope summary), payload file name(s), and SHA-256 checksum(s) matching the archived JSON payload(s)

#### Scenario: Single-file JSON package is human-readable and PK-independent
- **WHEN** a catalog slice is exported to `.tblight.json`
- **THEN** the output is formatted UTF-8 JSON containing header metadata and nested catalog records with zero SQLite row IDs, zero `WEG_GUID` or `GIP_GUID` values, and zero personal or ascent tables

#### Scenario: Corrupted checksum or unsupported format version is rejected
- **WHEN** a `.tblight.zip` has a manifest SHA-256 mismatch or a package declares an unsupported `format_version`
- **THEN** validation and import reject the package with a descriptive error and leave the target database unchanged

### Requirement: Strict table and field allowlist validation
The system SHALL validate every catalog package against an explicit per-entity field allowlist (`catalog_pkg.py validate` and automatically before every import) and SHALL reject unknown fields, disallowed personal/private data, invalid coordinate ranges, or unsafe archive entries.

#### Scenario: Unexpected or personal fields fail validation
- **WHEN** a package contains an unrecognized property, a personal table (`BEGEHUNGEN`, `SEILSCHAFT`, `PERSONEN`, `NUTZER`, `TAGESNOTIZ`, `VTAG`), or a disallowed field (`NOTIZ` in a `public`-profile check, `PRIVAT`, `WEG_GUID`, `GRDX_HEINI`, `GRDX_KKF`)
- **THEN** validation fails with an error identifying the offending path/field and import does not modify the database

#### Scenario: Invalid GPS coordinates fail validation
- **WHEN** a summit carries non-finite coordinates, latitude outside `[-90, 90]`, or longitude outside `[-180, 180]`
- **THEN** validation rejects the package with a descriptive coordinate error while permitting `null` coordinates

#### Scenario: Unsafe ZIP archive entries are rejected
- **WHEN** a `.tblight.zip` contains path-traversal entries, missing payload files, or decompressed contents exceeding the configured maximum byte limit
- **THEN** validation and import reject the archive without modifying the target database

### Requirement: Sanitized catalog export via CLI
The system SHALL provide `catalog_pkg.py export` to export selected `Region`, `Gebiet`, or `Gipfel` slices from a SQLite database into `.tblight.json` or `.tblight.zip` using either the `public` profile (default) or the `share` profile. Export SHALL never include personal tables, `PRIVAT = 'T'` rows, any descendant records beneath excluded private entities, or user session flags (`B`, `X`, `PRIVAT`, timestamps).

#### Scenario: Public profile strips notes and guidebook-specific fields
- **WHEN** a user runs `catalog_pkg.py export --db <src> --region <name> --output <dst>.tblight.zip` using the default `public` profile
- **THEN** the package includes factual catalog fields (hierarchy names, `NAME2`, `GPS_B`/`GPS_L`, grades, types, status, exposure, height, closure dates, numeric/grade `MSL` fields, route attributes `VA..VS`, and `KEY_BDB`/`KEY_TT`) and excludes all `NOTIZ`, `TIPP`, `BESCHREIBUNG`, `CRUX`, `EB_TEXT`, `MSL` prose notes, and `*_HEINI`/`*_KKF` fields

#### Scenario: Share profile preserves non-private notes and descriptions
- **WHEN** a user runs `catalog_pkg.py export --db <src> --area <name> --profile share --output <dst>.tblight.json`
- **THEN** non-private notes and route/summit descriptions are included while personal tables, `PRIVAT = 'T'` rows, and internal GUIDs remain excluded

#### Scenario: Private summit cascades exclusion and clears dangling variants
- **WHEN** an exported area contains a summit with `PRIVAT = 'T'` and a public route whose `VAR_ZU` references a private route
- **THEN** the private summit, all of its routes, `MSL` rows, and `VA..VS` rows are omitted from the export, and the public route's dangling variant reference is cleared to null

#### Scenario: Duplicate legacy MSL rows are reported rather than silently picked
- **WHEN** an exported slice contains a route with more than one `MSL` row
- **THEN** export reports a clear warning and omits the ambiguous `MSL` payload rather than silently selecting one row

#### Scenario: Existing export destination is protected without force
- **WHEN** the output file already exists and `catalog_pkg.py export` is run without `--force`
- **THEN** the CLI exits non-zero and leaves the existing file unchanged

### Requirement: Readable lookup encoding with automatic open-lookup creation
The system SHALL encode open lookups (`LAND`, `SKALEN`, `GESTEINE`) by readable name/code in packages and map fixed built-in vocabularies (`GRADE`, `GRADEUIAA`, `GIPFELTYPEN`, `WEGETYPEN`, `STATUS`, `SI`, `Q`, `AUSRICHTUNG`, `GRDSPRUNG`, `A/C/E/INFO/LAGE/N/S`) to canonical reference rows. On import, unrecognized `LAND`, `SKALEN`, or `GESTEINE` values SHALL be inserted automatically into the local database without enforcing strict `LAND.NKZ` validation.

#### Scenario: Importing a package with a new rock type, scale, or country inserts lookup rows
- **WHEN** an imported package references a `GESTEIN`, `SKALA`, or `LAND` (with any non-empty `nkz`/`name`) that does not exist in the target database
- **THEN** import inserts the missing lookup row(s), links the imported region or area to the new local ID(s), and reports the added lookups in the summary

#### Scenario: Existing open lookups match case-insensitively without duplication
- **WHEN** an imported package references `land: { nkz: "d", name: "Deutschland" }` or `gestein: "sandstein"` against a seeded database
- **THEN** import reuses the existing `LAND` and `GESTEINE` rows without creating duplicates

#### Scenario: Unknown fixed built-in vocabulary code is rejected
- **WHEN** a package references an invalid `GRADE` (`GRDX`), `GRADEUIAA`, `WEGETYPEN`, `GIPFELTYPEN`, or route attribute code not present in the canonical reference tables
- **THEN** validation and import reject the package with an error naming the invalid lookup value

### Requirement: Additive import with exact matching and three conflict modes
The system SHALL provide additive catalog import supporting dry-run preview and three conflict modes: `add-only`, `fill-missing` (default), and `update-metadata`. Matching SHALL use exact keys only — `KEY_BDB` or `KEY_TT` for routes when present, falling back to case-insensitive trimmed name within the resolved parent (`Land -> Region -> Gebiet -> Gipfel -> Weg`) — and SHALL never overwrite personal ascents, rope teams, persons, `PRIVAT` flags, or existing local `NOTIZ`.

#### Scenario: Dry-run preview reports exact counts without modifying the database
- **WHEN** a user runs `catalog_pkg.py import --db <target> --input <pkg> --dry-run`
- **THEN** the CLI outputs per-entity counts of items to add, update, and skip (plus any warnings) and leaves the target database file unchanged

#### Scenario: Fill-missing mode backfills null catalog fields without overwriting local edits
- **WHEN** a target database already contains a matched summit with local `NOTIZ` and `GPS_B = NULL`, and an imported package provides `GPS_B`/`GPS_L` and a different `H` where local `H` is already set
- **THEN** importing in `fill-missing` mode populates `GPS_B`/`GPS_L`, preserves the existing local `H` and `NOTIZ`, and keeps all existing `BEGEHUNGEN` intact

#### Scenario: Add-only mode inserts only missing records
- **WHEN** a package containing both existing and new routes is imported in `add-only` mode
- **THEN** only the missing routes are inserted and all already-matched records remain completely untouched

#### Scenario: Update-metadata mode updates catalog fields while preserving personal data
- **WHEN** a package is imported in `update-metadata` mode against a database with existing ascents and local `NOTIZ`
- **THEN** allowlisted catalog fields on matched entities are updated from the package while local `NOTIZ`, `PRIVAT`, `B`/`X`, and all `BEGEHUNGEN`/`SEILSCHAFT` rows remain intact

#### Scenario: Re-importing the same package is idempotent
- **WHEN** the same package is imported twice in a row in `fill-missing` mode
- **THEN** the second import adds zero rows, updates zero rows, and leaves the database state identical

#### Scenario: Ambiguous exact-name matches do not block import
- **WHEN** two local routes on the same summit share the same normalized name and an incoming route without `KEY_BDB`/`KEY_TT` matches that name
- **THEN** import applies a deterministic default (matching the lowest-ordered row by `POSNR`/`ID`), records an ambiguity warning in the preview and result summary, and completes without aborting the package

### Requirement: Ordering, variant references, and multi-pitch preservation on import
The system SHALL allocate fresh local integer primary keys on insert, rewrite all parent/child foreign keys including `WEGE.VAR_ZU`, preserve package array order in `POSNR` for newly populated scopes while appending after existing local siblings when merging into a populated parent, and preserve route-level `MSL` and `VA..VS` attribute memberships.

#### Scenario: Fresh import preserves catalog ordering and resolves variant links
- **WHEN** a package with ordered areas, summits, routes, `WEGE.VAR_ZU` variant links, `MSL` records, and `VA..VS` attributes is imported into an empty database initialized by `init_db.py`
- **THEN** all records receive valid local PKs and FKs, `POSNR` follows package order, `VAR_ZU` points to the newly inserted parent route ID, and `PRAGMA foreign_key_check` reports zero violations

#### Scenario: Merging into a populated parent appends new siblings last
- **WHEN** a package adds new routes to a summit that already has local routes at positions 1 and 2
- **THEN** existing local routes keep their positions and newly inserted routes receive `POSNR` values after the existing siblings in package order

### Requirement: Transactional safety, pre-import backup, and upload bounds
The system SHALL apply every catalog import inside a single SQLite transaction verified by `PRAGMA foreign_key_check` before commit, followed by `ANALYZE`. Before modifying an existing database, import SHALL save an online snapshot to `<db>.previous` unless `--no-backup` is explicitly passed on the CLI, and SHALL refuse non-interactive CLI writes without `--yes`.

#### Scenario: Pre-import snapshot is created before applying changes
- **WHEN** a user runs `catalog_pkg.py import --db <target> --input <pkg> --yes` against an existing writable database
- **THEN** an online snapshot of `<target>` is written to `<target>.previous` before the merge transaction commits

#### Scenario: Scripted fresh build supports skipping rolling backup
- **WHEN** a build script runs `catalog_pkg.py import --db <fresh> --input <pkg> --yes --no-backup`
- **THEN** import commits the catalog into `<fresh>` without creating `<fresh>.previous`

#### Scenario: Database failure rolls back the entire import
- **WHEN** a constraint or foreign-key check fails during merge execution
- **THEN** the transaction rolls back completely, leaving `<target>` unchanged

#### Scenario: Unconstrained or missing database is rejected safely
- **WHEN** import targets a missing database file or a database lacking required PK/FK schema integrity constraints
- **THEN** import fails with a clear error without creating an empty database file or modifying the target

### Requirement: HTTP API provides catalog import preview and transactional apply
The backend SHALL expose `POST /api/catalog/import/preview` (dry-run) and `POST /api/catalog/import` (apply) accepting streamed `.tblight.json` or `.tblight.zip` uploads with a `mode` query parameter (`add-only`, `fill-missing` default, `update-metadata`). Apply SHALL serialize against concurrent restore/import operations, snapshot `<db>.previous`, invalidate schema-integrity caches, and return a structured summary.

#### Scenario: Preview endpoint returns dry-run summary without mutating database
- **WHEN** a client uploads a valid `.tblight.zip` to `POST /api/catalog/import/preview?mode=fill-missing`
- **THEN** the backend returns HTTP 200 with package header metadata, per-entity `added`/`updated`/`skipped` counts, new open lookups, and any warnings without modifying the active database or `<db>.previous`

#### Scenario: Apply endpoint merges catalog and saves rolling previous backup
- **WHEN** a client uploads a valid `.tblight.json` or `.tblight.zip` to `POST /api/catalog/import?mode=fill-missing`
- **THEN** the backend snapshots the active database to `<db>.previous`, applies the merge in one transaction, verifies foreign keys, and returns HTTP 200 with applied counts, warnings, and `previous_backup_created: true`

#### Scenario: Concurrent maintenance operation returns HTTP 409
- **WHEN** a catalog import apply or full-database restore is already in progress and another apply or restore request arrives
- **THEN** the backend rejects the concurrent request with HTTP 409 and leaves the active database untouched

#### Scenario: Invalid, empty, oversized, or unwritable-DB uploads return actionable errors
- **WHEN** a client uploads an empty body, an upload exceeding the configured size limit, a malformed/disallowed package, or targets a missing/unconstrained database
- **THEN** the backend returns HTTP 400 (empty), HTTP 413 (oversized), HTTP 422 (validation error), or HTTP 503 (missing or unwritable database) and leaves the active database unchanged

### Requirement: Catalog CLI exposes self-describing help
The catalog CLI (`catalog_pkg.py` and its `export`, `validate`, and `import` subcommands) SHALL support `--help` (and `-h`), printing usage, options, profiles/modes, and `TB_DB_PATH` environment variable notes and exiting with status 0 without modifying any files.

#### Scenario: Invoke help on catalog CLI and subcommands
- **WHEN** a user runs `catalog_pkg.py --help`, `catalog_pkg.py export --help`, `catalog_pkg.py validate --help`, or `catalog_pkg.py import --help`
- **THEN** each command exits with status 0, prints usage and option descriptions to stdout, and creates or modifies no files
