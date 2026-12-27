# Spec Delta

## MODIFIED Requirements

### Requirement: Write endpoints reject databases lacking integrity constraints
The system SHALL inspect SQLite schema metadata on startup or initial database access to verify primary key and foreign key constraints on core writable tables (`GIPFEL`, `WEGE`, `BEGEHUNGEN`, `SEILSCHAFT`). Upper hierarchy and reorder writes SHALL additionally verify their affected tables, required columns, and applicable foreign keys. Missing integrity SHALL return HTTP 503 without weakening supported reads or migrating the database.

#### Scenario: Write request against un-constrained legacy database
- **WHEN** a client sends a `POST`, `PUT`, or `DELETE` request against a SQLite database whose core tables lack primary key or foreign key constraints
- **THEN** the system SHALL return HTTP 503 with an actionable error message and SHALL NOT modify the database

#### Scenario: Read requests remain available on un-constrained legacy database
- **WHEN** a client sends a `GET` request against a SQLite database lacking primary key or foreign key constraints
- **THEN** the system SHALL serve the read response normally

#### Scenario: Upper hierarchy write lacks required schema
- **WHEN** a hierarchy write or reorder targets a database lacking the required columns or applicable PK/FK constraints
- **THEN** it returns HTTP 503 without changing the database, while supported reads and unrelated writes remain available

## ADDED Requirements

### Requirement: Create and update upper hierarchy records
The system SHALL provide `POST` and `PUT /{id}` under `/api/laender`, `/api/regionen`, `/api/gebiete`, and `/api/gipfelgruppen`. It SHALL validate required names, country code, flags, and parent/lookup references, and return complete detail with HTTP 201 on create, HTTP 200 on update, or HTTP 404 for an unknown update target.

#### Scenario: Create and edit upper hierarchy metadata
- **WHEN** a valid country, region, area, or summit group is created or edited
- **THEN** country `NKZ/LAND/TYPISCH`, region `REGION/NAME2/LAND_ID/B/NOTIZ`, area `GEBIET/NAME2/REGION_ID/GESTEIN/SKALA/Q/B/NOTIZ`, and group `GRUPPE/GEBIET_ID/QGR/KINDFGR/B/NOTIZ` persist and are available in returned detail

#### Scenario: Invalid name flag or reference
- **WHEN** a payload has an empty required name or country code, a flag other than `T/F`, or a nonexistent parent or selected lookup
- **THEN** HTTP 422 is returned without changing any rows

#### Scenario: Nullable region country remains supported
- **WHEN** an existing region has no country and is edited without selecting one
- **THEN** its nullable `LAND_ID` remains supported rather than forcing a fabricated country

### Requirement: Edit payloads preserve unrelated stored metadata
Updates SHALL preserve omitted optional fields and collections; explicit null SHALL clear nullable fields and explicit empty collections SHALL clear those collections. Required fields SHALL remain validated. Edits SHALL NOT overwrite uneditable source keys, GUIDs, legacy metadata, or derived counters. Numeric zero SHALL remain valid where the lookup defines it.

#### Scenario: Metadata round-trip
- **WHEN** a fully populated detail is used to edit only its name or note
- **THEN** other editable metadata, relationships, flags, attribute memberships, and uneditable source metadata remain unchanged

#### Scenario: Omitted versus cleared attribute collections
- **WHEN** a route update omits an attribute collection or supplies an empty collection
- **THEN** omission preserves its existing rows and an empty collection removes only that collection's rows

#### Scenario: Zero protection and quality values
- **WHEN** an edit carries `SI = 0` or a quality/child-friendliness rating of zero
- **THEN** the valid value is persisted rather than treated as absent

### Requirement: Summit edits support groups and closure metadata
Summit writes SHALL support `GRUPPE_ID`, `KINDF`, `B`, `X`, `STATUS`, `SPERRDATAB`, and `SPERRDATBIS` alongside existing fields. A selected group's area SHALL match `GEBIET_ID`. Closure bounds SHALL accept empty/unset values and recurring non-leap day numbers `1..365`, including partial and year-crossing intervals.

#### Scenario: Set or clear a summit group
- **WHEN** a summit selects an existing group in its area or explicitly clears `GRUPPE_ID`
- **THEN** the group relationship persists or becomes null and detail ancestors reflect the resulting hierarchy

#### Scenario: Mismatched group and area
- **WHEN** a summit references a group in a different area
- **THEN** HTTP 422 rejects the write without changing the summit

#### Scenario: Seasonal closure edit
- **WHEN** a summit writes status and valid partial, normal, or wrap-around bounds
- **THEN** raw values persist without inventing a year, while a newly supplied bound outside the allowed range returns HTTP 422

### Requirement: Re-parenting maintains subtree consistency
Hierarchy updates SHALL support changing region country, area region, group area, summit area/group, and route summit. Moving a group SHALL atomically move its member summits to the destination area. Summit moves SHALL explicitly clear or replace incompatible group membership. Descendant records SHALL retain IDs and metadata, and positioned records SHALL append in their new scopes.

#### Scenario: Move an occupied group
- **WHEN** a summit group is moved to another area
- **THEN** its member summits move atomically to that area, retain group membership and routes/ascents, and append to their destination ordering scope

#### Scenario: Move a summit out of its group area
- **WHEN** a summit changes area without explicitly clearing or replacing an incompatible group
- **THEN** HTTP 422 rejects the entire update rather than silently dropping membership

#### Scenario: Move a route
- **WHEN** a route changes summit with a valid payload
- **THEN** its ascents and attributes remain attached to the same route ID and returned detail shows its new ancestors

### Requirement: Route writes cover guidebook metadata and all attributes
Route writes SHALL support jump/original grades, protection, aspect, flags, status, guidebook number, first-ascent fields, and both guidebooks' warning/rating/grade fields. They SHALL support atomic replacement of all seven attribute collections (`VA/VC/VE/VI/VL/VN/VS`) with validated lookup IDs. Duplicate IDs within a supplied collection SHALL be rejected.

#### Scenario: Full route edit
- **WHEN** a route writes `GRDSP/GRDO/SI/AUSRICHTUNG/B/X/STATUS/NR/EB_TEXT/EBEG` and `A_*/W_*/GRDX_*/GRDXOU_*/GRDXRP_*/GRDSP_*` for `HEINI` and `KKF`
- **THEN** all supplied fields persist and complete route detail returns their raw values and existing resolved displays

#### Scenario: Replace all seven route collections
- **WHEN** a valid route write supplies requirement, character, suitability, information, location, inclination, and protection IDs
- **THEN** all seven memberships persist in the same transaction as the route and their supplied order is preserved

#### Scenario: Invalid attribute rolls back scalar changes
- **WHEN** any collection has a nonexistent or duplicate lookup ID
- **THEN** HTTP 422 leaves both route fields and all existing collections unchanged

### Requirement: Ascent edits include numbering and derived participant values
Ascent writes SHALL support `GEZ` and day position alongside date, route, note, and atomic rope-team replacement. Each participant's `V` SHALL be derived from its role's `BEGART.V`. An omitted ascent grade SHALL derive from route/style; an explicit valid grade SHALL override derivation. Existing participant notes and grades SHALL survive unchanged edits.

#### Scenario: Derive grade by style
- **WHEN** a participant omits `GRDXBEG`
- **THEN** no style or `af` uses base `GRDX`, `af (o.U.)` uses `GRDXOU`, and `RP/flash/o.s.` uses `GRDXRP`, falling back to base when the style-specific grade is unset; no usable Saxon grade yields null without converting `GRDO`

#### Scenario: Manual grade override and role-derived lead flag
- **WHEN** a participant supplies a valid explicit grade and a role
- **THEN** the grade is preserved, `V` follows that role's `BEGART.V` rather than a conflicting supplied flag, and the participant note persists

#### Scenario: Historical numbering and exact-date validation
- **WHEN** an ascent writes `GEZ` as null, zero/unset, or an integer `1..99`, with a valid `YYYY-MM-DD` date
- **THEN** the numbering persists; invalid numbering or date returns HTTP 422 without replacing the rope team

#### Scenario: Read-only uncertain-date and TB5 metadata
- **WHEN** a valid ascent update edits supported fields without changing its stored date
- **THEN** `DU/DU_TEXT`, TB5 fields, and other uneditable metadata remain unchanged and no fuzzy-date write payload is exposed

### Requirement: Upper hierarchy deletion warns about all descendants
The system SHALL provide `DELETE /api/laender/{id}`, `/api/regionen/{id}`, `/api/gebiete/{id}`, and `/api/gipfelgruppen/{id}`. Unconfirmed deletion with dependents SHALL return HTTP 409 with per-table affected counts. `force=true` SHALL remove the target subtree and dependent data atomically, preserving unrelated records. Unknown targets SHALL return HTTP 404.

#### Scenario: Upper node has descendant ascents
- **WHEN** deletion without `force=true` targets a country, region, area, or group containing summits, routes, ascents, or participants
- **THEN** HTTP 409 reports all affected descendant counts and no rows change

#### Scenario: Confirmed group deletion
- **WHEN** group deletion is explicitly confirmed
- **THEN** the group and its member summits/routes/ascents/participants are deleted atomically, leaving ungrouped summits and other groups untouched

#### Scenario: Route dependents and external variants
- **WHEN** a confirmed hierarchy deletion includes routes with attribute rows, MSL rows, or surviving routes referencing them through `VAR_ZU`
- **THEN** dependent rows are removed, surviving variant links are cleared with reported counts, and unrelated routes/persons/day notes survive

#### Scenario: Unknown foreign-key dependency
- **WHEN** a dependency cannot be safely included in the supported cascade
- **THEN** deletion refuses or rolls back with an actionable error rather than silently discarding unrelated data

### Requirement: Typed lookup APIs support every edit dropdown
The system SHALL expose read-only lookup collections under `/api/gesteine`, `/api/skalen`, `/api/q`, `/api/si`, `/api/grdsprung`, `/api/ausrichtung`, `/api/status`, `/api/wertungheini`, `/api/wertungkkf`, and `/api/a`, `/api/c`, `/api/e`, `/api/info`, `/api/lage`, `/api/n`, `/api/s`. They SHALL return stable IDs and text metadata without binary symbols.

#### Scenario: Populate complete edit dropdowns
- **WHEN** the lookup endpoints are requested against a canonical database
- **THEN** HTTP 200 returns deterministic typed collections with valid zero IDs preserved, alongside the existing grade/role/style/type lookups

#### Scenario: Lookup missing on supported minimal database
- **WHEN** an optional lookup table is absent
- **THEN** the read lookup returns an empty collection and existing supported detail reads continue to work
