## ADDED Requirements

### Requirement: Route detail exposes full TB6 route ratings, protection, and guidebook deviations
`GET /api/wege/{id}` and the route detail panel SHALL expose and display jump grade (`GRDSP` via `GRDSPRUNG`, treating `0` as unset), overall protection rating (`SI`, preserving `0` = `±` as a valid value), and guidebook ratings for *Standardführer* (`*_HEINI`) and *Kompaktführer* (`*_KKF`, treating `0` rating/grade sentinels as unset). Unset ratings and empty guidebook entries SHALL be omitted in read mode.

#### Scenario: Route with jump grade and overall protection rating
- **WHEN** a user opens a route whose `GRDSP` is `2` and `SI` is `0` (`±`, `durchschnittlich gesichert`)
- **THEN** `GET /api/wege/{id}` returns resolved `GRDSP_TEXT` (`2`), `SI_AKZ` (`±`), and `SI_TEXT`, and the detail panel displays both the jump grade and the protection rating

#### Scenario: Zero-sentinel jump grade and guidebook ratings are treated as unset
- **WHEN** a route stores `GRDSP = 0`, `W_HEINI = 0`, `W_KKF = 0`, or `GRDX_HEINI = 0`
- **THEN** `GET /api/wege/{id}` returns `null` for their resolved text fields and the detail panel omits empty jump-grade and guidebook sections

#### Scenario: Route with Standardführer and Kompaktführer deviations
- **WHEN** a user opens a route with populated `*_HEINI` (such as `A_HEINI = 'T'`, `W_HEINI = 1`, `GRDX_HEINI`) and/or `*_KKF` fields
- **THEN** the detail panel renders a guidebook section displaying each populated guidebook's warning (`!`), star/classic rating, and resolved grade deviations

### Requirement: Route detail displays exposure, attributes, notes, flags, and closure status
`GET /api/wege/{id}` and the route detail panel SHALL surface alternate route name (`NAME2`), guidebook number (`NR`), first-ascent text (`EB_TEXT`), compass aspect (`AUSRICHTUNG`), sun/shade (`VL`/`LAGE`), suitability (`VE`/`E`), rock condition (`VI`/`INFO`), personal note (`NOTIZ`), active closure warning (`STATUS > 0`, treating `0` = `keine` as unset), and active flags (`B`, `X`, `PRIVAT` when `'T'`), hiding any empty fields.

#### Scenario: Route with alternate name, aspect, additional tags, and personal note
- **WHEN** a user opens a route with populated `NAME2`, `AUSRICHTUNG`, `VL` (`sonnig`), `VE` (`Kinder`), `VI` (`sandig`), `NR`, `EB_TEXT`, and `NOTIZ`
- **THEN** the detail panel displays the alternate name, compass aspect, additional attribute tags, guidebook number, first-ascent info, and personal note section

#### Scenario: Route with active closure and notable/marked flags
- **WHEN** a user opens a route with `STATUS = 3` (`Sperrung`), `B = 'T'`, and `X = 'T'`
- **THEN** the detail panel displays a visible closure warning badge (`Sperrung`) alongside subtle notable and marked badges

#### Scenario: Route with STATUS = 0 shows no closure warning
- **WHEN** a user opens a route with `STATUS = 0` (`keine`) or `STATUS IS NULL`
- **THEN** `GET /api/wege/{id}` returns `STATUS_TEXT` as `null` and the detail panel renders no closure badge

### Requirement: Route detail links parent routes and child variants bidirectionally
`GET /api/wege/{id}` SHALL include `parent_weg` (when `VAR_ZU` references a parent route) and `varianten` (routes whose `VAR_ZU` equals this route's ID). The route detail panel SHALL display clickable links for the parent route and child variants that select the linked route in the hierarchy explorer.

#### Scenario: Navigate from a variant to its parent route
- **WHEN** a user viewing a route with `VAR_ZU` set clicks the displayed parent route link
- **THEN** the hierarchy explorer selects that parent route in the detail pane and updates the URL to `?sel=weg:<parentId>` with browser history

#### Scenario: Navigate from a parent route to one of its child variants
- **WHEN** a user viewing a route that has child variants clicks one of the listed variants
- **THEN** the hierarchy explorer selects that variant route in the detail pane and updates the URL to `?sel=weg:<variantId>`

### Requirement: Route rows display jump grades and original grades inline
`GET /api/wege`, `GET /api/wege/tree?level=wege`, and `GET /api/gipfel/{id}` (`wege`) SHALL include `GRDSP`, `GRDSP_TEXT`, and `GRDO` (plus `STATUS`/`STATUS_TEXT` when `STATUS > 0`). Route rows in the tree, flat route list, and summit detail panel SHALL render jump grades inline with the base grade (e.g. `2 / II` or standalone jump `3`) and append `[GRDO]` when an original grade is present and differs from the Saxon grade.

#### Scenario: Jump route displays jump grade alongside or without base grade
- **WHEN** a summit has a route with `GRDSP = 2` and `GRAD_TEXT = 'II'` and another with `GRDSP = 3` and unset `GRAD_TEXT`
- **THEN** route rows in the tree, flat list, and summit detail display `2 / II` and `3` respectively

#### Scenario: Non-Saxon route displays original grade in brackets
- **WHEN** a route has `GRAD_TEXT = 'IV'` and `GRDO = '4-'`
- **THEN** route rows in the tree, flat list, and summit detail display `IV [4-]` without duplicating brackets when `GRDO` matches `GRAD_TEXT`
