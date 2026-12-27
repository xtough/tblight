## MODIFIED Requirements

### Requirement: Backend response validation preserves existing runtime payloads
Enforcing response schemas on backend endpoints SHALL preserve all response fields relied upon by the UI and API tests and SHALL continue returning HTTP 200 with `{}` when a detail `GET` endpoint requests a non-existent ID.

#### Scenario: Existing detail and list payloads remain backward-compatible
- **WHEN** read and write API endpoints are called against a populated SQLite database
- **THEN** every returned record contains all expected fields and types without stripping fields required by existing views or write-endpoint callers

#### Scenario: Missing detail record still returns empty JSON object
- **WHEN** a client requests a non-existent ID from `/api/laender/{id}`, `/api/regionen/{id}`, `/api/gebiete/{id}`, `/api/gipfelgruppen/{id}`, `/api/gipfel/{id}`, `/api/wege/{id}`, `/api/begehungen/{id}`, or `/api/personen/{id}`
- **THEN** the backend returns HTTP 200 with body `{}`
