# sqlite-backup-restore Specification

## Purpose

Provides corruption-safe atomic online backups of the entire SQLite runtime database (`.sqlite` and `.sqlite.zip` with manifest metadata and SHA-256 checksum) and safe validated full-database replacement/restore with automatic rolling `.previous` rollback snapshots across both CLI and HTTP API.

## Requirements

### Requirement: Atomic online SQLite backup via CLI
The system SHALL provide a standalone CLI (`backup_db.py backup`) that creates a consistent, corruption-safe snapshot of the entire SQLite database using SQLite's online backup mechanism rather than raw file copying, supporting both raw `.sqlite` and zipped `.sqlite.zip` outputs.

#### Scenario: Create a zipped backup archive with manifest via CLI
- **WHEN** a user runs `backup_db.py backup --db <src> --output <dst>.sqlite.zip`
- **THEN** the CLI SHALL create a valid ZIP archive at `<dst>.sqlite.zip` containing the online SQLite snapshot and a `manifest.json` with UTC timestamp, format version, application identifier, table count, snapshot filename, byte size, and SHA-256 checksum matching the archived SQLite file

#### Scenario: Create a raw SQLite backup via CLI
- **WHEN** a user runs `backup_db.py backup --db <src> --output <dst>.sqlite --format sqlite`
- **THEN** the CLI SHALL atomically write a valid, readable SQLite database snapshot to `<dst>.sqlite` whose data matches `<src>` without modifying `<src>`

#### Scenario: Refuse to overwrite existing backup output without force
- **WHEN** `<dst>` already exists and a user runs `backup_db.py backup --db <src> --output <dst>` without `--force`
- **THEN** the CLI SHALL exit non-zero with an error message and leave the existing file unchanged

#### Scenario: Fail cleanly when source database is missing
- **WHEN** the source database path does not exist and a user runs `backup_db.py backup --db <missing> --output <dst>`
- **THEN** the CLI SHALL exit non-zero with an error message and SHALL NOT create `<dst>` or an empty source file

### Requirement: Safe validated full-database restore via CLI
The system SHALL provide a CLI command (`backup_db.py restore`) that stages a `.sqlite` or `.sqlite.zip` backup, verifies archive integrity and manifest checksum when present, validates SQLite and application schema integrity, snapshots any existing target database atomically to `<target>.previous`, and atomically promotes the validated candidate.

#### Scenario: Restore a valid zipped backup over an existing database
- **WHEN** a user runs `backup_db.py restore --db <target> --input <backup>.sqlite.zip --yes` against an existing `<target>` database
- **THEN** the CLI SHALL verify the manifest SHA-256 checksum, validate SQLite integrity, foreign keys, and core table constraints, save an online snapshot of the previous `<target>` to `<target>.previous`, and atomically replace `<target>` with the restored database

#### Scenario: Restore a valid raw SQLite backup onto a missing target path
- **WHEN** `<target>` does not yet exist and a user runs `backup_db.py restore --db <target> --input <backup>.sqlite --yes`
- **THEN** the CLI SHALL validate the candidate database and atomically promote it to `<target>` without requiring a pre-existing database or creating `<target>.previous`

#### Scenario: Reject backup with corrupted manifest checksum
- **WHEN** a `.sqlite.zip` archive has a `manifest.json` whose `sha256` does not match the archived SQLite file
- **THEN** `backup_db.py restore` SHALL exit non-zero with a checksum mismatch error and SHALL leave `<target>` and `<target>.previous` unchanged

#### Scenario: Reject candidate failing integrity, foreign key, or schema checks
- **WHEN** a restore input is not a valid SQLite database, fails `PRAGMA integrity_check`, has `PRAGMA foreign_key_check` violations, or lacks required primary/foreign keys on core writable tables (`GIPFEL`, `WEGE`, `BEGEHUNGEN`, `SEILSCHAFT`)
- **THEN** `backup_db.py restore` SHALL exit non-zero reporting the validation failure and SHALL leave `<target>` and `<target>.previous` untouched

#### Scenario: Reject unsafe or ambiguous ZIP archives
- **WHEN** a `.sqlite.zip` input contains path traversal entries, zero `.sqlite` files, or more than one `.sqlite` file
- **THEN** `backup_db.py restore` SHALL exit non-zero with a descriptive validation error and SHALL leave `<target>` untouched

#### Scenario: Require explicit confirmation when replacing an existing database via CLI
- **WHEN** `<target>` already exists and a user runs `backup_db.py restore --db <target> --input <backup>` without `--yes` in non-interactive mode (or declines interactive confirmation)
- **THEN** the CLI SHALL abort without modifying `<target>` or creating `<target>.previous`

### Requirement: Backup CLI exposes self-describing help
The backup and restore CLI (`backup_db.py`, `backup_db.py backup`, and `backup_db.py restore`) SHALL support `--help` (and `-h`), printing usage, options, and `TB_DB_PATH` environment variable documentation and exiting with status 0 without modifying any files.

#### Scenario: Invoke help on backup CLI and subcommands
- **WHEN** a user runs `backup_db.py --help`, `backup_db.py backup --help`, or `backup_db.py restore --help`
- **THEN** each command SHALL exit with status 0, print usage and option descriptions to stdout, and create or modify no files

### Requirement: HTTP API provides database backup status and atomic downloads
The backend SHALL expose `GET /api/backup/status` to report active database metadata and rolling `.previous` availability, and `GET /api/backup` to download a freshly generated atomic online backup in `.sqlite.zip` (default) or `.sqlite` format.

#### Scenario: Query backup status when database is present
- **WHEN** a client sends `GET /api/backup/status` while the configured database exists
- **THEN** the backend SHALL return HTTP 200 with JSON reporting database availability, filename, byte size, last modified UTC timestamp, whether `<db>.previous` exists (with its size and timestamp if present), and summary counts of areas, summits, routes, and ascents

#### Scenario: Query backup status when database is missing
- **WHEN** a client sends `GET /api/backup/status` while the configured database file does not exist
- **THEN** the backend SHALL return HTTP 200 with `exists: false` without creating an empty database file on disk

#### Scenario: Download zipped online backup via HTTP API
- **WHEN** a client sends `GET /api/backup` (or `GET /api/backup?format=zip`) against an existing database
- **THEN** the backend SHALL return HTTP 200 with a ZIP payload containing an online SQLite snapshot and matching `manifest.json`, a timestamped `.sqlite.zip` `Content-Disposition` filename, and `Cache-Control: no-store`

#### Scenario: Download raw SQLite backup via HTTP API
- **WHEN** a client sends `GET /api/backup?format=sqlite` against an existing database
- **THEN** the backend SHALL return HTTP 200 with a valid SQLite database payload and a timestamped `.sqlite` `Content-Disposition` filename

#### Scenario: Reject invalid backup format or missing database on download
- **WHEN** a client sends `GET /api/backup?format=invalid` or requests a backup while the database is missing
- **THEN** the backend SHALL return HTTP 422 for an unsupported format and HTTP 503 when the database is missing, without creating any database file

### Requirement: HTTP API supports safe validated full-database restore
The backend SHALL expose `POST /api/backup/restore` to accept a streamed `.sqlite` or `.sqlite.zip` backup upload, validate it via the same `stage -> validate -> .previous -> promote` pipeline, and reset cached schema-integrity state after promotion.

#### Scenario: Restore a valid backup via HTTP API
- **WHEN** a client uploads a valid `.sqlite` or `.sqlite.zip` backup to `POST /api/backup/restore`
- **THEN** the backend SHALL validate the staged candidate, snapshot the previously active database to `<db>.previous`, atomically promote the candidate, clear cached schema-integrity state, and return HTTP 200 with a JSON summary (including restored table count, counts of core records, and whether `.previous` was written)

#### Scenario: Reject invalid upload via HTTP API without altering active database
- **WHEN** a client uploads a corrupted file, an archive with a bad SHA-256 checksum, a database with foreign-key violations, or an unconstrained legacy SQLite file to `POST /api/backup/restore`
- **THEN** the backend SHALL return HTTP 422 with a descriptive error detail, leave the active database and `<db>.previous` unchanged, and clean up staged temporary files

#### Scenario: Schema-integrity cache resets immediately after restore
- **WHEN** the active database was previously cached as un-writable (missing PK/FK constraints, returning HTTP 503 on writes) and a valid constrained backup is restored via `POST /api/backup/restore`
- **THEN** subsequent write requests (such as `POST /api/gipfel`) SHALL immediately re-evaluate the restored database and succeed without restarting the backend

#### Scenario: Reject empty or oversized restore uploads
- **WHEN** a client sends an empty body or an upload exceeding the configured maximum size limit to `POST /api/backup/restore`
- **THEN** the backend SHALL reject the request with HTTP 400 (empty) or HTTP 413 (oversized) and leave the active database untouched
