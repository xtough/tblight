## ADDED Requirements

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
