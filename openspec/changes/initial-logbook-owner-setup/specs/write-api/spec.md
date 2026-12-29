# Spec Delta

## ADDED Requirements

### Requirement: Create initial Nutzer logbook owner record
The system SHALL provide `POST /api/nutzer` accepting a positive `PERSON` identifier to create the initial `NUTZER` logbook-owner record linked to an existing `PERSONEN` row. The endpoint SHALL require compatible `NUTZER` and `PERSONEN` schema integrity (returning HTTP 503 if missing), refuse creation with HTTP 409 when any `NUTZER` row already exists, return HTTP 404 for a nonexistent person, and return HTTP 201 with the created `NUTZER` record.

#### Scenario: Promote an existing person to initial logbook owner
- **WHEN** a client sends `POST /api/nutzer` with `{"PERSON": 1}` against a database with person 1 and zero `NUTZER` rows
- **THEN** the system persists a `NUTZER` row referencing person 1 (setting `AVATAR` to `'F'` when required by the schema), returns HTTP 201 with the created record (`ID`, `PERSON`, `NAME`, `VORNAME`, `SPITZNAME`, `IS_OWNER: true`), and subsequent `GET /api/owner` requests resolve person 1 as the logbook owner

#### Scenario: Refuse creating a Nutzer when one already exists
- **WHEN** a client sends `POST /api/nutzer` against a database that already contains a `NUTZER` record
- **THEN** the system returns HTTP 409 with an explanatory message and leaves the database unchanged

#### Scenario: Reject nonexistent or invalid person identifier
- **WHEN** a client sends `POST /api/nutzer` with a `PERSON` ID that does not exist in `PERSONEN` (or with a non-positive/missing `PERSON` value)
- **THEN** the system returns HTTP 404 for an unknown `PERSON` ID (or HTTP 422 for an invalid payload) and leaves the database unchanged

#### Scenario: Reject Nutzer creation on database lacking NUTZER or PERSONEN integrity
- **WHEN** a client sends `POST /api/nutzer` against a database missing the `NUTZER` table, its `PERSON` foreign key to `PERSONEN`, or primary key constraints on `NUTZER` or `PERSONEN`
- **THEN** the system returns HTTP 503 with an actionable error message and leaves the database unchanged
