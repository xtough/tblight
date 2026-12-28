# Spec Delta

## ADDED Requirements

### Requirement: Summit map endpoint publishes explicit typed OpenAPI schemas
The backend OpenAPI document SHALL declare an explicit structured response schema and query parameter contract for `GET /api/gipfel/map`, including enumerated live climbing status values (`led`, `follow`, `attempt`, `unclimbed`, `climbed`), typed positioned summit marker items, coverage totals (`total`, `positioned`, `unpositioned`), and unpositioned summit references. Frontend map queries SHALL type-check against the offline-generated schema without hand-maintained interfaces.

#### Scenario: Offline OpenAPI export includes typed summit map schema
- **WHEN** `scripts/export_openapi.py` exports the backend OpenAPI document without a running server or SQLite file
- **THEN** `/api/gipfel/map` declares explicit query parameters and a structured response schema with enumerated climbing status values and typed marker and unpositioned-summit item models

#### Scenario: Frontend map query uses generated contract types
- **WHEN** frontend codegen and type checking run against the exported OpenAPI document
- **THEN** `GET /api/gipfel/map` request parameters and response handling compile cleanly against generated types with zero hand-written duplicate response interfaces
