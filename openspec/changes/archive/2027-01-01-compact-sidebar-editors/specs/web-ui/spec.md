# Spec Delta

## ADDED Requirements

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
