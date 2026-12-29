# write-api Specification

## Purpose

Provides consistent HTTP write endpoints for creating, updating, and safely deleting core
climbing logbook entities (Gipfel, Wege, and Begehungen with their Seilschaft rope-team
entries) against the SQLite runtime database, while keeping the backend decoupled from
the migration pipeline.

## Requirements

### Requirement: Write endpoints reject databases lacking integrity constraints
The system SHALL inspect SQLite schema metadata on startup or initial database access to verify primary key and foreign key constraints on core writable tables (`GIPFEL`, `WEGE`, `BEGEHUNGEN`, `SEILSCHAFT`). Upper hierarchy and reorder writes SHALL additionally verify their affected tables, required columns, and applicable foreign keys. Missing integrity SHALL return HTTP 503 without weakening supported reads or migrating the database.

#### Scenario: Write request against un-constrained legacy database
- **WHEN** a client sends a `POST`, `PUT`, or `DELETE` request against a SQLite database
  whose core tables lack primary key or foreign key constraints
- **THEN** the system SHALL return HTTP 503 with an actionable error message and SHALL NOT
  modify the database

#### Scenario: Read requests remain available on un-constrained legacy database
- **WHEN** a client sends a `GET` request against a SQLite database lacking primary key or
  foreign key constraints
- **THEN** the system SHALL serve the read response normally

#### Scenario: Upper hierarchy write lacks required schema
- **WHEN** a hierarchy write or reorder targets a database lacking the required columns or applicable PK/FK constraints
- **THEN** it returns HTTP 503 without changing the database, while supported reads and unrelated writes remain available

### Requirement: Create and update Gipfel records
The system SHALL provide `POST /api/gipfel` to create a summit and `PUT /api/gipfel/{gipfel_id}`
to update an existing summit, enforcing required fields and foreign key validity against
the database.

#### Scenario: Create a valid Gipfel
- **WHEN** a client sends `POST /api/gipfel` with a non-empty `GIPFEL` name and an existing
  `GEBIET_ID`
- **THEN** the system SHALL persist the new summit with an auto-generated unique `ID` and
  return HTTP 201 with the created summit record

#### Scenario: Create a Gipfel with non-existent Gebiet
- **WHEN** a client sends `POST /api/gipfel` with a `GEBIET_ID` that does not exist in `GEBIETE`
- **THEN** the system SHALL reject the request with HTTP 400 or HTTP 422 and leave the
  database unchanged

#### Scenario: Update an existing Gipfel
- **WHEN** a client sends `PUT /api/gipfel/{gipfel_id}` with valid updated summit fields
- **THEN** the system SHALL update the matching record and return HTTP 200 with the updated
  summit

#### Scenario: Update a non-existent Gipfel
- **WHEN** a client sends `PUT /api/gipfel/{gipfel_id}` for an `ID` that does not exist
- **THEN** the system SHALL return HTTP 404

### Requirement: Create and update Wege records
The system SHALL provide `POST /api/wege` to create a route and `PUT /api/wege/{weg_id}`
to update an existing route, enforcing required fields and foreign key validity (including
`GIPFEL_ID`, grade references, and route type).

#### Scenario: Create a valid Weg
- **WHEN** a client sends `POST /api/wege` with a non-empty `WEG` name and an existing
  `GIPFEL_ID`
- **THEN** the system SHALL persist the new route with an auto-generated unique `ID` and
  return HTTP 201 with the created route record

#### Scenario: Create a Weg with invalid parent summit or grade
- **WHEN** a client sends `POST /api/wege` with a `GIPFEL_ID` absent from `GIPFEL` or a
  `GRDX` absent from `GRADE`
- **THEN** the system SHALL reject the request with HTTP 400 or HTTP 422 and leave the
  database unchanged

#### Scenario: Update an existing Weg
- **WHEN** a client sends `PUT /api/wege/{weg_id}` with valid updated route fields
- **THEN** the system SHALL update the matching record and return HTTP 200 with the updated
  route

#### Scenario: Update a non-existent Weg
- **WHEN** a client sends `PUT /api/wege/{weg_id}` for an `ID` that does not exist
- **THEN** the system SHALL return HTTP 404

### Requirement: Create and update Begehungen with atomic Seilschaft entries
The system SHALL provide `POST /api/begehungen` and `PUT /api/begehungen/{beg_id}` to
create and update an ascent together with its `SEILSCHAFT` rope-team entries in a single
atomic database transaction.

#### Scenario: Log a new Begehung with Seilschaft entries
- **WHEN** a client sends `POST /api/begehungen` with an existing `WEG_ID`, a valid
  `YYYY-MM-DD` `DATUM`, and a list of valid `seilschaft` entries referencing existing
  `PERSONEN`, `BEGART`, and `BEGSTIL` records
- **THEN** the system SHALL persist the `BEGEHUNGEN` row and all `SEILSCHAFT` rows
  atomically and return HTTP 201 with the created ascent detail including `seilschaft`

#### Scenario: Rollback Begehung creation when a Seilschaft entry violates a constraint
- **WHEN** a client sends `POST /api/begehungen` with a valid `WEG_ID` and `DATUM` but a
  `seilschaft` entry referencing a non-existent `PERSON_ID`, `ART`, or `STIL`
- **THEN** the system SHALL roll back the entire transaction, return HTTP 400 or HTTP 422,
  and leave no orphaned `BEGEHUNGEN` row in the database

#### Scenario: Update an existing Begehung and replace its Seilschaft entries
- **WHEN** a client sends `PUT /api/begehungen/{beg_id}` with valid ascent fields and an
  updated `seilschaft` list
- **THEN** the system SHALL update the `BEGEHUNGEN` row and atomically replace its
  `SEILSCHAFT` rows, returning HTTP 200 with the updated ascent detail

#### Scenario: Reject invalid date format on Begehung write
- **WHEN** a client sends `POST /api/begehungen` or `PUT /api/begehungen/{beg_id}` with a
  `DATUM` value that is not a valid `YYYY-MM-DD` date
- **THEN** the system SHALL reject the request with HTTP 422 and leave the database
  unchanged

### Requirement: Safe two-step delete with foreign key dependency warning
The system SHALL provide `DELETE /api/gipfel/{gipfel_id}`, `DELETE /api/wege/{weg_id}`,
and `DELETE /api/begehungen/{beg_id}`. Before deleting a record, the system SHALL check
for dependent records across foreign key relationships; when dependents exist and explicit
cascade confirmation (`force=true`) is not provided, the system SHALL refuse the delete
with HTTP 409 and report affected dependent counts per table.

#### Scenario: Delete a record with no dependent rows
- **WHEN** a client sends `DELETE` for an existing `GIPFEL`, `WEG`, or `BEGEHUNG` that has
  no dependent rows in any child table
- **THEN** the system SHALL delete the record and return HTTP 200

#### Scenario: Warn before cascading delete of a Gipfel with Wege and Begehungen
- **WHEN** a client sends `DELETE /api/gipfel/{gipfel_id}` without `force=true` for a
  summit that has dependent `WEGE` (and optionally `BEGEHUNGEN` / `SEILSCHAFT`)
- **THEN** the system SHALL return HTTP 409 with a structured breakdown of affected
  dependent record counts by table and SHALL NOT delete any rows

#### Scenario: Confirmed cascading delete removes dependents atomically
- **WHEN** a client sends `DELETE /api/gipfel/{gipfel_id}?force=true`,
  `DELETE /api/wege/{weg_id}?force=true`, or `DELETE /api/begehungen/{beg_id}?force=true`
- **THEN** the system SHALL delete all dependent child records and the target record in a
  single atomic transaction and return HTTP 200 with the deleted counts

#### Scenario: Delete a non-existent record
- **WHEN** a client sends `DELETE` for a `GIPFEL`, `WEG`, or `BEGEHUNG` `ID` that does not
  exist
- **THEN** the system SHALL return HTTP 404

### Requirement: Read-only lookup endpoints for write foreign keys
The system SHALL expose read-only lookup endpoints `/api/begart`, `/api/begstil`,
`/api/gipfeltypen`, and `/api/wegetypen` returning valid lookup records so API clients can
populate foreign key references without inspecting the database directly.

#### Scenario: Retrieve write lookup tables
- **WHEN** a client sends `GET` to `/api/begart`, `/api/begstil`, `/api/gipfeltypen`, or
  `/api/wegetypen`
- **THEN** the system SHALL return HTTP 200 with the ordered list of rows from the
  corresponding lookup table

### Requirement: Backend database path is configurable for isolated testing
The backend application SHALL allow its SQLite database path to be configured externally
(without importing or invoking migration modules) so automated unit tests can execute
against isolated temporary SQLite databases in CI environments without Firebird or a
committed `TB6.sqlite` file.

#### Scenario: Automated API tests run against an isolated temporary database
- **WHEN** the application is configured with a temporary SQLite database path
- **THEN** all read and write endpoints SHALL operate exclusively against that database
  without touching any default repository `TB6.sqlite` file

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

### Requirement: Create and update Personen records
The system SHALL provide `POST /api/personen` and `PUT /api/personen/{person_id}` to create and update `PERSONEN` records. Write requests SHALL verify `PERSONEN` schema integrity (returning HTTP 503 if missing), require at least one non-empty `NAME` or `VORNAME`, validate optional `GEB` and `GEST` as `YYYY-MM-DD`, and return HTTP 201 on create or HTTP 200 on update (HTTP 404 when updating a non-existent person).

#### Scenario: Create a valid Person with full metadata
- **WHEN** a client sends `POST /api/personen` with `VORNAME`, `NAME`, optional `SPITZNAME`, valid `YYYY-MM-DD` `GEB`, `NOTIZ`, and `PRIOR`
- **THEN** the system persists the new `PERSONEN` row with an auto-generated unique `ID` and returns HTTP 201 with the created person detail

#### Scenario: Create a Person with only a first name or only a last name
- **WHEN** a client sends `POST /api/personen` with a non-empty `VORNAME` and an omitted or empty `NAME` (or vice versa)
- **THEN** the system accepts the record, stores blank optional fields as `NULL`, and returns HTTP 201

#### Scenario: Reject Person write when both NAME and VORNAME are empty
- **WHEN** a client sends `POST /api/personen` or `PUT /api/personen/{person_id}` with both `NAME` and `VORNAME` empty or whitespace-only
- **THEN** the system rejects the request with HTTP 422 and leaves the database unchanged

#### Scenario: Reject invalid birth or death date on Person write
- **WHEN** a client sends `POST /api/personen` or `PUT /api/personen/{person_id}` with a non-empty `GEB` or `GEST` that is not a valid `YYYY-MM-DD` date
- **THEN** the system rejects the request with HTTP 422 and leaves the database unchanged

#### Scenario: Update an existing Person
- **WHEN** a client sends `PUT /api/personen/{person_id}` with valid updated fields for an existing person
- **THEN** the system updates the matching `PERSONEN` record and returns HTTP 200 with the updated person detail

#### Scenario: Update a non-existent Person
- **WHEN** a client sends `PUT /api/personen/{person_id}` for an `ID` that does not exist
- **THEN** the system returns HTTP 404

### Requirement: Safe two-step delete for Personen with Nutzer protection
The system SHALL provide `DELETE /api/personen/{person_id}` with schema-integrity checks. It SHALL return HTTP 404 for unknown IDs, SHALL refuse deleting any person referenced by `NUTZER` with HTTP 409 even when `force=true`, and for persons referenced by `SEILSCHAFT` SHALL return HTTP 409 with dependent counts unless `force=true` is passed — in which case it SHALL remove only that person's `SEILSCHAFT` rows and the `PERSONEN` row atomically without deleting `BEGEHUNGEN`.

#### Scenario: Delete an unreferenced Person
- **WHEN** a client sends `DELETE /api/personen/{person_id}` for an existing person with no `NUTZER` or `SEILSCHAFT` references
- **THEN** the system deletes the `PERSONEN` row and returns HTTP 200 with `{"deleted": {"PERSONEN": 1}}`

#### Scenario: Refuse deleting a Person referenced by NUTZER
- **WHEN** a client sends `DELETE /api/personen/{person_id}` with or without `force=true` for a person referenced by `NUTZER.PERSON`
- **THEN** the system returns HTTP 409 explaining that a logbook user record references this person and leaves the database unchanged

#### Scenario: Warn before deleting a Person referenced by SEILSCHAFT
- **WHEN** a client sends `DELETE /api/personen/{person_id}` without `force=true` for a non-`NUTZER` person who appears in `SEILSCHAFT`
- **THEN** the system returns HTTP 409 with a structured `dependents` breakdown reporting the `SEILSCHAFT` count and leaves the database unchanged

#### Scenario: Confirmed delete removes only the person's SEILSCHAFT entries
- **WHEN** a client sends `DELETE /api/personen/{person_id}?force=true` for a non-`NUTZER` person who appears in `SEILSCHAFT`
- **THEN** the system atomically deletes that person's `SEILSCHAFT` rows and the `PERSONEN` row, preserves all `BEGEHUNGEN` rows and other participants' `SEILSCHAFT` rows, and returns HTTP 200 with the deleted counts

#### Scenario: Delete a non-existent Person
- **WHEN** a client sends `DELETE /api/personen/{person_id}` for an `ID` that does not exist
- **THEN** the system returns HTTP 404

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

### Requirement: Route saves atomically manage nested multi-pitch data
POST /api/wege and PUT /api/wege/{id} SHALL accept optional nested MSL data. Omitted MSL SHALL preserve existing rows; an object SHALL create a row when absent or partially update the sole row; explicit null SHALL remove the sole row or be a no-op when absent. Omitted subfields SHALL remain unchanged and explicit null SHALL clear nullable subfields. Route, attributes, and MSL changes SHALL commit or roll back together.

#### Scenario: Create route and MSL together
- **WHEN** a valid route create supplies MSL metadata
- **THEN** both records persist atomically and HTTP 201 returns complete route detail

#### Scenario: Omission partial update and explicit clearing
- **WHEN** an update omits MSL, supplies only MSL pitches, or explicitly clears one nullable MSL field
- **THEN** omission preserves every MSL row, the partial update preserves other MSL fields, and clearing affects only the selected field

#### Scenario: Explicit removal versus empty record
- **WHEN** an update supplies MSL null or an empty MSL object without an existing row
- **THEN** null removes no more than the sole row and the empty object creates a metadata row; neither changes route type implicitly

#### Scenario: Invalid MSL rolls back all route changes
- **WHEN** a save contains valid route/attribute changes but invalid MSL data or an MSL persistence failure
- **THEN** no route fields, attribute rows, or MSL rows change

#### Scenario: Duplicate MSL refuses only affected saves
- **WHEN** a route with multiple MSL rows receives an MSL object/null or an update omitting MSL
- **THEN** an MSL mutation returns HTTP 409 without any changes, while the supported update omitting MSL can succeed without modifying duplicates

### Requirement: Edited multi-pitch fields receive domain validation
New or changed NSL and L SHALL be positive integers, with no arbitrary domain upper limit. Times SHALL follow decimal-hour semantics. UIAA references SHALL resolve in GRADEUIAA, and GRDAUIAA SHALL be null or an integer 0..5. Invalid newly supplied values SHALL return HTTP 422 and leave stored data unchanged. Untouched unknown legacy values SHALL remain preserved; validation SHALL NOT infer grades from GRDO or Saxon grades.

#### Scenario: Valid counts lengths times and A0
- **WHEN** supplied MSL values include positive integer pitches/meters, nonnegative decimal times, existing UIAA IDs, and aid grade 0
- **THEN** they persist with aid zero retained and edited times stored using a dot

#### Scenario: Invalid numeric fields
- **WHEN** newly supplied pitches/meters are zero, negative, fractional, or beyond supported storage capacity; times are invalid; or aid grade is outside 0..5
- **THEN** HTTP 422 rejects the entire route save rather than coercing, truncating, or overflowing values

#### Scenario: UIAA lookup validation and unchanged unknown values
- **WHEN** an edit supplies a changed UIAA reference absent from GRADEUIAA or leaves an existing unknown reference untouched
- **THEN** the changed invalid reference is rejected and the untouched stored reference remains unchanged

### Requirement: Multi-pitch writes guard only affected schema
MSL mutations SHALL require compatible affected-table integrity and supplied columns without altering schema. Missing or incompatible MSL schema or a required unavailable UIAA lookup SHALL return HTTP 503 for the affected unsupported mutation. Supported route edits omitting MSL SHALL remain available. MSL updates SHALL preserve row IDs, uneditable APUNKT, and unrelated route/source metadata, attributes, and ascents.

#### Scenario: Missing optional schema
- **WHEN** a database supports ordinary route edits but lacks compatible MSL schema
- **THEN** an update omitting MSL succeeds and an unsupported MSL mutation returns HTTP 503 without changing the route

#### Scenario: Partial schema and lookup absence
- **WHEN** an MSL update targets unavailable columns or supplies a UIAA reference without an available compatible lookup
- **THEN** HTTP 503 rejects that unsupported mutation without globally disabling supported writes

#### Scenario: Unrelated edit or route re-parenting
- **WHEN** a route with MSL and source metadata changes name, note, attributes, or summit while omitting MSL
- **THEN** its MSL rows and uneditable metadata remain exactly attached to the same route ID, and existing ascents survive

### Requirement: Duplicate resolution deletes exactly one selected MSL row
DELETE /api/wege/{weg_id}/msl/{msl_id} SHALL delete only the selected row belonging to that route when multiple MSL rows currently exist. It SHALL return HTTP 404 for missing/mismatched IDs, HTTP 409 if no conflict remains or unsupported dependents prevent safe deletion, and HTTP 503 for incompatible affected schema. Success SHALL return HTTP 200 with deleted counts, preserving the route, type, remaining MSL rows, and other data.

#### Scenario: Delete a chosen conflicting row
- **WHEN** the selected MSL row belongs to a route with multiple MSL rows
- **THEN** exactly that row is deleted atomically and the response reports one deleted MSL row

#### Scenario: Mismatched ID or stale resolution
- **WHEN** the MSL ID belongs to another route, does not exist, or the route no longer has multiple MSL rows
- **THEN** the request returns HTTP 404 for missing/mismatched IDs or HTTP 409 for a resolved conflict, without changing any rows

#### Scenario: Unsupported row dependents
- **WHEN** the selected MSL row has unsupported dependent records
- **THEN** deletion refuses safely without cascading through legacy tables or modifying the route

### Requirement: Route deletion retains safe MSL and legacy dependency behavior
Route and hierarchy deletion SHALL count and remove all supported MSL dependents independently of route type, including duplicates. Nonempty unsupported legacy SL/SLBEGEHUNGEN dependencies SHALL cause refusal or atomic rollback even with force=true, with an explanatory error. Canonical databases without those tables SHALL remain supported; no legacy per-pitch cascade SHALL be introduced.

#### Scenario: Canonical cascade with duplicate MSL
- **WHEN** deletion of a route or containing hierarchy subtree with multiple MSL rows is explicitly confirmed
- **THEN** all supported dependent MSL rows are counted and removed atomically with the selected subtree, preserving unrelated data

#### Scenario: Unsupported legacy pitch dependency
- **WHEN** a route or subtree deletion encounters nonempty unsupported legacy pitch dependents, including on a forced request
- **THEN** it refuses or rolls back without deleting any records and explains the unsupported dependency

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

### Requirement: Summit writes validate WGS84 coordinate bounds
When `POST /api/gipfel` or `PUT /api/gipfel/{gipfel_id}` supplies a non-null `GPS_B` or `GPS_L` value, the backend SHALL validate that it is a finite number within WGS84 bounds (`-90 <= GPS_B <= 90`, `-180 <= GPS_L <= 180`), returning HTTP 422 without modifying stored data when out of range or non-finite. Numeric `0`, explicit `null` clearing, and untouched omitted coordinates on updates SHALL remain valid.

#### Scenario: Reject out-of-range latitude or longitude on summit write
- **WHEN** a client sends `POST /api/gipfel` or `PUT /api/gipfel/{id}` with `GPS_B: 91.5` or `GPS_L: -181.0`
- **THEN** the backend responds with HTTP 422 and leaves the database unchanged

#### Scenario: Accept valid decimal coordinates, numeric zero, and explicit null clear
- **WHEN** a client sends `PUT /api/gipfel/{id}` with `GPS_B: 50.91639, GPS_L: 14.22167`, with `GPS_B: 0, GPS_L: 0`, or with `GPS_B: null, GPS_L: null`
- **THEN** the backend persists those values and returns the updated summit detail with HTTP 200

#### Scenario: Unrelated summit edit preserves omitted coordinates
- **WHEN** a client updates only a summit's name or note without supplying `GPS_B` or `GPS_L`
- **THEN** existing stored coordinates remain untouched
