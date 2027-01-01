# web-ui Specification

## Purpose

Defines the browser user interface served by the backend: how it is delivered, how its
navigation state is addressable through URLs, and which browsing views it provides for
exploring areas, summits, routes, ascents, and statistics.

## Requirements

### Requirement: UI is served by the backend on the same origin as the API
The backend SHALL serve the browser UI and its static assets from the same host and port as
the JSON API, so starting the documented backend command is sufficient to use the UI without
a separate frontend server.

#### Scenario: Open the application root
- **WHEN** a user opens the backend root URL (`/`) in a browser after completing setup
- **THEN** the UI loads and shows the default view without requests to any origin other than the backend

### Requirement: Client-side routes resolve on direct access
The backend SHALL answer any `GET` request for a valid path outside `/api` within the frontend build directory that does not match a static asset with the UI application shell, so client-side routes can be opened directly. Out-of-root paths, paths with null bytes, and missing files under the static asset path SHALL receive HTTP 404.

#### Scenario: Deep link opened in a new tab
- **WHEN** a user opens a UI route such as `/wege?gebiet=12&page=3` directly in a new browser tab
- **THEN** the backend responds with the UI application shell and the UI renders that route with the encoded state

#### Scenario: Unknown API path is not masked
- **WHEN** a client requests a path under `/api` that does not exist
- **THEN** the backend responds with HTTP 404 in the API's JSON error format, not with the UI application shell

#### Scenario: Missing static asset is not masked
- **WHEN** a client requests a non-existent file under the static asset path, including via a normalized relative path such as `/foo/../assets/missing.js`
- **THEN** the backend responds with HTTP 404 instead of the UI application shell

#### Scenario: Path traversal and out-of-root static requests are rejected
- **WHEN** a client requests a path that escapes the frontend build directory (such as `/..%2F..%2Fapp.py`, a leading-slash path like `//etc/passwd`, a sibling-prefix directory outside the build root, or a symlink pointing outside the build root)
- **THEN** the backend responds with HTTP 404 without reading or serving files outside the frontend build directory

#### Scenario: Malformed static request with null byte is rejected cleanly
- **WHEN** a client requests a UI or static path containing an embedded null byte (`%00`)
- **THEN** the backend responds with HTTP 404 rather than HTTP 500

### Requirement: Missing frontend build is reported clearly
The system SHALL report a missing frontend build with an actionable message naming the
command that produces it, instead of serving a broken or empty page.

#### Scenario: Backend started without a frontend build
- **WHEN** the documented backend start command is run without its documented API-only option and no frontend build output exists
- **THEN** the command exits with a non-zero status and prints a message naming the missing build output and the setup or build command that creates it

#### Scenario: Backend started in API-only mode without a frontend build
- **WHEN** the documented backend start command is run with its documented API-only option and no frontend build output exists
- **THEN** the backend starts and serves `/api` endpoints normally

#### Scenario: UI requested while the build is missing
- **WHEN** the backend is running without frontend build output and a browser requests a UI route
- **THEN** the backend responds with HTTP 503 and a message naming the build command, while `/api` endpoints keep responding normally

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

### Requirement: Route browsing view
The UI SHALL provide a unified geographic hierarchy and route browsing view (the default view of
the app) toggling between a lazy tree (`Land → Region → Gebiet → [Gipfelgruppe] → Gipfel → Wege`),
a paginated flat route list, and a summit map (`?view=map`), with an interactive filter breadcrumb
and a master-detail pane for every level. It SHALL filter by country, region, area, grade range,
text search, and owner-only ascents, show quality and owner ascent count, and list route ascents.

#### Scenario: Filter routes by grade range
- **WHEN** a user selects a minimum and a maximum grade and applies the filter
- **THEN** only routes whose grade index lies within the selected range (inclusive) are listed and the total count reflects the filter

#### Scenario: Filter routes by country, region, and area
- **WHEN** a user selects a country (`Land`), then narrows by `Region` or `Gebiet` and applies the filter
- **THEN** the child dropdown options are scoped to the selected parent, and tree, list, and map views show only matching records with the filters encoded in the URL

#### Scenario: Lazy collapsible geographic tree with optional summit groups
- **WHEN** a user expands a country, region, and area in the `Wege` tree view
- **THEN** each level loads its matching children on demand with route counts; areas with `GIPFELGRUPPEN` show those groups alongside ungrouped summits directly under the area, expanding a summit loads its routes with grade, quality, tags, and owner ascent count, and selecting any branch or route shows its detail pane

#### Scenario: Toggle between tree and flat list preserves filters and URL
- **WHEN** a user switches between the tree view and the paginated flat list view in `/wege`
- **THEN** active filters and selection remain applied, the chosen mode is reflected in the URL, and reloading restores the same view mode and filters

#### Scenario: Switch to summit map mode preserves filters and URL
- **WHEN** a user switches to the summit map mode in `/wege`
- **THEN** active filters and selection remain applied, the URL encodes `?view=map`, and reloading restores the map view with the same filters and selection

#### Scenario: Route quality displays distinct monotonic symbols
- **WHEN** routes have quality values `-2`, `-1`, `0`, `1`, `2`, or `3`
- **THEN** the `Wege` list, tree route rows, and route detail display distinct monotonic symbols (`--`, `-`, `~`, `★`, `★★`, `★★★`) matching TB6's `Q` scale, and unset quality renders as `–`

#### Scenario: Route detail content
- **WHEN** a user opens a route's detail
- **THEN** the detail shows grades (Saxon base `a.f.`, plus unsupported `o.U.` and redpoint `RP` if present, and the original grade with its area's scale if present), quality, character/protection/requirement/inclination tags, description, crux and tip if present, and the route's ascents with date, partners, and style

#### Scenario: Route detail keeps first-ascent records reachable
- **WHEN** a user opens the detail of a route that has a historical first-ascent record without the owner
- **THEN** that ascent is listed, visibly marked as not the owner's, and its detail can be opened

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
The backend SHALL provide `GET /api/laender` and a lazy `GET /api/wege/tree` serving `land`, `region`, `gebiet`, `gebiet_children`, `gruppe_gipfel`, and `wege`. Without route-content filters, scoped empty hierarchy nodes SHALL remain reachable. With search, grade, or owner-only filters, branches SHALL be pruned to matching routes, including owner attempts. Children SHALL follow the entity-ordering contract.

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

#### Scenario: Populate a fresh hierarchy
- **WHEN** a user browses without route-content filters and creates a country, region, area, group, or summit with no routes
- **THEN** the node is reachable with zero route counts and can be selected to create its children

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

### Requirement: Ascent browsing view
The UI SHALL provide an ascent view at `/begehungen` toggling between a temporal tree (`Year -> Month -> Day`, default) and a paginated flat list (`?view=list`, newest first). It SHALL default to owner ascents (marking attempts) and offer an *"Only my ascents"* toggle whose off state (`?all=1`) includes marked non-owner ascents in both modes. It SHALL filter by person (and year in list mode), keep `/begehungen?jahr=<year>` links working, and open ascent detail via `?beg=<id>`.

#### Scenario: Filter ascents by person and year
- **WHEN** a user switches to list mode, selects a person and a year, and applies the filter
- **THEN** only matching ascents in that year with that person in the rope team are listed and the URL encodes the active filters

#### Scenario: Ascent detail shows rope team
- **WHEN** a user opens an ascent's detail from either the day view or the flat list
- **THEN** the detail shows date, route, summit, area, region, grade, note if present, and each rope-team member with role, style, and ascent grade

#### Scenario: First-ascent records are not listed
- **WHEN** the database contains an ascent whose rope team does not include the owner
- **THEN** the ascent view excludes it by default and total counts exclude it, while unchecking *"Only my ascents"* (`?all=1`) includes it across both tree and list modes with a visible non-owner marker

#### Scenario: Owner attempts are listed and marked
- **WHEN** the owner's rope-team entry of an ascent is marked as an attempt
- **THEN** both the day detail and flat ascent list show the ascent with a visible attempt marker

#### Scenario: Legacy year query link remains valid
- **WHEN** a user opens `/begehungen?jahr=2024` directly in a browser tab
- **THEN** the view opens scoped to year `2024` without an error

### Requirement: Temporal ascent tree and breadcrumb navigation
The `/begehungen` view SHALL present a 3-level lazy collapsible tree (`Year -> Month -> Day`, newest first) with role-split bucket counts, an interactive breadcrumb (`All > Year > Month > Day`), and a responsive split detail pane. Selecting a level SHALL navigate to `/begehungen/{year}[/{month}[/{day}]]` with browser history, and opening a deep link SHALL expand ancestor branches and show its detail pane.

#### Scenario: Deep link to a climbing day restores tree, breadcrumb, and detail pane
- **WHEN** a user opens `/begehungen/2024/05/17` directly in a new browser tab
- **THEN** the tree expands `2024` and `2024-05`, selects `2024-05-17`, renders the breadcrumb `All > 2024 > May > 2024-05-17` in the active UI language, and opens the day detail pane

#### Scenario: Clicking an ancestor breadcrumb segment navigates up the timeline
- **WHEN** a user viewing `/begehungen/2024/05/17` clicks the `2024` segment in the breadcrumb
- **THEN** the UI navigates to `/begehungen/2024`, preserves active filters such as `person` and `all`, and displays the year detail pane

#### Scenario: Localized month and weekday labels follow the UI language
- **WHEN** the user switches the UI language between German and English while viewing the temporal tree or detail pane
- **THEN** month and weekday labels update immediately to the active language while the URL remains unchanged

### Requirement: Year detail pane with calendar heatmap
Selecting a year in `/begehungen/{year}` SHALL display a year detail pane with summary counts (total, lead, follow, attempts, climbing days, distinct routes, summits, and areas), a calendar heatmap covering all days of that year by week and weekday with intensity scaled by daily ascent count, and a clickable list of active months. Clicking an active day in the heatmap SHALL navigate to `/begehungen/{year}/{month}/{day}`.

#### Scenario: Year heatmap displays daily activity and navigates on click
- **WHEN** a user opens `/begehungen/2024` and clicks a heatmap cell for `2024-05-17` which has recorded ascents
- **THEN** the cell displays its date and ascent count in an accessible label/tooltip and clicking it navigates to `/begehungen/2024/05/17`

#### Scenario: Year heatmap works offline
- **WHEN** the application runs without internet connectivity and a user opens `/begehungen/2024`
- **THEN** the year calendar heatmap renders completely without external network requests

### Requirement: Month and day detail panes with chronological ordering
Selecting a month in `/begehungen/{year}/{month}` SHALL display month summary counts and clickable active days with ascent breakdowns and a day-note indicator when a `TAGESNOTIZ` exists. Selecting a day in `/begehungen/{year}/{month}/{day}` SHALL display day summary counts and a flat chronological ascent list ordered by `BEGEHUNGEN.POSNR` ascending (`NULL`s last) then `ID`, opening ascent detail via `?beg=<id>`.

#### Scenario: Day ascents preserve POSNR climbing order
- **WHEN** a day has multiple ascents across one or more summits with distinct `POSNR` values
- **THEN** the day detail pane lists them in ascending `POSNR` order (with `NULL` `POSNR` values last, tied by `ID`) rather than regrouping by summit

#### Scenario: Opening an ascent from the day detail pane updates URL and history
- **WHEN** a user clicks an ascent row inside `/begehungen/2024/05/17` and then presses browser back
- **THEN** clicking opens the ascent detail panel with `?beg=<id>` in the URL and pressing back closes the panel while keeping `/begehungen/2024/05/17` open

### Requirement: Editable day notes on the day detail pane
The day detail pane at `/begehungen/{year}/{month}/{day}` SHALL display `TAGESNOTIZ` records for that date belonging to the active logbook owner. When a logbook owner is resolved, users SHALL be able to create, edit (title, note text, private flag), and delete day notes directly in the day detail pane, updating displayed notes and month/day note indicators without a page reload.

#### Scenario: Create and edit a day note from the day detail pane
- **WHEN** a user opens a climbing day without a note, enters a title and note text, and saves it
- **THEN** the UI persists the note via the backend, displays the saved note in the day detail pane, and shows a day-note indicator for that day in the tree and month pane

#### Scenario: Delete a day note from the day detail pane
- **WHEN** a user deletes an existing day note from the day detail pane
- **THEN** the UI removes the note via the backend and updates the day pane and note indicators immediately

#### Scenario: Day note editing is hidden without a resolved logbook owner
- **WHEN** the database has no resolvable `NUTZER` record
- **THEN** the day detail pane does not offer day-note creation or editing controls

### Requirement: Temporal ascent read endpoints expose role-split counts
The backend SHALL provide `GET /api/begehungen/tree` and `GET /api/begehungen/zeit/{year}[/{month}[/{day}]]` supporting `person_id` and `only_mine` (default `true`). Bucket counts SHALL classify ascents live from `SEILSCHAFT` and `BEGART.V` into `N_LEAD`, `N_FOLLOW`, `N_ATTEMPTS`, and `N_OTHER` summing to `N_TOTAL`, and `GET /api/stats` SHALL add `N_LEAD`, `N_FOLLOW`, and `N_ATTEMPTS` to `summary` and `N_LEAD`/`N_FOLLOW` to `per_year` and `grade_dist`.

#### Scenario: Temporal tree and detail endpoints classify lead, follow, attempts, and non-owner ascents
- **WHEN** a client requests `GET /api/begehungen/tree?level=year` with `only_mine=true` or `only_mine=false`
- **THEN** every returned year bucket satisfies `N_LEAD + N_FOLLOW + N_ATTEMPTS + N_OTHER == N_TOTAL`, with `N_OTHER == 0` when `only_mine=true`

#### Scenario: Year detail endpoint returns daily counts for the heatmap
- **WHEN** a client requests `GET /api/begehungen/zeit/2024`
- **THEN** the response includes year summary counts, ordered active `months`, and per-day activity entries (`days`) covering every date in `2024` that has at least one matching ascent

#### Scenario: Invalid calendar date on temporal detail endpoint is rejected
- **WHEN** a client requests `GET /api/begehungen/zeit/2024/02/31` or `GET /api/begehungen/zeit/2024/13`
- **THEN** the backend responds with HTTP 422

### Requirement: Statistics view
The UI SHALL provide a statistics view with summary figures (successful ascents, lead, follow, attempts, distinct routes, summits, areas, first/last year) and charts for ascents per year, grade distribution, top rope partners, and most visited areas. Lead and follow SHALL be computed live from successful owner `SEILSCHAFT` entries via `BEGART.V` (`T`=lead, `F`=follow), with stacked lead/follow series and legend on *ascents per year* and *grade distribution*; top partners SHALL exclude the owner.

#### Scenario: Statistics render from current data
- **WHEN** a user opens the statistics view
- **THEN** the summary figures show successful ascents, lead ascents, follow ascents, and attempts (with lead plus follow equal to successful ascents), and all four charts reflect current API data with stacked lead and follow bars plus legend on *ascents per year* and *grade distribution*

#### Scenario: Historical records do not distort statistics
- **WHEN** the database contains an 1886 first-ascent record without the owner and the owner's earliest ascent is in 1993
- **THEN** the first ascent year shown is 1993 and the ascent, lead, follow, and attempt counts exclude the 1886 record

#### Scenario: Attempts are not counted
- **WHEN** the owner has 2987 ascents of which 218 are the owner's attempts (1995 successful lead, 774 successful follow)
- **THEN** the statistics show 2769 successful ascents, 1995 lead, 774 follow, and 218 attempts separately, and attempts do not appear in the per-year, grade, partner, or area charts

#### Scenario: Owner is not their own partner
- **WHEN** a user opens the statistics view
- **THEN** the top rope partners chart does not contain the logbook owner

### Requirement: UI works without internet access
The UI SHALL load all of its scripts, styles, and fonts from the backend, so all non-map views are
fully functional on a machine without internet access and make zero requests to external hosts.
External map tile and style requests SHALL occur strictly on demand when the user opens the summit
map view or the map coordinate picker, and SHALL degrade cleanly when offline.

#### Scenario: Offline use
- **WHEN** the backend runs on a machine without internet connectivity and a user opens every non-map view (`Tree`, `List`, `Begehungen`, `Personen`, `Statistik`, `Datenbank`)
- **THEN** all views, including charts, render without any requests to external hosts

#### Scenario: On-demand external boundary for map assets
- **WHEN** a user browses `/wege` in `Tree` or `List` mode without opening the map or map coordinate picker
- **THEN** no map tile or external basemap style requests are issued

### Requirement: Loading and error states are visible
The UI SHALL show a loading indicator while view data is being fetched. It SHALL show a
visible error message, instead of a blank or stale view, when an API request fails.

#### Scenario: API request fails
- **WHEN** an API request for a view's data fails with a server error or network error
- **THEN** the view shows an error message and offers to retry the request

### Requirement: Application branding identifies the app as Tourenbuch light
The web UI and backend API metadata SHALL identify the application as `Tourenbuch light` in the
browser document title, the main header brand heading across all UI languages, and the backend
OpenAPI specification title.

#### Scenario: Browser tab and header show Tourenbuch light in German
- **WHEN** a user opens the application with the German UI active
- **THEN** the HTML document title is `Tourenbuch light` and the main header heading displays `Tourenbuch light` followed by the German subtitle `Klettertagebuch`

#### Scenario: Header keeps brand name in English
- **WHEN** a user switches the UI language to English
- **THEN** the main header heading displays `Tourenbuch light` followed by the English subtitle `Climbing logbook`

#### Scenario: Backend OpenAPI metadata reports Tourenbuch light
- **WHEN** a client requests `/openapi.json` from the backend
- **THEN** the returned OpenAPI document's `info.title` is `Tourenbuch light`

### Requirement: Database backup and restore view
The UI SHALL provide a dedicated Database view at `/datenbank`, reachable from a top-level navigation tab in the main header in both German (*Datenbank*) and English (*Database*). The view SHALL display active database status (including rolling rollback availability), allow downloading a full online backup as `.sqlite.zip` or `.sqlite`, and allow restoring a full database backup with explicit replacement confirmation.

#### Scenario: Navigate to the Database view in German and English
- **WHEN** a user clicks the *Datenbank* tab in German (or *Database* in English) or opens `/datenbank` directly
- **THEN** the UI navigates to `/datenbank`, marks the Database tab as active, and displays the current database metadata, backup download controls, and restore section in the active UI language

#### Scenario: Download a full database backup from the UI
- **WHEN** a user triggers a backup download in `.sqlite.zip` or `.sqlite` format from `/datenbank`
- **THEN** the UI initiates a download from the backend backup endpoint in the selected format without navigating away from the view

#### Scenario: Require explicit confirmation before full-database restore
- **WHEN** a user selects a `.sqlite` or `.sqlite.zip` file to restore in `/datenbank`
- **THEN** the UI SHALL NOT upload or replace the database until the user explicitly confirms in a warning step stating that the entire database (catalog and all personal ascents, rope teams, persons, and notes) will be replaced and the previous database saved as `.previous`

#### Scenario: Successful restore refreshes application data
- **WHEN** a user confirms restoring a valid backup file and the backend succeeds
- **THEN** the UI displays a confirmation summary of the restored database and invalidates cached logbook queries so all other views reflect the restored data immediately

#### Scenario: Failed restore shows backend validation error clearly
- **WHEN** a user confirms restoring an invalid or corrupted backup file and the backend returns an error detail
- **THEN** the UI displays an error message in the active UI language containing the backend's validation detail unchanged and keeps the restore workflow recoverable

### Requirement: Personen navigation tab and master-detail browsing view
The UI SHALL provide a top-level `Personen` tab at `/personen` in German (*Personen*) and English (*Persons*) with a responsive split master-detail layout. It SHALL list all `PERSONEN` with name, nickname, shared successful ascent count, and last climbed date; filter by search and an *"Only my rope partners"* toggle (off by default); sort by name (default), ascent count, or recency; and encode filters, sort, selected person, and open ascent in the URL.

#### Scenario: Navigate to the Personen view and browse all persons
- **WHEN** a user clicks the *Personen* tab in German (or *Persons* in English) or opens `/personen` directly
- **THEN** the UI displays the `Personen` view sorted alphabetically by last name then first name, showing all persons including persons with zero ascents

#### Scenario: Filter Personen by Seilpartner toggle and text search
- **WHEN** a user enables the *"Only my rope partners"* toggle and types a substring matching a partner's name or nickname
- **THEN** only rope partners of the active logbook owner matching the search query are listed, and `?partners=1&q=...` is encoded in the URL so reloading restores the same filtered list

#### Scenario: Sort Personen by shared ascent count or recency
- **WHEN** a user switches the sort control to shared ascent count or last climbed date
- **THEN** the list reorders accordingly, `?sort=...` is reflected in the URL, and persons without shared ascents sort after persons with shared ascents

#### Scenario: Database without a resolved logbook owner hides the Seilpartner toggle
- **WHEN** no `NUTZER` record can be resolved from the database
- **THEN** the UI hides the *"Only my rope partners"* toggle while keeping search, sorting, person details, and CRUD controls operational

### Requirement: Person detail pane displays metadata, shared statistics, and clickable ascents
Selecting a person on `/personen` SHALL display a detail pane showing populated metadata (`VORNAME`, `NAME`, `SPITZNAME`, `GEB`, `GEST`, `NOTIZ`, `PRIOR`, and logbook-user badge when linked to `NUTZER`), shared climbing summary statistics with the active owner (successful ascents, lead/follow split, attempts, active year span, highest grade, and top areas), and a chronological list of shared ascents whose rows open ascent detail (`?beg=<id>`) or navigate to the route.

#### Scenario: Inspect a rope partner's metadata, summary stats, and shared ascents
- **WHEN** a user selects a rope partner in `/personen`
- **THEN** the detail pane shows the partner's populated metadata, summary statistics of ascents shared with the active owner, and a newest-first list of shared ascents

#### Scenario: Open an ascent detail from a person's shared ascents list
- **WHEN** a user clicks a shared ascent row in the person detail pane and then presses browser back
- **THEN** clicking opens the ascent detail panel with `?beg=<id>` in the URL, and pressing back closes the ascent detail while keeping the same person selected

#### Scenario: Inspect a person with no shared ascents
- **WHEN** a user selects a person who has zero ascents shared with the active owner
- **THEN** the detail pane shows the person's metadata and an empty-state message for shared ascents without errors

### Requirement: In-place Personen creation, editing, and safe deletion in the UI
The `/personen` view SHALL provide a `+ Person` action to create a new person and in-place edit and delete controls inside the person detail pane. Mutations SHALL refresh cached person and logbook queries immediately without a page reload, and deletion SHALL require explicit confirmation showing `SEILSCHAFT` dependent counts when the backend responds with HTTP 409, while disabling or clearly refusing deletion of a `NUTZER`-linked person.

#### Scenario: Create a new person from the Personen view
- **WHEN** a user opens the `+ Person` form, enters a first and/or last name (and optional nickname, dates, note, priority), and saves
- **THEN** the UI persists the person via `POST /api/personen`, refreshes the list, and selects the newly created person in the detail pane even when the *"Only my rope partners"* filter was active

#### Scenario: Edit an existing person inline
- **WHEN** a user enters edit mode in a person's detail pane, updates fields, and saves
- **THEN** the UI persists the changes via `PUT /api/personen/{id}`, exits edit mode, and displays the updated metadata in both the list and the detail pane

#### Scenario: Delete a person with dependent SEILSCHAFT rows requires confirmation
- **WHEN** a user triggers delete for a non-`NUTZER` person who appears in `SEILSCHAFT`
- **THEN** the UI displays the backend's dependent `SEILSCHAFT` count warning (noting that ascents themselves remain preserved) and only sends `force=true` after explicit user confirmation

#### Scenario: Deletion of a NUTZER-linked person is prevented in the UI
- **WHEN** a user views a person who is linked to a `NUTZER` record
- **THEN** the UI indicates that logbook users cannot be deleted and does not allow removing that person

### Requirement: Backend exposes enriched Personen list and detail endpoints
The backend SHALL enrich `GET /api/personen` with `LAST_DATUM`, `IS_OWNER`, `IS_SEILPARTNER`, and `IS_NUTZER` while preserving `ID`, `NAME`, `VORNAME`, `SPITZNAME`, and `N_BEGEHUNGEN` for backward compatibility, and SHALL provide `GET /api/personen/{person_id}` returning full person metadata, owner-scoped shared climbing summary statistics, and chronological shared ascents (or `{}` when the person does not exist).

#### Scenario: Enriched Personen list preserves existing fields and flags rope partners
- **WHEN** a client requests `GET /api/personen` against a database with a resolved logbook owner
- **THEN** every returned person includes `N_BEGEHUNGEN`, `LAST_DATUM` (or `null`), `IS_OWNER`, `IS_SEILPARTNER` (true only for non-owner persons sharing at least one owner ascent), and `IS_NUTZER`

#### Scenario: Fetch detail for an existing Person with shared ascents
- **WHEN** a client requests `GET /api/personen/{person_id}` for a partner who shares ascents with the active owner
- **THEN** the backend returns HTTP 200 with full metadata (`GEB`, `GEST`, `NOTIZ`, `PRIOR`, `IS_OWNER`, `IS_NUTZER`), shared summary statistics (`N_BEGEHUNGEN`, `N_LEAD`, `N_FOLLOW`, `N_ATTEMPTS`, `ERSTE`, `LETZTE`, `MAX_GRDX`, `MAX_GRAD_TEXT`, `top_areas`), and chronological `begehungen`

#### Scenario: Fetch detail for a non-existent Person
- **WHEN** a client requests `GET /api/personen/99999`
- **THEN** the backend responds with HTTP 200 and `{}`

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

### Requirement: Upper hierarchy details expose ratings and notable flags
Region, area, and summit-group detail APIs and panes SHALL expose region `B`, area `Q` and `B`, and group `QGR`, `KINDFGR`, and `B`. Ratings SHALL use the existing quality scale, preserving `0` as valid, with child-friendliness hints from `Q.K_HINT`. Raw ratings SHALL accompany resolved hints. Only populated ratings and flags equal to `'T'` SHALL be displayed.

#### Scenario: Region and area metadata
- **WHEN** a user selects a notable region and an area with `Q = 0` and `B = 'T'`
- **THEN** their detail APIs return the stored flags and area rating, the panes show notable badges, and the area's quality is displayed as `~` rather than hidden

#### Scenario: Group quality and child-friendliness
- **WHEN** a user opens a group with `QGR = 2` and `KINDFGR = 0`
- **THEN** the API returns both raw ratings and the resolved child-friendliness hint, and the pane shows `★★` quality and the valid child-friendliness rating with its hint

### Requirement: Summit details display populated descriptive metadata
`GET /api/gipfel/{id}` and summit detail SHALL expose and display alternate name, resolved summit type, quality (`QG`), child-friendliness (`KINDF` with `Q.K_HINT`), GPS coordinates, and active notable/marked/private flags. Raw IDs, ratings, and flags SHALL remain available alongside resolved labels. Empty metadata SHALL be hidden; numeric zero SHALL NOT be mistaken for an empty rating or coordinate.

#### Scenario: Fully populated summit
- **WHEN** a summit has an alternate name, a type resolving to `Massiv`, `QG = 3`, `KINDF = 1`, coordinates, and `B`, `X`, and `PRIVAT` equal to `'T'`
- **THEN** the detail API exposes those values and the pane displays the alternate name, type, `★★★` quality, child-friendliness with its hint, coordinates, and the three flags without removing its routes or note

#### Scenario: Empty metadata and zero coordinates
- **WHEN** a summit has `QG = 0`, `GPS_B = 0`, and no alternate name, child-friendliness, or active flags
- **THEN** the pane displays `~` quality and the available zero coordinate but no empty metadata rows or inactive flag badges

### Requirement: Summit closure details display recurring seasonal bounds
Summit detail SHALL expose raw `STATUS`, `SPERRDATAB`, and `SPERRDATBIS`, resolve nonzero closure status, and display valid recurring day/month bounds without inventing a year. Bounds SHALL use one-based non-leap-year day numbers; `0`, missing values, and values outside `1..365` SHALL have no formatted date. A positive status SHALL remain visible without dates, including when its lookup is unavailable.

#### Scenario: Seasonal closure
- **WHEN** a summit has `STATUS = 2`, `SPERRDATAB = 46`, and `SPERRDATBIS = 150`
- **THEN** its detail shows `zeitweilig` and the recurring interval 15 February through 30 May, formatted for the UI language without a calendar year

#### Scenario: Interval crosses year-end
- **WHEN** a summit has a positive closure status and seasonal bounds `46` and `45`
- **THEN** the pane displays 15 February through 14 February as a recurring interval crossing year-end rather than rejecting it or swapping its bounds

#### Scenario: Missing or invalid bounds
- **WHEN** a summit has positive closure status, one valid bound, and another bound of `0` or `366`
- **THEN** the raw values remain in the API, only the valid bound is formatted with an explicit from/to label, and the closure warning remains visible

#### Scenario: No closure
- **WHEN** a summit's status is `0` or missing
- **THEN** no closure warning or seasonal closure section is displayed

### Requirement: Ascent detail displays historical numbering and uncertain dates
`GET /api/begehungen/{id}` SHALL expose `GEZ`, `DU`, and `DU_TEXT`. Ascent detail SHALL display positive `GEZ` as historical route ascent numbering, distinct from personal counters. When `DU = 'T'`, nonempty `DU_TEXT` SHALL be the displayed historical date; otherwise detail SHALL retain `DATUM` and indicate uncertainty. Exact dates SHALL retain their existing display, and fuzzy-date editing SHALL NOT be added.

#### Scenario: Historical route ascent numbering
- **WHEN** an ascent has `GEZ = 17`
- **THEN** detail displays historical route ascent number 17, and `GEZ = 0` or a missing value displays no such number

#### Scenario: Uncertain historical date with text
- **WHEN** an ascent has `DU = 'T'` and `DU_TEXT = 'Sommer 1917'`
- **THEN** its detail title displays `Sommer 1917` as stored rather than presenting `DATUM` as an exact date

#### Scenario: Uncertain date without text
- **WHEN** an ascent has `DU = 'T'` and empty `DU_TEXT`
- **THEN** detail retains the available `DATUM` or existing missing-date fallback and visibly marks the date as uncertain

### Requirement: Ascent detail displays participant notes
Ascent detail SHALL display each rope-team member's nonempty `SEILSCHAFT.NOTIZ` without replacing role, style, or grade information. If no member has a note, no empty note column or section SHALL be shown. Participant notes SHALL remain database content shown unchanged in both UI languages.

#### Scenario: Mixed participant notes
- **WHEN** an ascent's rope team includes one member with a note and another without one
- **THEN** detail displays the note on the correct member's row and preserves both members' existing information and ordering

### Requirement: Ascent rows display original route grades
Flat ascent and temporal day APIs SHALL include `WEGE.GRDO` on their items. Their rows SHALL append a nonempty original grade in brackets beside the Saxon grade only when it differs from that grade; with no Saxon grade, the original grade SHALL still be visible. Existing grade semantics, row ordering, filters, counts, and navigation SHALL remain unchanged.

#### Scenario: Different original grade in both views
- **WHEN** a route has Saxon grade `IV` and original grade `4-`
- **THEN** its ascent rows in flat list and day detail display `IV [4-]`

#### Scenario: Duplicate, missing, or standalone original grade
- **WHEN** ascent rows have matching Saxon/original grades, empty original grade, or only original grade `6a`
- **THEN** matching grades are not duplicated, empty originals add no brackets, and the standalone original grade remains visible

### Requirement: Ascent details expose live personal running counters
Ascent detail SHALL expose `OWNER_BEG_NR` and `OWNER_VORSTIEG_NR` for dated successful owner ascents: successful ascent count and successful lead count through the selected ascent. Counters SHALL be global, independent of browsing filters, use date then day order (`POSNR`, nulls last, then ID), and count each ascent once. Attempts, non-owner ascents, undated ascents, and unresolved owners SHALL have null counters. Detail SHALL show available counters subtly.

#### Scenario: Personal counters distinguish successful leads and follows
- **WHEN** the owner's dated history contains a lead, an attempt, and a follow in that order
- **THEN** the lead returns counters `1` and `1`, the attempt returns null counters, and the follow returns counters `2` and `1`

#### Scenario: Deterministic day order and duplicate rope-team entries
- **WHEN** same-day successful owner ascents have tied or missing `POSNR` and duplicate owner rope-team entries
- **THEN** counters use non-null `POSNR` first with ID tie-breaking and missing `POSNR` last, and each ascent contributes once

#### Scenario: Owner counters do not inherit unscoped fallback
- **WHEN** the selected ascent is historical/non-owner or undated, or the database has no resolvable owner
- **THEN** its counters are null and no personal counter badges are displayed, while existing unscoped browsing behavior remains intact

#### Scenario: Counters update after history changes
- **WHEN** an earlier successful owner ascent or its owner role changes and detail is fetched again
- **THEN** counters reflect the current history rather than a stored legacy count or a view-filtered count

### Requirement: Summit details expose live personal summit progress
Summit detail SHALL expose `OWNER_GIPFEL_NR`, the summit's ordinal among distinct summits first successfully climbed by the owner, and `OWNER_N_BEGEHUNGEN`, its successful owner ascent count. Ordinals SHALL use the first dated success in date/day order with ID tie-breaking. Attempts and other climbers SHALL NOT contribute. Unresolved owners SHALL yield null values; never-successfully-climbed summits SHALL yield null ordinal and zero count. Detail SHALL show only positive progress.

#### Scenario: Repeat climbs do not change discovery ordinal
- **WHEN** the owner successfully climbs summit A, summit B, and summit A again
- **THEN** A has ordinal `1` and count `2`, B has ordinal `2` and count `1`, and the summit panes display those values

#### Scenario: Attempt-only, ownerless, or undated summit history
- **WHEN** a summit has only owner attempts, no resolved owner, or successful owner ascents without a usable date
- **THEN** attempt-only history yields null ordinal and zero count, ownerless history yields null progress, and undated successes count without receiving a discovery ordinal unless a dated success exists

### Requirement: Read metadata extensions preserve compatibility and localization
Metadata additions SHALL preserve existing detail fields, ancestor IDs, children, filters, and navigation. Missing optional columns or lookups SHALL yield null metadata, not failed reads. Existing missing detail IDs SHALL still return HTTP 200 `{}`. New UI labels and formatted dates/counts SHALL follow German/English selection while stored names, notes, and lookup text remain unchanged. Reading metadata SHALL NOT modify the database.

#### Scenario: Minimal database and missing detail
- **WHEN** detail and ascent list/day APIs read a minimal database lacking the newly surfaced optional columns or lookups, or request a nonexistent detail ID
- **THEN** supported reads still succeed with null optional metadata, and nonexistent detail IDs still return HTTP 200 `{}`

#### Scenario: Switching language preserves content and context
- **WHEN** a user switches between German and English with a populated detail open
- **THEN** new labels, dates, and counters follow the language, stored text remains unchanged, and selection, URL, filters, and navigation context are preserved

### Requirement: Geographic hierarchy supports in-place creation and editing
The explorer SHALL offer root country creation and parent-context child creation for every geographic level, plus edit controls in each selected node's detail pane. Forms SHALL initialize from complete detail data, validate input, and save without leaving the explorer. Cancellation SHALL make no writes. Draft loss on navigation SHALL require confirmation.

#### Scenario: Create each hierarchy level
- **WHEN** a user adds a country at root or a region, area, group, summit, or route from its parent pane or tree action
- **THEN** the form prefills the known parent, save selects the created record, and positioned records appear last among siblings

#### Scenario: Edit metadata without losing fields
- **WHEN** a user changes only a name or note on a populated hierarchy record
- **THEN** the complete detail-based edit preserves other metadata and memberships, and refreshed tree/list/detail text reflects the save

#### Scenario: Mutation fails or draft is cancelled
- **WHEN** save fails validation or server checks, or the user cancels a form
- **THEN** failure retains the editable draft with a visible error, while cancellation discards only the draft and leaves stored data unchanged

#### Scenario: Navigation with unsaved edits
- **WHEN** a user changes selection, closes a pane, or navigates away with a dirty form
- **THEN** the UI requires confirmation before discarding the draft and does not automatically save it

### Requirement: Summit forms manage optional groups and re-parenting
Summit forms SHALL allow selecting a group within the chosen area, clearing it, and creating a new group inline. Parent selectors SHALL use unfiltered valid choices. Moving an occupied group SHALL explain that its member summits move with it. Saved moves SHALL reconstruct ancestors while preserving compatible navigation state.

#### Scenario: Create a group while editing a summit
- **WHEN** a user creates a group inline in the summit's area
- **THEN** the new group becomes selectable without losing the summit draft; cancelling the summit does not silently delete the already saved group

#### Scenario: Change area with incompatible group
- **WHEN** a user changes a summit's area
- **THEN** the form requires explicitly clearing or replacing incompatible group membership before save

### Requirement: Route forms expose all supported metadata and attribute memberships
Route edit forms SHALL expose supported scalar fields and all seven attribute collections using lookup IDs rather than label matching. Advanced guidebook/closure fields SHALL be available without crowding the basic form. Existing lookup values SHALL remain visible even if their current labels cannot be resolved.

#### Scenario: Edit guidebook metadata and zero protection
- **WHEN** a populated route enters edit mode
- **THEN** its protection value zero, jump/original grades, guidebook warnings/ratings/grades, first-ascent data, and flags are correctly prefilled

#### Scenario: Edit seven attribute collections
- **WHEN** a route edit changes requirement, character, suitability, information, location, inclination, or protection selections
- **THEN** save sends the intended lookup IDs, retains unchanged memberships, and supports explicitly clearing a collection

### Requirement: Detail APIs provide edit-ready raw identifiers
Detail APIs SHALL retain existing resolved text and additionally expose raw positions, country typical flag, area marked flag, participant role/style IDs, and route attribute lookup IDs with ordering metadata. Missing optional columns SHALL yield nullable metadata without breaking supported reads. Missing detail IDs SHALL retain HTTP 200 `{}`.

#### Scenario: Resolve selections from raw detail data
- **WHEN** route or ascent detail contains duplicate display labels or unresolved lookup labels
- **THEN** forms can still initialize selected attribute, role, and style IDs without reverse-matching text

#### Scenario: Existing read clients remain compatible
- **WHEN** existing panels read enriched detail or query a missing ID
- **THEN** prior fields and resolved labels remain available and missing IDs still return HTTP 200 `{}`

### Requirement: Ascent CRUD works from route and day detail
Users SHALL create, edit, and delete ascents from both route detail and temporal day detail through the same editor. Route context SHALL prefill the route; day context SHALL prefill the date and provide route selection. Forms SHALL edit route, exact date, note, historical numbering, and ordered participants with role/style/attempt/note/grade fields. Ascents SHALL remain detail rows, not tree levels.

#### Scenario: Log from either entry point
- **WHEN** a user saves a new ascent from a route pane or climbing-day pane
- **THEN** the same validation and atomic write applies, the ascent is selected, and both route and day views reflect it

#### Scenario: Edit participants and numbering
- **WHEN** a user edits `GEZ`, notes, participants, roles, styles, attempts, or a manual grade override
- **THEN** save preserves the intended ordered rope team and refreshes live personal detail counters and related summaries

#### Scenario: Historical dates stay read-only
- **WHEN** an ascent has stored uncertain-date text or legacy TB5 metadata
- **THEN** no fuzzy-date or TB5 editor is shown, unchanged metadata is preserved, and save cannot submit an invalid or missing exact date

### Requirement: Quick logging reuses only successful recent choices
The ascent editor SHALL provide Today, Last used date, and Repeat last rope team helpers. Today SHALL use the local calendar date. Last-used values SHALL come from the most recent successful ascent save in the current browser session and SHALL be shared across both entry points; unavailable helpers SHALL be disabled.

#### Scenario: Repeat a climbing-day team
- **WHEN** a user successfully logs an ascent and opens another new ascent form
- **THEN** Last used date restores that saved date and Repeat last rope team copies participant IDs, roles, styles, attempt flags, and order, but not ascent-specific notes or manual grade overrides; grades derive for the newly selected route

#### Scenario: Failed or cancelled log does not update helpers
- **WHEN** an ascent save fails or is cancelled
- **THEN** last-used date and rope team remain those of the previous successful save

### Requirement: Deletion requires explicit recoverable confirmation
Hierarchy and ascent delete controls SHALL require explicit confirmation before the initial delete request. HTTP 409 dependency warnings SHALL show affected counts and require a separate cascade confirmation before sending `force=true`. Success SHALL select a surviving parent/context and remove stale detail selection. Failure SHALL retain context with a visible error.

#### Scenario: Cancel a dependent deletion
- **WHEN** a user cancels the dependency warning for a summit, upper hierarchy node, route, or ascent
- **THEN** no forced request is sent and all records remain intact

#### Scenario: Confirm cascade and refresh context
- **WHEN** a user explicitly confirms deletion with dependent records
- **THEN** the UI shows the committed result and refreshes geographic, temporal, person, and statistics data affected by the deletion without a full reload

### Requirement: Drag-and-drop persists only valid scoped reorders
The UI SHALL provide drag handles and drop indicators for positioned geographic siblings, day ascents, and participants, usable by pointer, touch, keyboard, and screen reader. Drops SHALL only reorder within the same scope, never re-parent. Filtered or paginated views SHALL move a record relative to a valid anchor without submitting only visible rows as the complete order.

#### Scenario: Reorder geographic nodes or day ascents
- **WHEN** a user drops an item before or after a sibling or an ascent of the same date
- **THEN** the stored order persists after reload and selection, filters, and tree expansion remain intact

#### Scenario: Reorder participant draft or saved team
- **WHEN** a participant is dragged within an ascent editor or persisted participant collection
- **THEN** a draft changes order only until save, while an explicitly persisted reorder keeps participant IDs and metadata unchanged

#### Scenario: Invalid targets and unpositioned entities
- **WHEN** a user attempts a cross-parent, cross-day, group/country, or mixed-type drop
- **THEN** the UI rejects the target without writing, and no unsupported order controls are offered

#### Scenario: Failed drop restores committed order
- **WHEN** reorder persistence fails
- **THEN** the UI retains or restores the server order, reports the error, and permits retry without losing selection

### Requirement: Mutations preserve context and refresh dependent views
Successful mutations SHALL refresh affected hierarchy children/details, route/ascent lists, temporal buckets/heatmaps, person summaries, statistics, and live progress. Filters SHALL not be silently removed to reveal newly saved records; selected detail SHALL remain reachable with a clear indication when the saved item is excluded from the master view. UI text SHALL follow DE/EN catalogs.

#### Scenario: Created item is excluded by active filters
- **WHEN** a newly created route has no owner ascent while the owner-only filter is active
- **THEN** its selected detail remains reachable, the filter remains active, and the UI explains why the route is absent from the filtered master view

#### Scenario: Re-parent selected record
- **WHEN** a selected record is moved to another parent
- **THEN** selection remains on that ID, its breadcrumb shows its new ancestors, and incompatible old parent scope is cleared explicitly while unrelated filters remain

#### Scenario: Language and offline use
- **WHEN** CRUD and reordering are used in German or English without internet access
- **THEN** labels, confirmations, and feedback use the chosen language, stored content stays unchanged, and no external service is required

### Requirement: Route detail displays one Alpine Multi-pitch section
Route detail SHALL offer one compact accessible collapsible Alpine / Multi-pitch section when MSL exists or TYP is 10. It SHALL display populated pitches, meters, explicitly labeled decimal-hour times, resolved UIAA/obligatory/aid grades, breakdown, and four plain-text notes. It SHALL preserve A0 and identify unresolved grades without fabricating labels or converting original grades.

#### Scenario: Complete and sparse metadata
- **WHEN** a user opens a qualifying route with complete or sparse MSL metadata
- **THEN** one keyboard-operable section displays populated fields, preserves multiline notes, and omits empty field rows

#### Scenario: Aid grade zero and unknown UIAA grade
- **WHEN** MSL contains aid grade 0 and an unresolved overall UIAA reference
- **THEN** the section displays A0 and identifies the unknown reference rather than hiding aid zero or inventing a UIAA grade

#### Scenario: Alpine route without metadata
- **WHEN** a user opens a type-10 route without MSL
- **THEN** the section identifies its route type and absence of recorded multi-pitch metadata without displaying invented pitches or times

### Requirement: Route forms independently manage multi-pitch metadata
Route create/edit forms SHALL support optional MSL fields and independent route-type selection. They SHALL offer the section for MSL presence or type 10, suggest it for an alpine summit, and allow opt-in on any route. Collapsing or hiding the section SHALL NOT remove data; removal SHALL require an explicit action. Untouched fields and unresolved legacy values SHALL be preserved.

#### Scenario: Create from a summit with multi-pitch data
- **WHEN** a user creates a route from a summit and opts into pitches, length, or other MSL fields
- **THEN** route and MSL save together using the selected route type, without requiring a second save

#### Scenario: Suggestions do not change classification
- **WHEN** a user creates a sport route on an alpine summit or an alpine route in a quarry
- **THEN** the form supports the chosen route type and independent MSL selection without automatically changing either

#### Scenario: Hidden versus explicitly removed metadata
- **WHEN** a user collapses the section or explicitly requests removal of the sole MSL row
- **THEN** collapsing preserves all data, while explicit removal is represented separately and leaves route type unchanged

#### Scenario: Invalid input and cancellation
- **WHEN** a route/MSL save fails validation or a draft is cancelled
- **THEN** failure retains the draft with a visible error and cancellation makes no write; dirty navigation uses the existing confirmation behavior

### Requirement: Multi-pitch indicators appear inline without extra detail fetches
Geographic tree routes, flat routes, summit route rows, and ascent flat/day/detail views SHALL display compact available pitch/meter summaries, an alpine indicator for type-10 routes, and a conflict indicator for duplicate MSL. MSL presence without populated totals SHALL remain identifiable. Rendering displayed rows SHALL NOT require a separate route-detail request per row or alter existing grade displays and navigation.

#### Scenario: Route and ascent surfaces agree
- **WHEN** a route has 11 pitches and 400 meters
- **THEN** its geographic and ascent rows show the same compact metadata from their normal view responses without additional per-row detail requests

#### Scenario: Type-only empty and conflicting data
- **WHEN** rows reference type-10 routes without MSL, empty MSL records, or duplicate MSL records
- **THEN** they show the appropriate alpine, metadata-presence, or conflict indication without invented totals or duplicate rows

### Requirement: Users manually resolve duplicate multi-pitch records
Route detail SHALL show every conflicting MSL row with its ID and available metadata and allow selecting an individual duplicate for deletion with explicit confirmation. Cancellation SHALL make no request. Normal MSL editing/removal SHALL remain disabled during conflict, while ordinary route editing stays available. Failed deletion SHALL preserve context and display an error.

#### Scenario: Select and confirm one duplicate
- **WHEN** a user selects and confirms deletion of one conflicting MSL row
- **THEN** only that row is removed, remaining rows stay visible, and normal MSL editing becomes available when one row remains

#### Scenario: Cancel or fail resolution
- **WHEN** a user cancels confirmation or the selected-row deletion fails
- **THEN** cancellation makes no write and failure retains the conflict with a recoverable visible error

#### Scenario: Resolution while a route draft is dirty
- **WHEN** a user tries to switch from a dirty route draft to duplicate resolution
- **THEN** the existing draft-loss guard requires confirmation before replacing the draft, without silently saving or discarding it

### Requirement: Multi-pitch interactions preserve localization and refresh context
New labels, units, confirmations, and feedback SHALL support DE/EN and offline operation. Stored notes, time text, and lookup labels SHALL remain content, not translated data. Successful MSL saves/removals and duplicate deletion SHALL refresh affected route/ascent views without losing compatible selection, filters, ordering, or pagination.

#### Scenario: Change language and work offline
- **WHEN** a user switches DE/EN or uses multi-pitch controls without internet connectivity
- **THEN** controls remain usable, labels follow the chosen language, and stored content remains unchanged

#### Scenario: Refresh after metadata mutation
- **WHEN** a user saves pitches, removes MSL, or resolves duplicates
- **THEN** affected detail/tree/list/summit/ascent indicators refresh while compatible navigation context remains intact

### Requirement: Database view provides additive catalog package import
The Database view (`/datenbank`) SHALL include a dedicated Catalog Import section clearly separated from full-database SQLite Restore, explaining that import merges catalog data without replacing personal ascents or notes. Users SHALL select a `.tblight.json` or `.tblight.zip` file, pick a conflict mode (`add-only`, `fill-missing` default, `update-metadata`), run a dry-run preview before applying, and view localized DE/EN results.

#### Scenario: Preview before apply is enforced on the Database view
- **WHEN** a user selects a `.tblight.zip` or `.tblight.json` file in the Catalog Import section on `/datenbank`
- **THEN** the UI allows running a dry-run preview (`POST /api/catalog/import/preview`) and SHALL NOT apply changes to the database until a preview for the current file and conflict mode succeeds and the user explicitly confirms applying the import

#### Scenario: Changing file or conflict mode clears stale preview
- **WHEN** a user has previewed a catalog package and then selects a different file or changes the conflict mode
- **THEN** the UI clears the previous preview summary and requires a fresh preview before enabling the apply action

#### Scenario: Successful catalog import displays summary and refreshes views
- **WHEN** a user confirms applying a previewed catalog package and the backend returns HTTP 200
- **THEN** the UI displays the applied per-entity counts (and rolling `.previous` backup notice), resets the pending selection, and invalidates cached queries so hierarchy, route, statistics, and database status views reflect the imported catalog immediately

#### Scenario: Catalog import error preserves backend detail in active UI language
- **WHEN** preview or apply fails with an API validation, size, conflict, or schema error
- **THEN** the UI displays an accessible error alert in the active UI language (German or English) containing the backend error detail unchanged and keeps the workflow recoverable

### Requirement: Initial logbook owner setup in the Persons view
When no logbook owner is resolved, `/personen` SHALL show an inline setup notice, a *"Set as logbook owner"* action in person detail to promote an existing person, and a *"Set as logbook owner"* checkbox in the `+ Person` form (checked by default only when no persons exist yet) that creates and promotes the person. Establishing the owner SHALL refresh all owner-scoped views without a page reload and hide setup controls once an owner exists.

#### Scenario: Promote an existing person to logbook owner
- **WHEN** a database has no logbook owner, a user selects an existing person on `/personen`, and clicks *"Set as logbook owner"*
- **THEN** the UI calls `POST /api/nutzer` with that person's ID, refreshes owner and logbook data without reloading, marks the person as the active owner and logbook user, enables owner-scoped controls, and hides the owner-setup notice and promote action

#### Scenario: Create and promote the first person in one step
- **WHEN** a database has zero persons and no logbook owner, a user opens `+ Person` on `/personen`, enters their name (leaving the pre-checked *"Set as logbook owner"* option enabled), and saves
- **THEN** the UI creates the person via `POST /api/personen`, promotes them via `POST /api/nutzer`, selects the new owner in the detail pane, and refreshes owner-scoped views

#### Scenario: Create a non-owner person when persons already exist in an ownerless database
- **WHEN** a database has existing persons but no logbook owner and a user opens `+ Person`
- **THEN** the *"Set as logbook owner"* checkbox defaults to unchecked, allowing the user to create a regular person without promoting them unless they opt in

#### Scenario: Handle promotion failure clearly without losing a created person
- **WHEN** promoting a person via `POST /api/nutzer` returns an error (such as HTTP 409 or 503)
- **THEN** the UI displays a localized error message containing the backend reason, keeps any newly created person saved, and does not leave the UI in a broken state

### Requirement: First-run ownerless discoverability across views and Database status
When the owner query succeeds with no resolved logbook owner, the application shell SHALL show a compact, non-blocking, session-dismissible notice linking to `/personen` on views other than `/personen`; it SHALL NOT appear while loading, on request errors, or once an owner exists. The Database view (`/datenbank`) status card SHALL display the active logbook owner's name or an unset indicator linking to `/personen`, localized in German and English.

#### Scenario: Show and dismiss ownerless notice outside the Persons view
- **WHEN** a user opens `/wege` (or another non-`/personen` tab) on a database with no logbook owner
- **THEN** the application shell displays a compact notice with a link to `/personen` and a dismiss button; dismissing hides the notice for the remainder of the SPA session, and navigating directly to `/personen` suppresses the global banner in favor of the view's inline notice

#### Scenario: Do not flash ownerless notice during loading, errors, or when an owner exists
- **WHEN** the owner endpoint is still loading, fails with an error, or returns a resolved owner
- **THEN** the global ownerless notice is not rendered

#### Scenario: Display active owner or setup link in Database status
- **WHEN** a user views the Database status card on `/datenbank` for an existing database
- **THEN** the status card displays the active logbook owner's name when an owner is resolved, or a localized unset status with a link to `/personen` when no owner exists

### Requirement: Geographic detail panes offer direct map shortcuts
The detail panes for `Land`, `Region`, `Gebiet`, `Gipfelgruppe`, and `Gipfel` SHALL provide a localized *"Show on map"* action that switches `/wege` to `?view=map` scoped to that node (and selecting that summit when invoked from a `Gipfel` detail pane), preserving compatible filters and creating a browser history entry.

#### Scenario: Jump from an area detail pane to the map
- **WHEN** a user views a `Gebiet` detail pane in `Tree` mode and clicks *"Show on map"*
- **THEN** `/wege` switches to `?view=map` filtered to that `Gebiet`, fits the map to its positioned summits, and browser Back returns to the prior view

#### Scenario: Jump from a positioned summit detail pane to the map
- **WHEN** a user views a `Gipfel` detail pane with coordinates and clicks *"Show on map"*
- **THEN** `/wege` switches to `?view=map` scoped to that summit's area with that summit selected and centered on the map

### Requirement: Sidebar editors provide consistent responsive compact layouts
Ascent, route, summit, and comparable geographic creation/editing and person forms SHALL use consistent compact layout conventions while preserving all supported fields and readable labels. Labels and controls SHALL reflow to fit the available editor width and browser zoom without horizontal form scrolling. Short forms SHALL NOT require unnecessary grouping navigation.

#### Scenario: Compact editing on desktop and narrow screens
- **WHEN** a user edits an ascent, route, summit, upper hierarchy record, or person on a desktop or narrow viewport, including at 200% zoom
- **THEN** labels remain readable, controls fit the available width, logical focus order follows the visible form, and all supported fields and actions remain reachable

#### Scenario: Existing values and mutations remain compatible
- **WHEN** a user changes only one field in a populated record and saves from the compact editor
- **THEN** unchanged metadata, unresolved lookup values, valid zero values, memberships, and existing navigation/refresh behavior are preserved

### Requirement: Secondary editor fields use selective disclosures
Long editors SHALL group secondary fields into named keyboard-operable disclosures while keeping primary editing controls readily available. Collapsing a section SHALL preserve its draft and SHALL NOT write, clear, or remove data. Save SHALL include changes across all sections. Expanding or collapsing sections alone SHALL NOT make the record dirty.

#### Scenario: Route and summit secondary metadata
- **WHEN** a user edits secondary route attributes, guidebook or multi-pitch data, or summit closure metadata, collapses the section, and saves
- **THEN** the edits are retained and saved, while untouched fields remain unchanged and multi-pitch removal still requires an explicit action

#### Scenario: Participant details and ordering
- **WHEN** a user edits participant notes or manual grades, collapses those details, and reorders, adds, or removes participants by keyboard
- **THEN** participant identities, edited values, and intended order remain associated correctly, and person/role/style/attempt controls and reorder handles remain readily available

#### Scenario: Disclosure changes do not trigger draft-loss warnings
- **WHEN** a user only expands or collapses sections and then cancels or leaves an otherwise unchanged editor
- **THEN** no unsaved-data confirmation is required solely because of disclosure state

### Requirement: Editing has one vertical scroll owner
During inline desktop editing the page SHALL own vertical scrolling and the editor SHALL grow naturally without a separate height-limited pane or form scrollbar. During narrow-screen modal editing the modal SHALL own vertical scrolling and background scrolling SHALL be locked. Forms and disclosure bodies SHALL NOT introduce competing vertical scroll regions.

#### Scenario: Long desktop form
- **WHEN** a user opens a long editor in the desktop split layout, expands all sections, and scrolls through it on a short viewport
- **THEN** page scrolling reaches every field and editor action without an inner pane/form scrollbar, while the master-detail arrangement remains non-modal

#### Scenario: Narrow modal form
- **WHEN** a user edits a record in a narrow-screen modal and expands long sections
- **THEN** one modal scroll region reaches every field and action while the background remains stationary

#### Scenario: Resize with a draft
- **WHEN** an open editor with entered values crosses the desktop/modal breakpoint or is zoomed
- **THEN** the draft is preserved, scrolling follows the active layout policy, and focus remains within the usable editor

### Requirement: Editor validation reveals and focuses invalid fields
Editors SHALL validate the complete draft, including collapsed sections. On validation failure with an identifiable field, the editor SHALL reveal its containing sections before focusing it and bring it into view. Labels, validation feedback, and focus indicators SHALL remain accessible; sticky headers or actions SHALL NOT obscure focused controls. Unmapped server errors SHALL remain visible without discarding the draft.

#### Scenario: Invalid field inside a collapsed section
- **WHEN** a user submits a draft containing an invalid number or date in a collapsed secondary section
- **THEN** save is blocked, the section opens, the invalid field receives visible focus with associated feedback, and all entered values remain intact

#### Scenario: Keyboard-only complete editing workflow
- **WHEN** a user navigates, expands sections, edits controls, reorders participants, and reaches Save or Cancel using only the keyboard on desktop or in a narrow modal
- **THEN** focus follows a logical order, focused controls are brought into view without being covered, and all editor actions remain operable

#### Scenario: Unmapped server failure
- **WHEN** a save returns a server error that cannot be associated with a specific field
- **THEN** an accessible error is visible in the editor and the complete draft remains available for correction or cancellation
