# Spec Delta

## MODIFIED Requirements

### Requirement: Route browsing view
The UI SHALL provide a paginated route list with area, summit, route name, grade, character,
protection, and ascent count. It SHALL filter by area, minimum grade, maximum grade, and text
search, and open a route's detail. The ascent count SHALL count only the logbook owner's
successful ascents. The route detail SHALL list all ascents of the route and mark those that
are not the owner's.

#### Scenario: Filter routes by grade range
- **WHEN** a user selects a minimum and a maximum grade and applies the filter
- **THEN** only routes whose grade index lies within the selected range (inclusive) are listed and the total count reflects the filter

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
