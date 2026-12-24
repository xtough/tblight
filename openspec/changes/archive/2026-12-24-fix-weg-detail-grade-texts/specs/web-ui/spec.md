# Spec Delta

## MODIFIED Requirements

### Requirement: Route browsing view
The UI SHALL provide a route browsing view with a toggle between a lazy collapsible geographic
tree (`Land → Region → Gebiet → [Gipfelgruppe] → Gipfel → Wege`) and a paginated flat route list.
It SHALL filter by country (`Land`), region, area (`Gebiet`), minimum grade, maximum grade, and
text search, show route quality and owner ascent count, and open a route's detail listing all
ascents with non-owner ascents marked.

#### Scenario: Filter routes by grade range
- **WHEN** a user selects a minimum and a maximum grade and applies the filter
- **THEN** only routes whose grade index lies within the selected range (inclusive) are listed and the total count reflects the filter

#### Scenario: Filter routes by country, region, and area
- **WHEN** a user selects a country (`Land`), then narrows by `Region` or `Gebiet` and applies the filter
- **THEN** the child dropdown options are scoped to the selected parent, and both tree and list views show only matching routes with the filters encoded in the URL

#### Scenario: Lazy collapsible geographic tree with optional summit groups
- **WHEN** a user expands a country, region, and area in the `Wege` tree view
- **THEN** each level loads its matching children on demand with route counts; areas with `GIPFELGRUPPEN` show those groups alongside ungrouped summits directly under the area, expanding a summit loads its routes with grade, quality, tags, and owner ascent count, and clicking a route opens its detail panel

#### Scenario: Toggle between tree and flat list preserves filters and URL
- **WHEN** a user switches between the tree view and the paginated flat list view in `/wege`
- **THEN** active filters remain applied, the chosen mode is reflected in the URL, and reloading restores the same view mode and filters

#### Scenario: Route quality displays distinct monotonic symbols
- **WHEN** routes have quality values `-2`, `-1`, `0`, `1`, `2`, or `3`
- **THEN** the `Wege` list, tree route rows, and route detail display distinct monotonic symbols (`--`, `-`, `~`, `★`, `★★`, `★★★`) matching TB6's `Q` scale, and unset quality renders as `–`

#### Scenario: Route detail content
- **WHEN** a user opens a route's detail
- **THEN** the detail shows grades (Saxon base `a.f.`, plus unsupported `o.U.` and redpoint `RP` if present, and the original grade with its area's scale if present), quality, character/protection/requirement/inclination tags, description, crux and tip if present, and the route's ascents with date, partners, and style

#### Scenario: Route detail keeps first-ascent records reachable
- **WHEN** a user opens the detail of a route that has a historical first-ascent record without the owner
- **THEN** that ascent is listed, visibly marked as not the owner's, and its detail can be opened

## ADDED Requirements

### Requirement: Route detail exposes resolved Saxon grade texts
The backend route detail endpoint (`GET /api/wege/{id}`) SHALL return resolved human-readable
Saxon grade texts for base (`GRAD_TEXT`), unsupported (`GRAD_OU_TEXT`), and redpoint
(`GRAD_RP_TEXT`), returning `null` when a grade index is unset or `0`. The UI SHALL display
`GRAD_OU_TEXT` labeled as unsupported (`o.U.`), never as Onsight.

#### Scenario: Route with all three Saxon grades
- **WHEN** a client requests `GET /api/wege/{id}` for a route whose `GRDX`, `GRDXOU`, and `GRDXRP` reference entries in `GRADE`
- **THEN** the response includes `GRAD_TEXT`, `GRAD_OU_TEXT`, and `GRAD_RP_TEXT` matching each grade's `GRDR` text, and the route detail panel displays separate rows for base grade, unsupported (`o.U.`), and redpoint (`RP`)

#### Scenario: Route without unsupported or redpoint grades
- **WHEN** a client requests `GET /api/wege/{id}` for a route whose `GRDXOU` and `GRDXRP` are unset or `0`
- **THEN** the response includes `GRAD_OU_TEXT` and `GRAD_RP_TEXT` as `null`, and the route detail panel omits those rows

#### Scenario: Created and updated route responses include resolved grade texts
- **WHEN** a client creates a route via `POST /api/wege` or updates a route via `PUT /api/wege/{id}` with `GRDXOU` and `GRDXRP` values
- **THEN** the returned route detail includes the corresponding `GRAD_OU_TEXT` and `GRAD_RP_TEXT` values

### Requirement: Route detail exposes original grade with area scale
The backend route detail endpoint (`GET /api/wege/{id}`) SHALL include the route's original grade
(`GRDO`) and its area's grading scale (`SKALA`, `SKALA_AKZ`) when present. The UI SHALL display
an original grade row whenever `GRDO` is non-empty, appending the scale name when available.

#### Scenario: Route with original grade and named area scale
- **WHEN** a user opens the detail of a route that has a non-empty `GRDO` in an area whose scale resolves in `SKALEN`
- **THEN** the route detail response includes `GRDO` and `SKALA` (and `SKALA_AKZ`), and the detail panel displays an original grade row with the stored grade and scale name

#### Scenario: Route with original grade and no named area scale
- **WHEN** a user opens the detail of a route that has a non-empty `GRDO` in an area with no `SKALA` name
- **THEN** the detail panel displays the original grade row with `GRDO` and without an empty scale suffix

### Requirement: Route tree endpoint lazily serves filtered hierarchy levels
The backend SHALL provide a country lookup (`GET /api/laender` returning countries with regions)
and a lazy route tree endpoint (`GET /api/wege/tree`) returning one hierarchy level at a time
(`land`, `region`, `gebiet`, `gebiet_children`, `gruppe_gipfel`, `wege`) pruned to branches with
at least one route matching the active filters.

#### Scenario: Country root level prunes non-matching countries
- **WHEN** a client requests `GET /api/wege/tree?level=land` with grade or search filters active
- **THEN** only countries with at least one matching route are returned, each with its matching `N_WEGE` count

#### Scenario: Area children separate grouped and ungrouped summits
- **WHEN** a client requests `GET /api/wege/tree?level=gebiet_children&parent_id=<gebiet_id>` for an area containing both grouped and ungrouped summits
- **THEN** the response returns matching `GIPFELGRUPPEN` in `gruppen` (with matching counts) and matching summits with `GRUPPE_ID IS NULL` in `gipfel`

#### Scenario: Summit level returns matching routes with quality and owner ascent counts
- **WHEN** a client requests `GET /api/wege/tree?level=wege&parent_id=<gipfel_id>`
- **THEN** the response returns matching routes of that summit including `GRAD_TEXT`, `QW`, `CHARAKTER`, `SICHERUNG`, and owner-scoped `N_BEGEHUNGEN`
