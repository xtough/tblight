# Spec Delta: web-ui

## ADDED Requirements

### Requirement: Legacy area URLs redirect to the unified hierarchy view
The UI SHALL redirect `/`, `/gebiete`, and `/gebiete/{gebietId}` to the unified geographic
hierarchy view (`/wege`), preserving compatible query parameters and selecting the targeted area,
summit, or route so existing bookmarks and deep links continue to work.

#### Scenario: Application root opens the unified hierarchy view
- **WHEN** a user opens `/`
- **THEN** the UI redirects to `/wege` and renders the unified geographic hierarchy explorer

#### Scenario: Legacy area overview URL redirects with filters
- **WHEN** a user opens `/gebiete?region=4&q=Schramm`
- **THEN** the UI redirects to `/wege` with the `region` and search filters applied

#### Scenario: Legacy area detail URL redirects with area, summit, or route selected
- **WHEN** a user opens `/gebiete/12`, `/gebiete/12?gipfel=88`, or `/gebiete/12?weg=1001`
- **THEN** the UI redirects to `/wege` scoped to area `12` with area `12`, summit `88`, or route `1001` selected in the detail pane respectively

### Requirement: Master-detail pane displays details for every hierarchy level
The unified hierarchy view SHALL present a non-modal split master-detail layout on wide viewports
(master tree or list on the left, selected node detail pane on the right) and fall back to a
slide-over detail panel on narrow viewports. Selecting any node (`Land`, `Region`, `Gebiet`,
`Gipfelgruppe`, `Gipfel`, or `Weg`) SHALL display its metadata, summary counts, and direct
children in the detail pane without blocking interaction with the master pane.

#### Scenario: Selecting an upper hierarchy node opens its detail pane beside the tree
- **WHEN** a user selects a `Land`, `Region`, `Gebiet`, or `Gipfelgruppe` node in the hierarchy tree on a wide viewport
- **THEN** the right detail pane displays that node's name, metadata (such as rock type, grading scale, or note when present), summary counts, and clickable direct children while the tree remains interactive on the left

#### Scenario: Selecting a summit displays summit details and owner-scoped route ascent counts
- **WHEN** a user selects a `Gipfel` node in the tree or from an area/group detail pane
- **THEN** the detail pane shows the summit's name, hierarchy location, height if known, note if present, and its routes with grade, quality, and owner successful ascent counts (ignoring historical first-ascent records and owner attempts)

#### Scenario: Clicking a child inside a detail pane navigates selection down the hierarchy
- **WHEN** a user clicks a child item inside a detail pane (such as a `Gebiet` inside a `Region` detail, a `Gipfel` inside a `Gebiet` detail, or a `Weg` inside a `Gipfel` detail)
- **THEN** the detail pane updates to show that child item and the URL encodes the new selection

#### Scenario: Expanding a tree node does not require losing or replacing selection
- **WHEN** a user toggles a tree node's expand chevron
- **THEN** the node expands or collapses independently of selecting the row into the detail pane

### Requirement: Interactive filter breadcrumb tracks and controls hierarchy scope
The unified hierarchy view SHALL display a breadcrumb trail representing the active geographic
path (`All > Land > Region > Gebiet > [Gipfelgruppe] > Gipfel > Weg`), omitting the optional
`Gipfelgruppe` segment when a summit has no group. Clicking any ancestor segment SHALL scope and
select that level.

#### Scenario: Breadcrumb reflects the full path of a selected node
- **WHEN** a user selects a `Weg` belonging to a grouped `Gipfel` (or opens a deep link directly to that `Weg`)
- **THEN** the breadcrumb displays `All`, `Land`, `Region`, `Gebiet`, `Gipfelgruppe`, `Gipfel`, and `Weg` in order

#### Scenario: Breadcrumb omits summit group for ungrouped summits
- **WHEN** a user selects a `Gipfel` or `Weg` whose summit has no `Gipfelgruppe`
- **THEN** the breadcrumb connects `Gebiet` directly to `Gipfel` without an empty group segment

#### Scenario: Clicking an ancestor breadcrumb segment jumps up the hierarchy
- **WHEN** a user viewing a `Weg` clicks the `Gebiet` segment in the breadcrumb
- **THEN** the detail pane switches to that `Gebiet`, deeper geographic filters (`gruppe`, `gipfel`) are cleared, and the URL updates accordingly

#### Scenario: Clicking the root breadcrumb segment clears geographic scope
- **WHEN** a user clicks the root (`All`) segment in the breadcrumb
- **THEN** active geographic filters and the current node selection are cleared

### Requirement: Hierarchy browsing supports owner-only ascent filtering
The unified hierarchy view SHALL offer an *"Only my ascents"* filter toggle when a logbook owner
(`NUTZER`) is resolved. When enabled, both the lazy tree and the flat route list SHALL include
only routes on which the logbook owner appears in `SEILSCHAFT` — including both successful ascents
and owner attempts — and SHALL prune hierarchy branches without matching routes.

#### Scenario: Enable owner-only filter in tree and list views
- **WHEN** the user enables the *"Only my ascents"* filter in `/wege`
- **THEN** the URL encodes the filter, the flat list shows only routes with at least one owner ascent or attempt, and the tree prunes countries, regions, areas, groups, and summits with no matching routes

#### Scenario: Owner attempts are included by the owner-only filter
- **WHEN** a route has only an owner attempt (`VERSUCH='T'`) and no successful owner ascent
- **THEN** enabling *"Only my ascents"* keeps that route and its ancestor branches visible, while its displayed `N_BEGEHUNGEN` count remains `0`

#### Scenario: Historical first-ascent records without the owner are excluded
- **WHEN** a route has only ascents whose rope team does not contain the logbook owner
- **THEN** enabling *"Only my ascents"* excludes that route from both the list and the tree

#### Scenario: Database without a logbook owner falls back to unscoped browsing
- **WHEN** no `NUTZER` record can be resolved from the database
- **THEN** the backend treats `only_mine=true` as unscoped and the UI hides the *"Only my ascents"* toggle

### Requirement: Backend exposes detail endpoints for all geographic hierarchy levels
The backend SHALL provide detail endpoints for countries (`GET /api/laender/{land_id}`), regions
(`GET /api/regionen/{region_id}`), areas (`GET /api/gebiete/{gebiet_id}`), and summit groups
(`GET /api/gipfelgruppen/{gruppe_id}`), returning metadata, ancestors, summary counts, and direct
children, or `{}` when missing. Existing summit and route detail endpoints SHALL also include full
ancestor identifiers and names for breadcrumb reconstruction.

#### Scenario: Fetch detail for an upper hierarchy node
- **WHEN** a client requests `GET /api/laender/{id}`, `GET /api/regionen/{id}`, `GET /api/gebiete/{id}`, or `GET /api/gipfelgruppen/{id}` for an existing record
- **THEN** the backend responds with HTTP 200 containing the node's fields, its ancestor IDs/names, summary counts, and ordered direct children

#### Scenario: Fetch detail for a non-existent upper hierarchy node
- **WHEN** a client requests `GET /api/laender/99999`, `GET /api/regionen/99999`, `GET /api/gebiete/99999`, or `GET /api/gipfelgruppen/99999`
- **THEN** the backend responds with HTTP 200 and `{}`

#### Scenario: Summit and route details include full ancestor metadata
- **WHEN** a client requests `GET /api/gipfel/{id}` or `GET /api/wege/{id}`
- **THEN** the response includes `LAND_ID`, `LAND`, `REGION_ID`, `REGION`, `GEBIET_ID`, `GEBIET`, and `GRUPPE_ID`/`GRUPPE` (null when ungrouped)

## MODIFIED Requirements

### Requirement: Navigation state is addressable by URL
The UI SHALL encode the active view, its filter values (including the owner-only ascents filter),
its pagination page, the selected hierarchy node at any level (`Land`, `Region`, `Gebiet`,
`Gipfelgruppe`, `Gipfel`, or `Weg`), and any open detail panel in the URL, so that reloading or
sharing a URL restores the same screen. Legacy `?weg=<id>` deep links on `/wege` SHALL continue to
open that route's detail pane.

#### Scenario: Reload restores filtered page
- **WHEN** a user filters the route list by area and grade range, moves to page 3, and reloads the browser
- **THEN** the same view shows the same filters, page 3, and the same results

#### Scenario: Detail panel is part of the URL
- **WHEN** a user opens the detail panel of a route and copies the URL into a new tab
- **THEN** the new tab shows the same view with the same route detail panel open

#### Scenario: Selected hierarchy node is part of the URL
- **WHEN** a user selects any hierarchy node (such as a `Gebiet`, `Gipfelgruppe`, `Gipfel`, or `Weg`) and copies the URL into a new tab
- **THEN** the new tab opens the same view with that node selected in the detail pane, its breadcrumb populated, and its ancestor tree branches expanded

#### Scenario: Legacy route detail deep link stays valid
- **WHEN** a user opens `/wege?weg=123` directly in a browser tab
- **THEN** the unified hierarchy view opens with route `123` selected in the detail pane

### Requirement: Browser history follows UI navigation
The UI SHALL create browser history entries for navigation between views, selecting a hierarchy
node or breadcrumb ancestor, and opening a detail panel, so browser back and forward step through
those states within the application.

#### Scenario: Back closes a detail panel
- **WHEN** a user opens a detail panel and then uses the browser back action
- **THEN** the detail panel closes and the underlying view stays unchanged

#### Scenario: Back returns from a drill-down step
- **WHEN** a user drills down from a `Gipfel` detail pane into one of its routes (`Weg`) and then uses the browser back action
- **THEN** the detail pane returns to the `Gipfel` with the underlying filters unchanged

### Requirement: Route browsing view
The UI SHALL provide a unified geographic hierarchy and route browsing view (the default view of
the app) with a toggle between a lazy tree (`Land → Region → Gebiet → [Gipfelgruppe] → Gipfel → Wege`)
and a paginated flat route list, an interactive filter breadcrumb, and a master-detail pane for
every level. It SHALL filter by country, region, area, grade range, text search, and owner-only
ascents, show route quality and owner ascent count, and list all ascents in route detail.

#### Scenario: Filter routes by grade range
- **WHEN** a user selects a minimum and a maximum grade and applies the filter
- **THEN** only routes whose grade index lies within the selected range (inclusive) are listed and the total count reflects the filter

#### Scenario: Filter routes by country, region, and area
- **WHEN** a user selects a country (`Land`), then narrows by `Region` or `Gebiet` and applies the filter
- **THEN** the child dropdown options are scoped to the selected parent, and both tree and list views show only matching routes with the filters encoded in the URL

#### Scenario: Lazy collapsible geographic tree with optional summit groups
- **WHEN** a user expands a country, region, and area in the `Wege` tree view
- **THEN** each level loads its matching children on demand with route counts; areas with `GIPFELGRUPPEN` show those groups alongside ungrouped summits directly under the area, expanding a summit loads its routes with grade, quality, tags, and owner ascent count, and selecting any branch or route shows its detail pane

#### Scenario: Toggle between tree and flat list preserves filters and URL
- **WHEN** a user switches between the tree view and the paginated flat list view in `/wege`
- **THEN** active filters and selection remain applied, the chosen mode is reflected in the URL, and reloading restores the same view mode and filters

#### Scenario: Route quality displays distinct monotonic symbols
- **WHEN** routes have quality values `-2`, `-1`, `0`, `1`, `2`, or `3`
- **THEN** the `Wege` list, tree route rows, and route detail display distinct monotonic symbols (`--`, `-`, `~`, `★`, `★★`, `★★★`) matching TB6's `Q` scale, and unset quality renders as `–`

#### Scenario: Route detail content
- **WHEN** a user opens a route's detail
- **THEN** the detail shows grades (Saxon base `a.f.`, plus unsupported `o.U.` and redpoint `RP` if present, and the original grade with its area's scale if present), quality, character/protection/requirement/inclination tags, description, crux and tip if present, and the route's ascents with date, partners, and style

#### Scenario: Route detail keeps first-ascent records reachable
- **WHEN** a user opens the detail of a route that has a historical first-ascent record without the owner
- **THEN** that ascent is listed, visibly marked as not the owner's, and its detail can be opened

### Requirement: Route tree endpoint lazily serves filtered hierarchy levels
The backend SHALL provide a country lookup (`GET /api/laender` returning countries with regions)
and a lazy route tree endpoint (`GET /api/wege/tree`) returning one hierarchy level at a time
(`land`, `region`, `gebiet`, `gebiet_children`, `gruppe_gipfel`, `wege`) pruned to branches with
at least one route matching the active filters, including `only_mine=true` (matching routes where
the active logbook owner appears in `SEILSCHAFT`, including attempts).

#### Scenario: Country root level prunes non-matching countries
- **WHEN** a client requests `GET /api/wege/tree?level=land` with grade, search, or `only_mine=true` filters active
- **THEN** only countries with at least one matching route are returned, each with its matching `N_WEGE` count

#### Scenario: Area children separate grouped and ungrouped summits
- **WHEN** a client requests `GET /api/wege/tree?level=gebiet_children&parent_id=<gebiet_id>` for an area containing both grouped and ungrouped summits
- **THEN** the response returns matching `GIPFELGRUPPEN` in `gruppen` (with matching counts) and matching summits with `GRUPPE_ID IS NULL` in `gipfel`

#### Scenario: Summit level returns matching routes with quality and owner ascent counts
- **WHEN** a client requests `GET /api/wege/tree?level=wege&parent_id=<gipfel_id>`
- **THEN** the response returns matching routes of that summit including `GRAD_TEXT`, `QW`, `CHARAKTER`, `SICHERUNG`, and owner-scoped `N_BEGEHUNGEN`

#### Scenario: Route list and tree honor only_mine consistently
- **WHEN** a client requests `GET /api/wege?only_mine=true` and `GET /api/wege/tree?level=land&only_mine=true`
- **THEN** both endpoints include routes where the active logbook owner has at least one successful ascent or attempt in `SEILSCHAFT`, exclude routes with only third-party ascents or no ascents, and return identical total route counts

## REMOVED Requirements

### Requirement: Area and summit browsing view
**Reason**: Unified with the geographic hierarchy explorer (`/wege`) so users have one consistent master-detail view covering `Land → Region → Gebiet → [Gipfelgruppe] → Gipfel → Weg` instead of two overlapping tabs.
**Migration**: All area and summit browsing moves to `/wege`; existing bookmarks to `/gebiete` and `/gebiete/{gebietId}` redirect automatically to `/wege` with matching filter and selection parameters.
