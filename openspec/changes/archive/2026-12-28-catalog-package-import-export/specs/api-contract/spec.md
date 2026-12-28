# Spec Delta

## ADDED Requirements

### Requirement: Catalog import endpoints publish explicit typed OpenAPI schemas
The backend OpenAPI document SHALL declare explicit structured response schemas and enumerated `mode` query parameter values (`add-only`, `fill-missing`, `update-metadata`) for `POST /api/catalog/import/preview` and `POST /api/catalog/import`. Frontend API types generated offline from that schema SHALL type-check catalog import calls without hand-maintained response interfaces.

#### Scenario: Catalog import preview and apply publish typed schemas in offline OpenAPI export
- **WHEN** the backend OpenAPI document is exported offline without a database
- **THEN** `POST /api/catalog/import/preview` and `POST /api/catalog/import` both declare enumerated `mode` query parameters and structured `200` `application/json` schemas rather than untyped objects

#### Scenario: Frontend contract verification catches catalog import drift
- **WHEN** a catalog import response field or `mode` enum value used by the frontend changes incompatibly in the backend
- **THEN** regenerated frontend TypeScript types cause frontend type checking to fail at compile time
