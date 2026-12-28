# Spec Delta

## ADDED Requirements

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
