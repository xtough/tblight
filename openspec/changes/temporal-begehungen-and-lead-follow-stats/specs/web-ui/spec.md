# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
