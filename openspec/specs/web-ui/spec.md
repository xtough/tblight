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
The backend SHALL answer any `GET` request for a path outside `/api` that does not match a
static asset with the UI application shell, so client-side routes can be opened directly.

#### Scenario: Deep link opened in a new tab
- **WHEN** a user opens a UI route such as `/wege?gebiet=12&page=3` directly in a new browser tab
- **THEN** the backend responds with the UI application shell and the UI renders that route with the encoded state

#### Scenario: Unknown API path is not masked
- **WHEN** a client requests a path under `/api` that does not exist
- **THEN** the backend responds with HTTP 404 in the API's JSON error format, not with the UI application shell

#### Scenario: Missing static asset is not masked
- **WHEN** a client requests a non-existent file under the static asset path
- **THEN** the backend responds with HTTP 404 instead of the UI application shell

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
The UI SHALL encode the active view, its filter values, its pagination page, and the open
detail panel (if any) in the URL, so that reloading or sharing a URL restores the same screen.

#### Scenario: Reload restores filtered page
- **WHEN** a user filters the route list by area and grade range, moves to page 3, and reloads the browser
- **THEN** the same view shows the same filters, page 3, and the same results

#### Scenario: Detail panel is part of the URL
- **WHEN** a user opens the detail panel of a route and copies the URL into a new tab
- **THEN** the new tab shows the same view with the same route detail panel open

### Requirement: Browser history follows UI navigation
The UI SHALL create browser history entries for navigation between views, drill-down steps,
and opening a detail panel, so browser back and forward step through those states within the
application.

#### Scenario: Back closes a detail panel
- **WHEN** a user opens a detail panel and then uses the browser back action
- **THEN** the detail panel closes and the underlying view stays unchanged

#### Scenario: Back returns from a drill-down step
- **WHEN** a user opens an area's summit list from the area overview and then uses the browser back action
- **THEN** the area overview is shown again with its previous region filter and search text

### Requirement: Area and summit browsing view
The UI SHALL provide an area view listing climbing areas with region, summit count, and route
count. It SHALL filter by region and by area-name text search (with a search placeholder that
reflects area-only filtering in the active UI language), open an area's summit list, and open a
summit's detail with its routes. Ascent counts in the summit list and summit detail SHALL count
only the logbook owner's successful ascents.

#### Scenario: Filter areas by region and text
- **WHEN** a user selects a region and enters a search text in the area view
- **THEN** only areas of that region whose name contains the text (case-insensitive) are listed

#### Scenario: Area search placeholder matches area-only search in both languages
- **WHEN** a user opens the area view in German or English
- **THEN** the search field placeholder indicates area search only (`Gebiet…` in German, `Area…` in English) rather than promising summit search

#### Scenario: Drill down from area to summit detail
- **WHEN** a user selects an area and then a summit in its summit list
- **THEN** the summit detail shows the summit's name, area, region, height if known, note if present, and its routes with grade and ascent count

#### Scenario: No matching areas
- **WHEN** the region filter and search text match no area
- **THEN** the view shows an explicit empty-state message instead of an empty grid

#### Scenario: Summit ascent count ignores first-ascent records and attempts
- **WHEN** a route of a summit has one successful owner ascent, one owner attempt, and one historical first-ascent record without the owner
- **THEN** the route's ascent count in the summit detail is 1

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

### Requirement: Ascent browsing view
The UI SHALL provide a paginated ascent list, newest first, with date, area, summit, route,
grade, style, and partners. It SHALL list only the logbook owner's ascents, including attempts,
and visibly mark the owner's attempts. It SHALL filter by person and by year, and open an
ascent's detail with its rope team. The person filter SHALL offer persons with their number of
successful ascents shared with the owner.

#### Scenario: Filter ascents by person and year
- **WHEN** a user selects a person and a year and applies the filter
- **THEN** only owner ascents in that year with that person in the rope team are listed

#### Scenario: Ascent detail shows rope team
- **WHEN** a user opens an ascent's detail
- **THEN** the detail shows date, route, summit, area, region, grade, note if present, and each rope-team member with role, style, and ascent grade

#### Scenario: First-ascent records are not listed
- **WHEN** the database contains an ascent whose rope team does not include the owner
- **THEN** the ascent list does not show it and the total count excludes it

#### Scenario: Owner attempts are listed and marked
- **WHEN** the owner's rope-team entry of an ascent is marked as an attempt
- **THEN** the ascent list shows the ascent with a visible attempt marker

### Requirement: Statistics view
The UI SHALL provide a statistics view with summary figures (ascents, distinct routes,
summits, areas, first and last ascent year) and charts for ascents per year, grade
distribution, top rope partners, and most visited areas. All figures and charts SHALL count
only the logbook owner's successful ascents. Top rope partners SHALL exclude the owner.

#### Scenario: Statistics render from current data
- **WHEN** a user opens the statistics view
- **THEN** the summary figures and all four charts reflect the data currently returned by the statistics API

#### Scenario: Historical records do not distort statistics
- **WHEN** the database contains an 1886 first-ascent record without the owner and the owner's earliest ascent is in 1993
- **THEN** the first ascent year shown is 1993 and the ascent count excludes the 1886 record

#### Scenario: Attempts are not counted
- **WHEN** the owner has 2987 ascents of which 218 are the owner's attempts
- **THEN** the statistics show 2769 ascents, and the attempts don't appear in the per-year, grade, partner, or area figures

#### Scenario: Owner is not their own partner
- **WHEN** a user opens the statistics view
- **THEN** the top rope partners chart does not contain the logbook owner

### Requirement: UI works without internet access
The UI SHALL load all of its scripts, styles, and fonts from the backend, so it is fully
functional on a machine without internet access.

#### Scenario: Offline use
- **WHEN** the backend runs on a machine without internet connectivity and a user opens every view
- **THEN** all views, including charts, render without failed requests to external hosts

### Requirement: Loading and error states are visible
The UI SHALL show a loading indicator while view data is being fetched. It SHALL show a
visible error message, instead of a blank or stale view, when an API request fails.

#### Scenario: API request fails
- **WHEN** an API request for a view's data fails with a server error or network error
- **THEN** the view shows an error message and offers to retry the request
