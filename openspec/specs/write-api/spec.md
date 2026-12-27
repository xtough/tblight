# write-api Specification

## Purpose

Provides consistent HTTP write endpoints for creating, updating, and safely deleting core
climbing logbook entities (Gipfel, Wege, and Begehungen with their Seilschaft rope-team
entries) against the SQLite runtime database, while keeping the backend decoupled from
the migration pipeline.

## Requirements

### Requirement: Write endpoints reject databases lacking integrity constraints
The system SHALL inspect SQLite schema metadata on startup or initial database access to
verify that primary key and foreign key constraints exist on the core writable tables
(`GIPFEL`, `WEGE`, `BEGEHUNGEN`, `SEILSCHAFT`). When constraints are absent, write
requests SHALL fail with HTTP 503 while read endpoints remain operational.

#### Scenario: Write request against un-constrained legacy database
- **WHEN** a client sends a `POST`, `PUT`, or `DELETE` request against a SQLite database
  whose core tables lack primary key or foreign key constraints
- **THEN** the system SHALL return HTTP 503 with an actionable error message and SHALL NOT
  modify the database

#### Scenario: Read requests remain available on un-constrained legacy database
- **WHEN** a client sends a `GET` request against a SQLite database lacking primary key or
  foreign key constraints
- **THEN** the system SHALL serve the read response normally

### Requirement: Create and update Gipfel records
The system SHALL provide `POST /api/gipfel` to create a summit and `PUT /api/gipfel/{gipfel_id}`
to update an existing summit, enforcing required fields and foreign key validity against
the database.

#### Scenario: Create a valid Gipfel
- **WHEN** a client sends `POST /api/gipfel` with a non-empty `GIPFEL` name and an existing
  `GEBIET_ID`
- **THEN** the system SHALL persist the new summit with an auto-generated unique `ID` and
  return HTTP 201 with the created summit record

#### Scenario: Create a Gipfel with non-existent Gebiet
- **WHEN** a client sends `POST /api/gipfel` with a `GEBIET_ID` that does not exist in `GEBIETE`
- **THEN** the system SHALL reject the request with HTTP 400 or HTTP 422 and leave the
  database unchanged

#### Scenario: Update an existing Gipfel
- **WHEN** a client sends `PUT /api/gipfel/{gipfel_id}` with valid updated summit fields
- **THEN** the system SHALL update the matching record and return HTTP 200 with the updated
  summit

#### Scenario: Update a non-existent Gipfel
- **WHEN** a client sends `PUT /api/gipfel/{gipfel_id}` for an `ID` that does not exist
- **THEN** the system SHALL return HTTP 404

### Requirement: Create and update Wege records
The system SHALL provide `POST /api/wege` to create a route and `PUT /api/wege/{weg_id}`
to update an existing route, enforcing required fields and foreign key validity (including
`GIPFEL_ID`, grade references, and route type).

#### Scenario: Create a valid Weg
- **WHEN** a client sends `POST /api/wege` with a non-empty `WEG` name and an existing
  `GIPFEL_ID`
- **THEN** the system SHALL persist the new route with an auto-generated unique `ID` and
  return HTTP 201 with the created route record

#### Scenario: Create a Weg with invalid parent summit or grade
- **WHEN** a client sends `POST /api/wege` with a `GIPFEL_ID` absent from `GIPFEL` or a
  `GRDX` absent from `GRADE`
- **THEN** the system SHALL reject the request with HTTP 400 or HTTP 422 and leave the
  database unchanged

#### Scenario: Update an existing Weg
- **WHEN** a client sends `PUT /api/wege/{weg_id}` with valid updated route fields
- **THEN** the system SHALL update the matching record and return HTTP 200 with the updated
  route

#### Scenario: Update a non-existent Weg
- **WHEN** a client sends `PUT /api/wege/{weg_id}` for an `ID` that does not exist
- **THEN** the system SHALL return HTTP 404

### Requirement: Create and update Begehungen with atomic Seilschaft entries
The system SHALL provide `POST /api/begehungen` and `PUT /api/begehungen/{beg_id}` to
create and update an ascent together with its `SEILSCHAFT` rope-team entries in a single
atomic database transaction.

#### Scenario: Log a new Begehung with Seilschaft entries
- **WHEN** a client sends `POST /api/begehungen` with an existing `WEG_ID`, a valid
  `YYYY-MM-DD` `DATUM`, and a list of valid `seilschaft` entries referencing existing
  `PERSONEN`, `BEGART`, and `BEGSTIL` records
- **THEN** the system SHALL persist the `BEGEHUNGEN` row and all `SEILSCHAFT` rows
  atomically and return HTTP 201 with the created ascent detail including `seilschaft`

#### Scenario: Rollback Begehung creation when a Seilschaft entry violates a constraint
- **WHEN** a client sends `POST /api/begehungen` with a valid `WEG_ID` and `DATUM` but a
  `seilschaft` entry referencing a non-existent `PERSON_ID`, `ART`, or `STIL`
- **THEN** the system SHALL roll back the entire transaction, return HTTP 400 or HTTP 422,
  and leave no orphaned `BEGEHUNGEN` row in the database

#### Scenario: Update an existing Begehung and replace its Seilschaft entries
- **WHEN** a client sends `PUT /api/begehungen/{beg_id}` with valid ascent fields and an
  updated `seilschaft` list
- **THEN** the system SHALL update the `BEGEHUNGEN` row and atomically replace its
  `SEILSCHAFT` rows, returning HTTP 200 with the updated ascent detail

#### Scenario: Reject invalid date format on Begehung write
- **WHEN** a client sends `POST /api/begehungen` or `PUT /api/begehungen/{beg_id}` with a
  `DATUM` value that is not a valid `YYYY-MM-DD` date
- **THEN** the system SHALL reject the request with HTTP 422 and leave the database
  unchanged

### Requirement: Safe two-step delete with foreign key dependency warning
The system SHALL provide `DELETE /api/gipfel/{gipfel_id}`, `DELETE /api/wege/{weg_id}`,
and `DELETE /api/begehungen/{beg_id}`. Before deleting a record, the system SHALL check
for dependent records across foreign key relationships; when dependents exist and explicit
cascade confirmation (`force=true`) is not provided, the system SHALL refuse the delete
with HTTP 409 and report affected dependent counts per table.

#### Scenario: Delete a record with no dependent rows
- **WHEN** a client sends `DELETE` for an existing `GIPFEL`, `WEG`, or `BEGEHUNG` that has
  no dependent rows in any child table
- **THEN** the system SHALL delete the record and return HTTP 200

#### Scenario: Warn before cascading delete of a Gipfel with Wege and Begehungen
- **WHEN** a client sends `DELETE /api/gipfel/{gipfel_id}` without `force=true` for a
  summit that has dependent `WEGE` (and optionally `BEGEHUNGEN` / `SEILSCHAFT`)
- **THEN** the system SHALL return HTTP 409 with a structured breakdown of affected
  dependent record counts by table and SHALL NOT delete any rows

#### Scenario: Confirmed cascading delete removes dependents atomically
- **WHEN** a client sends `DELETE /api/gipfel/{gipfel_id}?force=true`,
  `DELETE /api/wege/{weg_id}?force=true`, or `DELETE /api/begehungen/{beg_id}?force=true`
- **THEN** the system SHALL delete all dependent child records and the target record in a
  single atomic transaction and return HTTP 200 with the deleted counts

#### Scenario: Delete a non-existent record
- **WHEN** a client sends `DELETE` for a `GIPFEL`, `WEG`, or `BEGEHUNG` `ID` that does not
  exist
- **THEN** the system SHALL return HTTP 404

### Requirement: Read-only lookup endpoints for write foreign keys
The system SHALL expose read-only lookup endpoints `/api/begart`, `/api/begstil`,
`/api/gipfeltypen`, and `/api/wegetypen` returning valid lookup records so API clients can
populate foreign key references without inspecting the database directly.

#### Scenario: Retrieve write lookup tables
- **WHEN** a client sends `GET` to `/api/begart`, `/api/begstil`, `/api/gipfeltypen`, or
  `/api/wegetypen`
- **THEN** the system SHALL return HTTP 200 with the ordered list of rows from the
  corresponding lookup table

### Requirement: Backend database path is configurable for isolated testing
The backend application SHALL allow its SQLite database path to be configured externally
(without importing or invoking migration modules) so automated unit tests can execute
against isolated temporary SQLite databases in CI environments without Firebird or a
committed `TB6.sqlite` file.

#### Scenario: Automated API tests run against an isolated temporary database
- **WHEN** the application is configured with a temporary SQLite database path
- **THEN** all read and write endpoints SHALL operate exclusively against that database
  without touching any default repository `TB6.sqlite` file

### Requirement: Create, update, and delete Tagesnotiz day notes
The system SHALL provide `POST /api/tagesnotizen`, `PUT /api/tagesnotizen/{notiz_id}`, and `DELETE /api/tagesnotizen/{notiz_id}` to manage `TAGESNOTIZ` records for the active `NUTZER` (lowest `NUTZER.ID`). Write requests SHALL verify SQLite schema integrity (including `TAGESNOTIZ` constraints), validate `DATUM` as `YYYY-MM-DD`, validate `PRIVAT`/`DRUCKEN` as `'F'`/`'T'`, require non-empty `TITEL` or `NOTIZ`, and reject writes without an active `NUTZER`.

#### Scenario: Create a valid Tagesnotiz for the active NUTZER
- **WHEN** a client sends `POST /api/tagesnotizen` with a valid `DATUM` (`YYYY-MM-DD`), a non-empty `TITEL` or `NOTIZ`, and optional `PRIVAT` (`'F'`/`'T'`) against a database with a resolved `NUTZER`
- **THEN** the system persists the row linked to the active `NUTZER.ID` and returns HTTP 201 with the created `TAGESNOTIZ` record

#### Scenario: Update an existing Tagesnotiz
- **WHEN** a client sends `PUT /api/tagesnotizen/{notiz_id}` with updated `TITEL`, `NOTIZ`, and/or `PRIVAT` fields for an existing day note
- **THEN** the system updates the record and returns HTTP 200 with the updated `TAGESNOTIZ` record

#### Scenario: Delete an existing Tagesnotiz
- **WHEN** a client sends `DELETE /api/tagesnotizen/{notiz_id}` for an existing day note
- **THEN** the system deletes the row and returns HTTP 200 with `{"deleted": {"TAGESNOTIZ": 1}}`

#### Scenario: Reject invalid date, empty content, missing NUTZER, or missing record
- **WHEN** a client sends a `TAGESNOTIZ` create/update with an invalid `DATUM`, with both `TITEL` and `NOTIZ` empty, or against a database with no `NUTZER` row (or updates/deletes a non-existent `notiz_id`)
- **THEN** the system rejects invalid payloads or missing `NUTZER` with HTTP 422 (and missing `notiz_id` with HTTP 404) without modifying the database

### Requirement: Create and update Personen records
The system SHALL provide `POST /api/personen` and `PUT /api/personen/{person_id}` to create and update `PERSONEN` records. Write requests SHALL verify `PERSONEN` schema integrity (returning HTTP 503 if missing), require at least one non-empty `NAME` or `VORNAME`, validate optional `GEB` and `GEST` as `YYYY-MM-DD`, and return HTTP 201 on create or HTTP 200 on update (HTTP 404 when updating a non-existent person).

#### Scenario: Create a valid Person with full metadata
- **WHEN** a client sends `POST /api/personen` with `VORNAME`, `NAME`, optional `SPITZNAME`, valid `YYYY-MM-DD` `GEB`, `NOTIZ`, and `PRIOR`
- **THEN** the system persists the new `PERSONEN` row with an auto-generated unique `ID` and returns HTTP 201 with the created person detail

#### Scenario: Create a Person with only a first name or only a last name
- **WHEN** a client sends `POST /api/personen` with a non-empty `VORNAME` and an omitted or empty `NAME` (or vice versa)
- **THEN** the system accepts the record, stores blank optional fields as `NULL`, and returns HTTP 201

#### Scenario: Reject Person write when both NAME and VORNAME are empty
- **WHEN** a client sends `POST /api/personen` or `PUT /api/personen/{person_id}` with both `NAME` and `VORNAME` empty or whitespace-only
- **THEN** the system rejects the request with HTTP 422 and leaves the database unchanged

#### Scenario: Reject invalid birth or death date on Person write
- **WHEN** a client sends `POST /api/personen` or `PUT /api/personen/{person_id}` with a non-empty `GEB` or `GEST` that is not a valid `YYYY-MM-DD` date
- **THEN** the system rejects the request with HTTP 422 and leaves the database unchanged

#### Scenario: Update an existing Person
- **WHEN** a client sends `PUT /api/personen/{person_id}` with valid updated fields for an existing person
- **THEN** the system updates the matching `PERSONEN` record and returns HTTP 200 with the updated person detail

#### Scenario: Update a non-existent Person
- **WHEN** a client sends `PUT /api/personen/{person_id}` for an `ID` that does not exist
- **THEN** the system returns HTTP 404

### Requirement: Safe two-step delete for Personen with Nutzer protection
The system SHALL provide `DELETE /api/personen/{person_id}` with schema-integrity checks. It SHALL return HTTP 404 for unknown IDs, SHALL refuse deleting any person referenced by `NUTZER` with HTTP 409 even when `force=true`, and for persons referenced by `SEILSCHAFT` SHALL return HTTP 409 with dependent counts unless `force=true` is passed — in which case it SHALL remove only that person's `SEILSCHAFT` rows and the `PERSONEN` row atomically without deleting `BEGEHUNGEN`.

#### Scenario: Delete an unreferenced Person
- **WHEN** a client sends `DELETE /api/personen/{person_id}` for an existing person with no `NUTZER` or `SEILSCHAFT` references
- **THEN** the system deletes the `PERSONEN` row and returns HTTP 200 with `{"deleted": {"PERSONEN": 1}}`

#### Scenario: Refuse deleting a Person referenced by NUTZER
- **WHEN** a client sends `DELETE /api/personen/{person_id}` with or without `force=true` for a person referenced by `NUTZER.PERSON`
- **THEN** the system returns HTTP 409 explaining that a logbook user record references this person and leaves the database unchanged

#### Scenario: Warn before deleting a Person referenced by SEILSCHAFT
- **WHEN** a client sends `DELETE /api/personen/{person_id}` without `force=true` for a non-`NUTZER` person who appears in `SEILSCHAFT`
- **THEN** the system returns HTTP 409 with a structured `dependents` breakdown reporting the `SEILSCHAFT` count and leaves the database unchanged

#### Scenario: Confirmed delete removes only the person's SEILSCHAFT entries
- **WHEN** a client sends `DELETE /api/personen/{person_id}?force=true` for a non-`NUTZER` person who appears in `SEILSCHAFT`
- **THEN** the system atomically deletes that person's `SEILSCHAFT` rows and the `PERSONEN` row, preserves all `BEGEHUNGEN` rows and other participants' `SEILSCHAFT` rows, and returns HTTP 200 with the deleted counts

#### Scenario: Delete a non-existent Person
- **WHEN** a client sends `DELETE /api/personen/{person_id}` for an `ID` that does not exist
- **THEN** the system returns HTTP 404
