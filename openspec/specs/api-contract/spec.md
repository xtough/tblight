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

### Requirement: Multi-pitch API publishes explicit metadata states and fields
OpenAPI SHALL explicitly type route-detail MSL availability/cardinality states, every returned MSL record and its raw/resolved fields, and route/ascent inline summaries. Missing optional schema SHALL remain distinguishable from known absence of MSL, and duplicate conflicts SHALL expose all available records without pretending a singular record was selected. Existing fields and missing-detail HTTP 200 empty-object behavior SHALL remain compatible.

#### Scenario: Detail and summary schemas
- **WHEN** the exported OpenAPI document is inspected
- **THEN** MSL detail includes explicit availability/cardinality states and typed record arrays, and extended route/ascent responses declare nullable summaries and raw/resolved route type fields

#### Scenario: Missing empty single and conflicting records
- **WHEN** route detail reads an unavailable MSL schema, no MSL row, one empty row, or multiple rows
- **THEN** responses distinguish all four cases without fabricating metadata or losing conflicting records

### Requirement: UIAA lookup exposes a typed ordered reference collection
GET /api/gradeuiaa SHALL publish and return typed GRDXUIAA/GRDUIAA records in ascending grade-index order. A missing optional lookup SHALL return HTTP 200 with an empty collection. UIAA records SHALL remain distinct from the Saxon grade lookup and SHALL NOT imply conversion of original grades.

#### Scenario: Canonical UIAA lookup
- **WHEN** a client requests GET /api/gradeuiaa against a seeded canonical database
- **THEN** HTTP 200 returns ordered reference records, including 14 = VI+, 15 = VII-, and 16 = VII

#### Scenario: Missing UIAA lookup
- **WHEN** GRADEUIAA is unavailable
- **THEN** the endpoint returns HTTP 200 with an empty typed collection and supported reads remain available

### Requirement: Generated contract covers atomic MSL writes and duplicate deletion
OpenAPI SHALL declare nested MSL input fields, nullable removal, and structured route responses for route POST/PUT, plus typed route/MSL path parameters and deleted counts for duplicate deletion. Offline frontend contract verification SHALL cover these inputs/outputs and new lookup/summary fields, without hand-maintained API interfaces or committed generated output.

#### Scenario: Omission clearing and deletion types
- **WHEN** frontend API types are generated from an offline export
- **THEN** route payloads support omitted MSL, a partial MSL object, nullable subfields, and explicit MSL null, and selected-row deletion has typed route/row IDs and a typed success response

#### Scenario: Contract drift is detected
- **WHEN** an MSL field, state, lookup property, or mutation path used by the frontend changes incompatibly in the backend contract
- **THEN** refreshed frontend contract checking reports a compile-time mismatch

### Requirement: Catalog import endpoints publish explicit typed OpenAPI schemas
The backend OpenAPI document SHALL declare explicit structured response schemas and enumerated `mode` query parameter values (`add-only`, `fill-missing`, `update-metadata`) for `POST /api/catalog/import/preview` and `POST /api/catalog/import`. Frontend API types generated offline from that schema SHALL type-check catalog import calls without hand-maintained response interfaces.

#### Scenario: Catalog import preview and apply publish typed schemas in offline OpenAPI export
- **WHEN** the backend OpenAPI document is exported offline without a database
- **THEN** `POST /api/catalog/import/preview` and `POST /api/catalog/import` both declare enumerated `mode` query parameters and structured `200` `application/json` schemas rather than untyped objects

#### Scenario: Frontend contract verification catches catalog import drift
- **WHEN** a catalog import response field or `mode` enum value used by the frontend changes incompatibly in the backend
- **THEN** regenerated frontend TypeScript types cause frontend type checking to fail at compile time

### Requirement: Nutzer creation endpoint publishes explicit typed OpenAPI schemas
The backend OpenAPI document SHALL declare explicit typed request and HTTP 201 response schemas for `POST /api/nutzer` (`PERSON` input and `ID`, `PERSON`, `NAME`, `VORNAME`, `SPITZNAME`, `IS_OWNER` response fields) while preserving read-only `GET /api/owner`. Frontend API types generated offline from that schema SHALL type-check Nutzer creation calls without hand-maintained interfaces.

#### Scenario: Offline OpenAPI export declares typed POST /api/nutzer schema
- **WHEN** the backend OpenAPI document is exported offline without a database
- **THEN** `POST /api/nutzer` declares a typed JSON request body requiring `PERSON` and a structured `201` `application/json` response schema containing `ID`, `PERSON`, `NAME`, `VORNAME`, `SPITZNAME`, and `IS_OWNER`

#### Scenario: Frontend contract verification catches Nutzer schema drift
- **WHEN** a request or response field of `POST /api/nutzer` used by the frontend changes incompatibly in the backend
- **THEN** regenerated frontend TypeScript types cause frontend type checking to fail at compile time

### Requirement: Summit map endpoint publishes explicit typed OpenAPI schemas
The backend OpenAPI document SHALL declare an explicit structured response schema and query parameter contract for `GET /api/gipfel/map`, including enumerated live climbing status values (`led`, `follow`, `attempt`, `unclimbed`, `climbed`), typed positioned summit marker items, coverage totals (`total`, `positioned`, `unpositioned`), and unpositioned summit references. Frontend map queries SHALL type-check against the offline-generated schema without hand-maintained interfaces.

#### Scenario: Offline OpenAPI export includes typed summit map schema
- **WHEN** `scripts/export_openapi.py` exports the backend OpenAPI document without a running server or SQLite file
- **THEN** `/api/gipfel/map` declares explicit query parameters and a structured response schema with enumerated climbing status values and typed marker and unpositioned-summit item models

#### Scenario: Frontend map query uses generated contract types
- **WHEN** frontend codegen and type checking run against the exported OpenAPI document
- **THEN** `GET /api/gipfel/map` request parameters and response handling compile cleanly against generated types with zero hand-written duplicate response interfaces
