# api-contract Specification

## Purpose

Defines the typed OpenAPI contract between the backend HTTP API and the frontend client so request parameters, request bodies, and response payloads share a single backend source of truth and contract drift fails type checking automatically.

## Requirements

### Requirement: Backend OpenAPI schema declares explicit response schemas for all API endpoints
The backend OpenAPI document SHALL declare an explicit structured response schema (not an empty untyped object schema) for the success response of every JSON API endpoint (`GET`, `POST`, `PUT`, `DELETE`) under `/api/`, and SHALL declare binary media types for the database backup download endpoint (`GET /api/backup`).

#### Scenario: Every JSON API operation publishes a typed success schema
- **WHEN** the backend OpenAPI document is inspected
- **THEN** every JSON operation under `/api/` has a `200` or `201` `application/json` response schema that defines concrete properties, array items, or union variants instead of an empty `{}` schema

#### Scenario: Tree endpoints publish enumerated levels and discriminated responses
- **WHEN** the OpenAPI entries for `GET /api/wege/tree` and `GET /api/begehungen/tree` are inspected
- **THEN** their `level` query parameters list only the supported level strings and their `200` response schemas discriminate each variant by its `level` field

#### Scenario: Backup download publishes binary response media types
- **WHEN** the OpenAPI entry for `GET /api/backup` is inspected
- **THEN** its `200` response declares binary media types (`application/zip` and `application/vnd.sqlite3`) rather than an untyped JSON schema

### Requirement: Backend response validation preserves existing runtime payloads
Enforcing response schemas on backend endpoints SHALL preserve all response fields relied upon by the UI and API tests and SHALL continue returning HTTP 200 with `{}` when a detail `GET` endpoint requests a non-existent ID.

#### Scenario: Existing detail and list payloads remain backward-compatible
- **WHEN** read and write API endpoints are called against a populated SQLite database
- **THEN** every returned record contains all expected fields and types without stripping fields required by existing views or write-endpoint callers

#### Scenario: Missing detail record still returns empty JSON object
- **WHEN** a client requests a non-existent ID from `/api/laender/{id}`, `/api/regionen/{id}`, `/api/gebiete/{id}`, `/api/gipfelgruppen/{id}`, `/api/gipfel/{id}`, `/api/wege/{id}`, `/api/begehungen/{id}`, or `/api/personen/{id}`
- **THEN** the backend returns HTTP 200 with body `{}`

### Requirement: OpenAPI schema can be exported offline without a database or server
The repository SHALL provide a command-line export entry point that writes the backend OpenAPI JSON document to a specified output path without starting an HTTP server and without requiring `TB6.sqlite` to exist on disk.

#### Scenario: Offline export in a clean environment without a database
- **WHEN** the OpenAPI export command is executed in a checkout where no SQLite database file exists and no server is running
- **THEN** it exits with status 0 and writes a valid OpenAPI 3.1 JSON document containing all `/api/` operations

### Requirement: Frontend API contract is verified against the exported OpenAPI schema
Frontend type checking and production builds SHALL generate TypeScript types from the exported OpenAPI schema and check frontend API endpoint paths, path/query parameters, JSON request bodies, and JSON response types against those generated types.

#### Scenario: Backend contract change causes frontend typecheck failure
- **WHEN** a backend endpoint renames or removes a response field or query parameter used by the frontend and the OpenAPI schema is re-exported
- **THEN** frontend type checking fails with a compile-time error identifying the mismatch

#### Scenario: Non-2xx API responses preserve frontend error semantics
- **WHEN** a typed API call receives an HTTP 4xx or 5xx response from the backend
- **THEN** the frontend API layer rejects with an `ApiError` carrying the HTTP status code and parsed error detail so UI error states and mutations behave unchanged

### Requirement: Generated API contract files stay excluded from version control and exported once in CI
Generated OpenAPI JSON files and generated TypeScript schema files SHALL be git-ignored so setup, type checking, testing, and builds leave a clean working tree. Continuous integration SHALL export the OpenAPI schema once in the backend job and pass it to the frontend job for code generation and verification.

#### Scenario: Clean working tree after local build and checks
- **WHEN** a contributor runs setup or frontend typecheck, test, and build commands in a clean checkout
- **THEN** `git status` reports no untracked or modified generated schema or TypeScript files

#### Scenario: Single-export CI handoff detects drift
- **WHEN** CI runs on a pull request or push to `main`
- **THEN** the backend job exports the OpenAPI schema once as a workflow artifact and the frontend job consumes that artifact to generate types and run typecheck, lint, unit tests, and build without installing Python or re-running the backend export
