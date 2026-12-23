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
count. It SHALL filter by region and by text search, open an area's summit list, and open a
summit's detail with its routes.

#### Scenario: Filter areas by region and text
- **WHEN** a user selects a region and enters a search text in the area view
- **THEN** only areas of that region whose name contains the text (case-insensitive) are listed

#### Scenario: Drill down from area to summit detail
- **WHEN** a user selects an area and then a summit in its summit list
- **THEN** the summit detail shows the summit's name, area, region, height if known, note if present, and its routes with grade and ascent count

#### Scenario: No matching areas
- **WHEN** the region filter and search text match no area
- **THEN** the view shows an explicit empty-state message instead of an empty grid

### Requirement: Route browsing view
The UI SHALL provide a paginated route list with area, summit, route name, grade, character,
protection, and ascent count. It SHALL filter by area, minimum grade, maximum grade, and text
search, and open a route's detail.

#### Scenario: Filter routes by grade range
- **WHEN** a user selects a minimum and a maximum grade and applies the filter
- **THEN** only routes whose grade index lies within the selected range (inclusive) are listed and the total count reflects the filter

#### Scenario: Route detail content
- **WHEN** a user opens a route's detail
- **THEN** the detail shows grades (base, and onsight/redpoint if present), quality, character/protection/requirement/inclination tags, description, crux and tip if present, and the route's ascents with date, partners, and style

### Requirement: Ascent browsing view
The UI SHALL provide a paginated ascent list, newest first, with date, area, summit, route,
grade, style, and partners. It SHALL filter by person and by year, and open an ascent's
detail with its rope team.

#### Scenario: Filter ascents by person and year
- **WHEN** a user selects a person and a year and applies the filter
- **THEN** only ascents in that year with that person in the rope team are listed

#### Scenario: Ascent detail shows rope team
- **WHEN** a user opens an ascent's detail
- **THEN** the detail shows date, route, summit, area, region, grade, note if present, and each rope-team member with role, style, and ascent grade

### Requirement: Statistics view
The UI SHALL provide a statistics view with summary figures (ascents, distinct routes,
summits, areas, first and last ascent year) and charts for ascents per year, grade
distribution, top rope partners, and most visited areas.

#### Scenario: Statistics render from current data
- **WHEN** a user opens the statistics view
- **THEN** the summary figures and all four charts reflect the data currently returned by the statistics API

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
