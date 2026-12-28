# Spec Delta

## ADDED Requirements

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
