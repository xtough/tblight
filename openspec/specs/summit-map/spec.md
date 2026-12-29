# summit-map Specification

## Purpose

Provides an interactive geographic map for visualizing climbed and unclimbed `GIPFEL` across countries, regions, areas, and summit groups, together with configurable basemaps, guidebook-format coordinate input, and click-to-place coordinate picking.

## Requirements

### Requirement: Summit map endpoint returns filtered geocoded summits and coverage summary
The backend SHALL provide `GET /api/gipfel/map` accepting the geographic hierarchy filters (`land_id`, `region_id`, `gebiet_id`, `gruppe_id`, `grdmin`, `grdmax`, `search`, `only_mine`) and returning all matching positioned summits with coordinates, hierarchy identifiers, summit type, route count, ascent count, and live climbing status in one response, alongside total and unpositioned summit counts and lightweight references to unpositioned summits in scope.

#### Scenario: Scoped area query returns positioned and unpositioned counts
- **WHEN** a client requests `GET /api/gipfel/map?gebiet_id=12` for an area with 10 summits where 8 have valid `GPS_B`/`GPS_L` and 2 have null coordinates
- **THEN** the response returns the 8 positioned summits with coordinates, reports `total=10`, `positioned=8`, and `unpositioned=2`, and includes the 2 unpositioned summit IDs and names

#### Scenario: Owner-only and route-content filters match hierarchy browsing semantics
- **WHEN** a client requests `GET /api/gipfel/map` with `only_mine=true`, a grade range, or a text search
- **THEN** only summits matching those route-content filters (including owner attempts when `only_mine=true`) are included in the returned items and counts

#### Scenario: Missing optional coordinate columns degrade cleanly
- **WHEN** `GET /api/gipfel/map` reads a minimal database whose `GIPFEL` table lacks `GPS_B` or `GPS_L`
- **THEN** the endpoint responds with HTTP 200, an empty positioned list, and accurate unpositioned summit references rather than failing with HTTP 500

### Requirement: Summit map markers reflect live climbing status
The backend and map UI SHALL derive each summit's climbing status live from `SEILSCHAFT` and `BEGART.V` for the active logbook owner (`NUTZER`), never reading legacy `COUNT_GIPFELBEST`: `led` (at least one successful owner lead), `follow` (successful owner ascent, never led), `attempt` (owner attempts only), or `unclimbed`. Without a resolved owner, summits SHALL classify as `climbed` (at least one ascent) or `unclimbed`. Each status SHALL render with a distinct color and legend entry.

#### Scenario: Four-state status classification for resolved logbook owner
- **WHEN** an area contains one summit led by the owner, one followed only, one attempted only, and one unclimbed
- **THEN** `GET /api/gipfel/map` classifies them as `led`, `follow`, `attempt`, and `unclimbed` respectively, and the map renders four visually distinct markers matching the visible legend

#### Scenario: Historical first ascents do not mark a summit as climbed by the owner
- **WHEN** a summit has only ascents whose rope team excludes the active logbook owner
- **THEN** its live status is `unclimbed` and its owner ascent count is `0`

#### Scenario: Owner-less database uses climbed versus unclimbed fallback
- **WHEN** no `NUTZER` record exists in the database
- **THEN** summits with at least one recorded ascent classify as `climbed` and summits without ascents classify as `unclimbed`

### Requirement: Summit map clusters dense markers and fits geographic scope
The map view SHALL automatically fit its viewport to the bounding box of positioned summits in the active filter scope (or center cleanly on a single selected summit), cluster overlapping markers at zoomed-out scales, expand clusters into individual clickable summit markers when zooming in, and display a `positioned / total` coverage indicator with direct access to unpositioned summits in scope.

#### Scenario: Switching geographic scope refits the map viewport
- **WHEN** a user filters `/wege?view=map` from a country to a specific `Region` or `Gebiet`
- **THEN** the map refits its viewport to the positioned summits of that scope and updates the coverage counter

#### Scenario: Clicking a summit marker opens its detail panel side-by-side
- **WHEN** a user clicks an individual summit marker on the map
- **THEN** the summit's detail panel opens without closing the map, the selected marker is visually highlighted, and the URL encodes `?sel=gipfel:<id>`

#### Scenario: Selecting an unpositioned summit from the coverage menu
- **WHEN** the active scope contains summits without coordinates and the user opens the unpositioned-summits control in the map bar
- **THEN** the user can select any unpositioned summit to open its detail pane and add its coordinates

### Requirement: Map defaults to a zero-config global basemap with configurable alternatives
The map SHALL render out of the box using a free, globally available basemap requiring no API key (OpenFreeMap) and SHALL provide a basemap switcher and settings dialog supporting additional free presets (BKG TopPlusOpen without an API key), an optional user-supplied Mapy.com `outdoor` API key, and a user-defined custom XYZ tile URL template with attribution. Every active basemap SHALL display its required attribution.

#### Scenario: First-time map open works with zero configuration
- **WHEN** a user opens `/wege?view=map` in a fresh browser with internet access
- **THEN** the OpenFreeMap basemap loads without requiring any API key or account and displays its attribution

#### Scenario: Switching to a zero-key alternative basemap
- **WHEN** a user selects the BKG TopPlusOpen preset in the map toolbar
- **THEN** the map switches to that basemap immediately and updates the attribution

#### Scenario: Configuring an optional user API key or custom tile URL
- **WHEN** a user enters their own Mapy.com API key or a valid `https://.../{z}/{x}/{y}...` custom tile URL in map settings and saves
- **THEN** that basemap option becomes active on the map and invalid URL templates (missing placeholders or unsupported schemes such as `javascript:`) are rejected with a visible validation error

### Requirement: Basemap preferences and API keys stay local to the browser
Selected basemap presets, custom tile URL templates, and optional user-supplied API keys SHALL be persisted exclusively in browser-local storage and SHALL NOT be written to `TB6.sqlite`, sent to the backend API, or included in database backups or catalog exports.

#### Scenario: Saving a Mapy.com API key does not touch the database
- **WHEN** a user saves a Mapy.com API key in map settings and reloads the browser
- **THEN** the browser restores the key and selected basemap for map tile requests, while zero backend write requests occur and `TB6.sqlite` remains unchanged

### Requirement: Summit coordinate editor parses DD, DDM, and DMS guidebook formats
The summit edit form SHALL accept WGS84 latitude/longitude pairs entered in Decimal Degrees (`DD`), Degrees Decimal Minutes (`DDM`), or Degrees Minutes Seconds (`DMS`), supporting hemisphere prefixes or suffixes (`N`, `S`, `E`, `W`, and German `O`), dot or comma decimals, and clearing to null. Valid input SHALL display a live normalized WGS84 decimal-degree preview before save, and invalid or out-of-range input SHALL block save with a clear validation message.

#### Scenario: Parse DD, DDM, and DMS inputs into identical WGS84 decimal degrees
- **WHEN** a user enters `50.91639, 14.22167`, `50° 54.9834' N, 14° 13.3002' O`, or `50° 54' 59" N 14° 13' 18" E` in the summit coordinate field
- **THEN** the editor previews the normalized WGS84 decimal-degree pair and saves the decimal values to `GPS_B` and `GPS_L`

#### Scenario: Reject out-of-range or malformed coordinate strings
- **WHEN** a user enters latitude `95.0`, minutes `65`, or unparseable text in the summit coordinate field
- **THEN** the editor displays a localized validation error and prevents submission until corrected or cleared

#### Scenario: Preserve existing valid zero coordinates and support explicit clearing
- **WHEN** a summit has stored coordinate `0` or the user clears the coordinate field to empty
- **THEN** an untouched `0` coordinate remains valid and displayed, while clearing submits `null` for `GPS_B` and `GPS_L`

### Requirement: Users can pick summit coordinates directly on a map
The summit edit form SHALL provide a *"Pick on map"* action. When editing while `/wege?view=map` is active, pick mode SHALL let the user click on the main map (or drag the draft pin) to populate the coordinate draft without discarding other unsaved form fields. When editing from `Tree` or `List` mode, pick mode SHALL open an on-demand map-picker dialog initialized to the summit's existing coordinates or, when unset, the bounding box of geocoded sibling summits in the same `Gebiet` or `Region`.

#### Scenario: Click-to-place while in Map mode updates the active edit draft
- **WHEN** a user edits a summit beside `/wege?view=map`, activates *"Pick on map"*, and clicks a point on the map
- **THEN** the draft pin moves to the clicked location, the summit form's coordinate input and preview update to those WGS84 coordinates, unsaved edits to other fields remain intact, and nothing is persisted until the user clicks Save

#### Scenario: Click-to-place from Tree or List mode opens a scoped map picker
- **WHEN** a user edits an unpositioned summit in `Tree` mode and clicks *"Pick on map"*
- **THEN** a map-picker dialog opens centered on the bounding box of positioned sibling summits in the summit's area or region, and confirming a clicked position fills the editor's coordinate fields without leaving `Tree` mode

#### Scenario: Cancelling coordinate picking leaves draft coordinates unchanged
- **WHEN** a user cancels map picking without confirming
- **THEN** the summit edit form retains its previous coordinate values and performs no API write

### Requirement: Summit map view degrades cleanly when offline and supports localization
All map controls, legend labels, coverage counters, basemap settings, coordinate validation messages, and picker actions SHALL be localized in German and English while database entity names remain unchanged. When map tiles cannot be reached (such as offline operation or tile-server failure), the map view SHALL display a visible recoverable notice without crashing or preventing summit selection, detail viewing, or manual coordinate entry.

#### Scenario: Offline tile load failure stays usable
- **WHEN** the user opens `/wege?view=map` without internet connectivity and tile requests fail
- **THEN** the view displays a localized offline/tile-error notice while summit list/detail navigation and manual DD/DDM/DMS coordinate entry remain functional

#### Scenario: Switching UI language updates map chrome immediately
- **WHEN** the user switches between German and English while viewing the map or coordinate picker
- **THEN** toolbar labels, legend entries, settings labels, and validation messages update immediately while the map viewport, active filters, and selection stay intact
