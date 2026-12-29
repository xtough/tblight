# Spec Delta

## ADDED Requirements

### Requirement: Nutzer creation endpoint publishes explicit typed OpenAPI schemas
The backend OpenAPI document SHALL declare explicit typed request and HTTP 201 response schemas for `POST /api/nutzer` (`PERSON` input and `ID`, `PERSON`, `NAME`, `VORNAME`, `SPITZNAME`, `IS_OWNER` response fields) while preserving read-only `GET /api/owner`. Frontend API types generated offline from that schema SHALL type-check Nutzer creation calls without hand-maintained interfaces.

#### Scenario: Offline OpenAPI export declares typed POST /api/nutzer schema
- **WHEN** the backend OpenAPI document is exported offline without a database
- **THEN** `POST /api/nutzer` declares a typed JSON request body requiring `PERSON` and a structured `201` `application/json` response schema containing `ID`, `PERSON`, `NAME`, `VORNAME`, `SPITZNAME`, and `IS_OWNER`

#### Scenario: Frontend contract verification catches Nutzer schema drift
- **WHEN** a request or response field of `POST /api/nutzer` used by the frontend changes incompatibly in the backend
- **THEN** regenerated frontend TypeScript types cause frontend type checking to fail at compile time
