# sqlite-bootstrap Specification

## Purpose

Enables creating a lean, schema-valid SQLite runtime database from scratch without Firebird tooling, pruning migrated Tourenbuch VI databases down to the same canonical table set, exploring CLI options via `--help`, and handling missing databases safely in the backend without silently creating empty files.

## Requirements

### Requirement: Empty database bootstrap without Firebird
The system SHALL provide a standalone CLI (`init_db.py`) that initializes a fresh SQLite runtime database (`TB6.sqlite` by default, or a specified path) using committed schema and reference seed files, without requiring Firebird tools or a Tourenbuch VI backup.

#### Scenario: Initialize a new database at the default or specified path
- **WHEN** a user runs `init_db.py --db <path>` targeting a path that does not yet exist
- **THEN** the system SHALL create a valid SQLite database at `<path>` containing the 47 canonical runtime tables with primary key and foreign key constraints, secondary indexes, planner statistics (`sqlite_stat1`), and zero foreign key violations

#### Scenario: Fresh database excludes legacy and TB6-desktop-only tables
- **WHEN** a database is initialized with `init_db.py`
- **THEN** the database SHALL NOT contain any of the 62 non-canonical tables (including `IMPORT_*`, `TMP_*`, `SPELL_*`, `DB_INTERNA*`, `DB_DATENUPDATELOG`, `DB_URL`, `TBO_*`, `TTKATALOGGIPFEL`, `TOPGIPFEL_SSZ`, `COUNT_GIPFELBEST`, `V_MINBEG_GIPFEL`, `WEGE_VERSIONEN`, `KARTEN`, `KOORDINATEN`, `REPORTS`, `MONATSNAMEN`, `VERSUCH`, `PHRASEN`, `ZETTELWEGE`, `LESEZEICHEN`, `MARKIERUNGEN`, `BILDER`, `AUTOREN`, `KOMMENTARE`, `PERSONENGRUPPEN`, `VPG`, `SL`, `SLBEGEHUNGEN`, `VSLA`, `VSLC`, `VSLS`, `ALPORTE`, and `ORTSTYPEN`)

### Requirement: Reference lookup data is pre-seeded without personal records
A freshly initialized database SHALL contain the 27 static reference lookup tables required by the application and SHALL contain zero personal or climbing catalog records (`REGIONEN`, `GEBIETE`, `GIPFEL`, `WEGE`, `BEGEHUNGEN`, `SEILSCHAFT`, `PERSONEN`, `NUTZER`).

#### Scenario: Lookup endpoints work immediately on a freshly initialized database
- **WHEN** the backend serves read requests for `/api/grade_lookup`, `/api/begart`, `/api/begstil`, `/api/gipfeltypen`, and `/api/wegetypen` against a freshly initialized database
- **THEN** every lookup endpoint SHALL return HTTP 200 with populated reference rows

#### Scenario: Fresh database contains no personal or user-specific rows
- **WHEN** a database is initialized with `init_db.py` without owner flags
- **THEN** `PERSONEN`, `NUTZER`, `REGIONEN`, `GEBIETE`, `GIPFEL`, `WEGE`, `BEGEHUNGEN`, `SEILSCHAFT`, `TAGESNOTIZ`, and `VTAG` SHALL each have 0 rows, and `TAGS` SHALL contain only built-in system tags

### Requirement: Fresh database satisfies write integrity and index expectations
A freshly initialized database SHALL satisfy the backend's writable schema integrity check, enforce foreign keys, and include the foreign-key and hot-path secondary indexes together with `ANALYZE` statistics.

#### Scenario: Backend accepts writes against a freshly initialized database
- **WHEN** a database initialized with `init_db.py` has a `REGIONEN` and `GEBIETE` record added and a client sends `POST /api/gipfel`
- **THEN** the backend SHALL accept the write and return HTTP 201

#### Scenario: Foreign-key and hot-path indexes are present on a freshly initialized database
- **WHEN** a database is initialized with `init_db.py`
- **THEN** secondary indexes SHALL exist on `WEGE(GRDX)`, `BEGEHUNGEN(DATUM)`, `SEILSCHAFT(PERSON_ID, VERSUCH, BEGEHUNG_ID)`, `VC(WEG_ID, C)`, `VS(WEG_ID, S)`, `VA(WEG_ID, A)`, `VN(WEG_ID, N)`, and every referencing foreign-key column not already covered by a single-column primary key or composite leftmost prefix

### Requirement: Optional initial logbook owner creation
The bootstrap CLI SHALL support optionally creating the initial logbook owner (`PERSONEN` and linked `NUTZER` record) during initialization when owner name options are supplied.

#### Scenario: Initialize database with an initial owner
- **WHEN** a user runs `init_db.py --db <path> --owner-first-name "Ada" --owner-last-name "Lovelace" --owner-nickname "Ada"`
- **THEN** the initialized database SHALL contain one `PERSONEN` row for `"Ada Lovelace"` (`SPITZNAME = "Ada"`) and one `NUTZER` row referencing that person, and `GET /api/owner` SHALL resolve that person as the logbook owner

#### Scenario: Reject incomplete owner arguments
- **WHEN** a user provides only one of `--owner-first-name` or `--owner-last-name` (or blank values)
- **THEN** `init_db.py` SHALL exit non-zero with a clear validation error and SHALL NOT create or modify the target database file

### Requirement: Overwrite protection and atomic creation
The bootstrap CLI SHALL refuse to overwrite an existing database file unless `--force` is explicitly provided, and SHALL write atomically so a failed initialization never leaves a partial or corrupted database at the target path.

#### Scenario: Refuse to overwrite existing database without force
- **WHEN** `<path>` already exists and a user runs `init_db.py --db <path>` without `--force`
- **THEN** `init_db.py` SHALL exit non-zero with an error message and leave the existing file unchanged

#### Scenario: Overwrite existing database when force is explicitly specified
- **WHEN** `<path>` already exists and a user runs `init_db.py --db <path> --force`
- **THEN** `init_db.py` SHALL replace `<path>` with a freshly initialized database

### Requirement: Standalone database cleanup to canonical schema
The system SHALL provide a standalone CLI (`clean_db.py`) that prunes non-canonical tables from an existing SQLite database down to the 47 canonical runtime tables while preserving all rows in canonical tables, verifying foreign-key and database integrity, and compacting the output (`VACUUM` and `ANALYZE`).

#### Scenario: Dry-run reports non-canonical tables without modifying the database
- **WHEN** a user runs `clean_db.py --db <src> --dry-run` against a migrated database containing non-canonical tables
- **THEN** `clean_db.py` SHALL print each non-canonical table and its row count, exit 0, and leave `<src>` untouched

#### Scenario: Clean to a separate output file preserves the source database
- **WHEN** a user runs `clean_db.py --db <src> --output <dst>` against a migrated database
- **THEN** `clean_db.py` SHALL write a valid SQLite database to `<dst>` containing only canonical tables with all canonical rows intact, zero foreign-key violations, `PRAGMA integrity_check` OK, and leave `<src>` unmodified

#### Scenario: Clean in-place backs up the original database before atomic replacement
- **WHEN** a user runs `clean_db.py --db <path> --in-place` against a migrated database
- **THEN** `clean_db.py` SHALL save a backup of the pre-clean database at `<path>.previous`, atomically replace `<path>` with the validated cleaned database, and leave zero non-canonical tables in `<path>`

#### Scenario: Refuse to overwrite output target without force
- **WHEN** `<dst>` already exists and a user runs `clean_db.py --db <src> --output <dst>` without `--force`
- **THEN** `clean_db.py` SHALL exit non-zero and leave both `<src>` and `<dst>` unchanged

### Requirement: CLI entry points expose self-describing help
All new and modified CLI entry points (`init_db.py`, `clean_db.py`, and `app.py`) SHALL support `--help` (and `-h`), printing usage, options, and environment variable notes and exiting with code 0 without modifying any database.

#### Scenario: Invoke help on bootstrap, cleanup, and backend CLIs
- **WHEN** a user runs `init_db.py --help`, `clean_db.py --help`, or `app.py --help`
- **THEN** each command SHALL exit with status 0, print usage and option descriptions to stdout, and create or modify no files

### Requirement: Backend handles missing database safely without creating empty files
When the configured SQLite database file does not exist, the backend SHALL NOT create an empty database file on disk, SHALL return HTTP 503 with an actionable error message on API requests, and SHALL fail fast on CLI startup with actionable remediation guidance.

#### Scenario: API read request when database file is missing
- **WHEN** the configured database path does not exist and a client sends `GET /api/stats` or `GET /api/wege`
- **THEN** the backend SHALL return HTTP 503 with a message naming the missing path and pointing to `init_db.py`, and SHALL NOT create a file at the database path

#### Scenario: API write request when database file is missing
- **WHEN** the configured database path does not exist and a client sends `POST /api/gipfel`
- **THEN** the backend SHALL return HTTP 503 with a message naming the missing path and pointing to `init_db.py`, and SHALL NOT create a file at the database path

#### Scenario: Backend CLI startup when database file is missing
- **WHEN** a user invokes `app.py` (with or without `--api-only`) and the resolved database file does not exist
- **THEN** `app.py` SHALL print an actionable error message pointing to `init_db.py` (as well as backup restore and migration options) to stderr, exit non-zero, and NOT create an empty database file
