# Spec Delta

## ADDED Requirements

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
