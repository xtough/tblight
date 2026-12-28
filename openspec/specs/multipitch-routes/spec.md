# multipitch-routes Specification

## Purpose

Provides lossless access to route-level alpine and multi-pitch metadata while keeping route classification independent of summit location and safely exposing unexpected duplicate records.

## Requirements

### Requirement: Route type and multi-pitch data are independent
Route type and MSL metadata SHALL be independently selectable. Adding, editing, or removing MSL SHALL NOT implicitly change route type, and selecting a route type SHALL NOT implicitly create or remove MSL. Alpine / Multi-pitch visibility SHALL use MSL presence OR route type 10, never summit type alone.

#### Scenario: Sport multi-pitch on an alpine summit
- **WHEN** a route on an alpine summit has type 0 and MSL metadata
- **THEN** its multi-pitch metadata is available without changing its route type

#### Scenario: Alpine route in a quarry
- **WHEN** a route on a quarry summit has type 10 and no MSL row
- **THEN** Alpine / Multi-pitch information remains available without inventing pitch count or creating an MSL row

#### Scenario: Ordinary route on an alpine summit
- **WHEN** an alpine summit contains a route with neither MSL nor type 10
- **THEN** summit type alone does not classify the route as alpine or multi-pitch

### Requirement: Route detail exposes lossless multi-pitch records
Route detail SHALL expose MSL presence and cardinality, raw row/route identifiers, pitches, meters, stored time text, grade references, aid grade, breakdown, and approach/start/descent/protection notes. UIAA labels SHALL resolve from GRADEUIAA, with unresolved references retained alongside null labels. Route detail SHALL additionally expose the resolved route-type label without removing raw TYP.

#### Scenario: Populated record and valid aid zero
- **WHEN** a route has one MSL row with pitches, length, times, overall/obligatory grades, aid grade 0, breakdown, and notes
- **THEN** detail returns those values including aid zero, raw IDs, and the corresponding UIAA lookup labels

#### Scenario: Unknown grades and sparse records
- **WHEN** an MSL row has unknown UIAA references or empty optional fields
- **THEN** detail preserves the references and row presence while returning null unresolved labels and no fabricated metadata or grade conversion

### Requirement: Optional multi-pitch schema does not break reads
Missing optional MSL columns, MSL table, or grade/type lookups SHALL NOT break otherwise supported reads. Available fields SHALL remain visible, unavailable metadata SHALL be nullable, and missing route detail SHALL retain HTTP 200 with an empty object. Reads SHALL NOT modify stored data.

#### Scenario: Minimal and partially compatible databases
- **WHEN** supported route reads run without MSL, or with MSL lacking newly exposed columns or lookups
- **THEN** they succeed with available metadata retained and unavailable fields null, without modifying the database

#### Scenario: Missing route
- **WHEN** route detail is requested for a nonexistent ID
- **THEN** the endpoint returns HTTP 200 with `{}`

### Requirement: Multi-pitch times use explicit decimal-hour semantics
Newly supplied or changed approach/climbing/descent times SHALL accept finite nonnegative decimal hours using comma or dot and store decimal-hour text using a dot. Blank edited time input SHALL clear to null. Untouched time text SHALL remain exactly stored; reads and unrelated edits SHALL NOT normalize legacy values.

#### Scenario: Equivalent decimal separators
- **WHEN** an edited time is supplied as `1,5` or `1.5`
- **THEN** it represents 90 minutes and is stored as `1.5`

#### Scenario: Preservation and clearing
- **WHEN** a route with stored time `0,25` receives an unrelated edit or an explicit time clear
- **THEN** the unrelated edit preserves `0,25` exactly and the explicit clear stores null

#### Scenario: Invalid time
- **WHEN** a changed time is negative, nonnumeric, infinite, or not a decimal-hour value
- **THEN** the route save is rejected without changing stored data

### Requirement: Duplicate multi-pitch records are never silently selected
When multiple MSL rows reference one route, detail SHALL report a conflict and expose every row with its ID and available metadata. Normal MSL creation/update/removal SHALL refuse the conflict without selecting or deleting rows automatically. Supported ordinary route edits SHALL remain available. Normal MSL editing SHALL resume once only one row remains.

#### Scenario: Conflicting records
- **WHEN** a route has two MSL rows
- **THEN** detail exposes both records and a conflict; an MSL edit/removal is refused, while an ordinary route edit preserves both rows

#### Scenario: Conflict resolved manually
- **WHEN** a user explicitly deletes one of two conflicting records
- **THEN** the other row remains available for normal editing without changing route type

### Requirement: Inline multi-pitch summaries preserve browsing cardinality
Geographic route tree/list/summit rows and ascent list/day/detail SHALL expose route-level MSL presence/conflict, route type, and available pitch/length summaries. Duplicate MSL rows SHALL NOT multiply displayed routes, ascents, counts, or totals, and conflicting pitch/length values SHALL NOT be silently selected or aggregated. Existing ordering, filtering, and pagination SHALL remain unchanged.

#### Scenario: Normal and type-only summaries
- **WHEN** browsing a route with 11 pitches and 400 meters, or a type-10 route without MSL
- **THEN** the former exposes its compact pitch/length summary and the latter exposes alpine classification without fabricated totals

#### Scenario: Duplicate rows in paginated browsing
- **WHEN** a displayed route or ascent references a route with duplicate MSL rows
- **THEN** it appears once with a conflict indicator and no arbitrarily chosen pitch/length values; existing counts and page boundaries are unchanged
