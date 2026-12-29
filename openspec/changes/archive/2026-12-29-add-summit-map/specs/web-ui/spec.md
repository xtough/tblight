# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: Geographic detail panes offer direct map shortcuts
The detail panes for `Land`, `Region`, `Gebiet`, `Gipfelgruppe`, and `Gipfel` SHALL provide a localized *"Show on map"* action that switches `/wege` to `?view=map` scoped to that node (and selecting that summit when invoked from a `Gipfel` detail pane), preserving compatible filters and creating a browser history entry.

#### Scenario: Jump from an area detail pane to the map
- **WHEN** a user views a `Gebiet` detail pane in `Tree` mode and clicks *"Show on map"*
- **THEN** `/wege` switches to `?view=map` filtered to that `Gebiet`, fits the map to its positioned summits, and browser Back returns to the prior view

#### Scenario: Jump from a positioned summit detail pane to the map
- **WHEN** a user views a `Gipfel` detail pane with coordinates and clicks *"Show on map"*
- **THEN** `/wege` switches to `?view=map` scoped to that summit's area with that summit selected and centered on the map
