# Spec Delta

## ADDED Requirements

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
