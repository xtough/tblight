# brutscher-db-connector Specification

## Purpose

Provides an offline-capable CLI connector to Jörg Brutscher's Sandstein-Wegedatenbank (`sandsteinklettern.de`) via its static `klefue.klf` (Format 2) export, enabling users to cache, inspect, export, and additively import or refresh climbing regions and sectors into Tourenbuch light without hammering the server or overwriting personal ascents.

## Requirements

### Requirement: Conditional fetch and local caching of `klefue.klf` with partial-dump protection
The Brutscher DB CLI SHALL download `http://db-sandsteinklettern.gipfelbuch.de/daten/klefue.klf` via conditional HTTP GET (`ETag` and `If-Modified-Since`) into a local cache directory and SHALL support reading an existing local `.klf` file with zero network requests. When refreshing an existing multi-region cache, the CLI SHALL refuse to overwrite it with a single-region or structurally invalid dump unless explicitly forced.

#### Scenario: Initial fetch caches dump and HTTP validator metadata
- **WHEN** a user runs `bdb fetch` against an empty cache directory
- **THEN** the CLI downloads `klefue.klf` in a single HTTP GET, writes the file atomically to the cache directory together with its `ETag`/`Last-Modified` metadata, and reports the cached region, sector, summit, and route counts

#### Scenario: Unchanged remote file returns 304 without re-downloading
- **WHEN** a user runs `bdb fetch` and the server responds with HTTP 304 Not Modified
- **THEN** the CLI leaves the existing cached `klefue.klf` untouched, downloads zero payload bytes, and exits with status 0

#### Scenario: Partial single-region server dump does not overwrite a full local cache
- **WHEN** a multi-region `klefue.klf` is already cached locally and a refresh returns a dump containing only one region (because `download.php` was regenerated for a single region)
- **THEN** the CLI preserves the existing multi-region cache, exits non-zero with a clear diagnostic explaining the partial dump, and does not overwrite the cached file unless `--allow-partial` is explicitly passed

#### Scenario: Offline commands run against local cache or explicit `.klf` file
- **WHEN** a user runs `bdb list`, `bdb export`, or `bdb import` with an already cached dump or `--klf <path>`
- **THEN** the CLI reads strictly from the local file and performs zero network requests

### Requirement: Streaming Format 2 (`klefue.klf`) parsing and privacy filtering
The connector SHALL stream-parse the `$GEBIET:`, `$TEILGEBIET:`, `$GIPFEL:`, and `$WEGE:` tab-separated sections of `klefue.klf`, decode CP1252 bytes, HTML numeric entities, legacy Czech escapes, and underscore-encoded spaces to clean UTF-8, ignore `$Kommentare:` and `$BENUTZER:` completely, and skip malformed rows with warnings rather than aborting valid data.

#### Scenario: Community comments and user tables are never imported
- **WHEN** the connector converts a region from a `klefue.klf` file containing `$Kommentare:` and `$BENUTZER:` sections
- **THEN** no comment text, user IDs, or usernames appear in the generated catalog package or imported database

#### Scenario: Non-climbing points of interest are excluded
- **WHEN** `$GIPFEL:` contains non-climbing objects (such as parking lots, viewpoints, or huts) alongside climbing objects (`G`, `M`, `B`, `S`, `A`, `H`, `N`)
- **THEN** only recognized climbing object types are included in the mapped catalog and their descendant routes are preserved while non-climbing objects are ignored

#### Scenario: Malformed rows or missing primary route names are handled safely
- **WHEN** a `$GIPFEL:` row has a corrupted status column or a `$WEGE:` row has an empty German name (`WEGNAME_D`)
- **THEN** the connector falls back to `WEGNAME_CZ` when available, warns and skips unnameable or structurally broken rows, and converts all remaining valid records cleanly

### Requirement: Deterministic Brutscher DB to Tourenbuch catalog mapping
The connector SHALL convert selected Brutscher DB regions or sectors into a valid `format_version: 1` catalog package with `sandsteinklettern.de` attribution, mapping hierarchy names (`NAME`/`NAME2`), climbing types, closure statuses, WGS84 coordinates, parsed climbing grades, `KEY_BDB` (`WEGID`), first-ascent facts (`first_ascent_year`, `first_ascent_text`), and public route descriptions (`description`).

#### Scenario: Saxon and UIAA/numeric route grades are parsed deterministically
- **WHEN** a `$WEGE:` row carries a Saxon grade (`VIIb`, `RP VIIIa`, `VIIIa RP VIIIb`, `VIIb (VIIc)`, jump grade, or `!`) or a UIAA/numeric grade (`6+`, `7-`) with `SCHWIERIGKEITSWERTUNG`
- **THEN** the mapped route populates `grade`, `grade_ou`, `grade_rp`, and `grade_jump` using valid `GRADE`/`GRDSPRUNG` reference codes where applicable and preserves the raw source grade string in `grade_original`

#### Scenario: Public first-ascent data and route descriptions are preserved without personal notes
- **WHEN** a `$WEGE:` row contains `ERSTBEGEHERVORSTIEG`, `ERSTBEGEHERNACHSTIEG`, `ERSTBEGEHUNGSDATUM`, and `WEGBESCHREIBUNG_D` (or `_CZ`)
- **THEN** the mapped route sets `first_ascent_year`, formatted `first_ascent_text`, and `description`, sets `key_bdb` to `WEGID`, leaves `notes`, `crux`, and `tip` omitted/null, and leaves sparse community quality/protection float averages null

#### Scenario: Invalid or zero coordinates are never stored as `(0, 0)`
- **WHEN** a `$GIPFEL:` row has `0`, `(0, 0)`, blank, non-numeric, or out-of-range WGS84 coordinates
- **THEN** the mapped summit sets `gps_lat` and `gps_lon` to `null` (and records a warning for out-of-range values) instead of emitting invalid coordinates

#### Scenario: Known country name variants normalize to canonical seeded countries
- **WHEN** a Brutscher DB region belongs to a country whose German label differs slightly from canonical `LAND` seed names (such as `Slowakei` or `Großbritannien`)
- **THEN** the connector emits the canonical `LAND` code and name (`SK` / `Slowakische Republik`, `GB` / `Grossbritannien (UK)`) so import reuses seeded country rows without duplication

### Requirement: Region and sector discovery, package export, and additive import CLI
The connector CLI SHALL expose `list`, `export`, and `import` subcommands plus self-describing `--help`, allowing users to browse cached Brutscher DB countries/regions/sectors, export selected scopes to `.tblight.json` or `.tblight.zip`, and merge selected scopes into `TB6.sqlite` through the additive catalog import engine with dry-run preview, conflict modes, and pre-import backup.

#### Scenario: Listing regions and sectors displays scope counts offline
- **WHEN** a user runs `bdb list` (optionally filtered by `--country` or `--region`)
- **THEN** the CLI prints matching countries, regions, or sectors with their BDB IDs and climbing-summit, GPS, and route counts without modifying any files

#### Scenario: Exporting a selected region produces a validated catalog package
- **WHEN** a user runs `bdb export --region <name-or-id> --output <path>.tblight.zip`
- **THEN** the CLI writes a deterministic `.tblight.zip` archive (or `.tblight.json` when requested) that passes `catalog_pkg` validation and embeds `sandsteinklettern.de` (Jörg Brutscher) attribution in both manifest and payload

#### Scenario: Importing a region supports dry-run preview and idempotent `KEY_BDB` refresh
- **WHEN** a user runs `bdb import --region <name-or-id> --dry-run` followed by `bdb import --region <name-or-id> --mode fill-missing --yes` twice against a writable `TB6.sqlite`
- **THEN** the dry run reports entity counts without modifying the database, the first apply creates `<db>.previous` and merges the region with `KEY_BDB` populated while preserving all personal ascents and local notes, and the second apply adds and updates zero rows

#### Scenario: Missing target region fails fast with actionable guidance
- **WHEN** a user specifies a region or sector name/ID not present in the local `klefue.klf`
- **THEN** the CLI exits non-zero with a descriptive error and leaves the target database and output files untouched
