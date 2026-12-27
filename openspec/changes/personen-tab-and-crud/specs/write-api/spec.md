## ADDED Requirements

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
