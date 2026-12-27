# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
