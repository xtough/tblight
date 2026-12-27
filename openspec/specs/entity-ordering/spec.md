# entity-ordering Specification

## Purpose

Defines persistent ordering of geographic siblings, ascents within a climbing day, and rope-team members using existing database positions, with deterministic reads and safe reordering independent of browsing filters.

## Requirements

### Requirement: Stored positions determine default entity order
The system SHALL order positioned siblings by `POSNR` ascending, nulls last, then `ID`. Geographic order SHALL be parent-scoped; flat routes SHALL follow hierarchy order. Countries and summit groups SHALL remain name-ordered with ID tie-breaking. Missing position columns SHALL retain supported legacy read ordering without schema changes.

#### Scenario: Stored order differs from alphabetical order
- **WHEN** regions, areas, summits, or routes have positions inconsistent with their names or grades
- **THEN** their tree branches, parent detail children, and flat route results use stored order within each parent

#### Scenario: Mixed groups and summits have separate ordering scopes
- **WHEN** an area contains summit groups and ungrouped summits
- **THEN** groups remain alphabetical before the ungrouped summits, which use their own positioned order; each group's summits are ordered within that group

#### Scenario: Ascent and participant order is consistent across entry points
- **WHEN** a date contains ascents across several routes and an ascent contains several participants
- **THEN** day ascents use day-scoped positions and participants use ascent-scoped positions; route ascent lists remain date-descending and use day order within each date

#### Scenario: Tied null or unavailable positions
- **WHEN** positions are duplicated, null, or unavailable in a supported minimal database
- **THEN** reads are deterministic, null positions follow positioned rows, and absent columns do not fail supported reads

### Requirement: Newly placed records append to their ordering scope
Creation or a change of ordering scope SHALL place a positioned record after every existing sibling, including null-position siblings. An ordinary edit SHALL preserve its position. Appending SHALL include siblings hidden by filters and SHALL be atomic with the write. Client-supplied creation positions SHALL NOT bypass append-last placement.

#### Scenario: Create or re-parent a geographic item
- **WHEN** a region, area, summit, or route is created or moved to another parent
- **THEN** it appears last in its destination scope without changing the relative order of existing siblings

#### Scenario: Create an ascent or change its date
- **WHEN** an ascent is created on a date or its date changes
- **THEN** it appends to all ascents of the destination date, including other routes and non-owner ascents

#### Scenario: Null positions do not prevent append-last
- **WHEN** the destination includes siblings with null positions
- **THEN** append preserves existing effective order and assigns positions sufficient to place the new record after those siblings

#### Scenario: Edit without moving
- **WHEN** a record's metadata changes without changing its parent, summit-group membership, or ascent date
- **THEN** the record retains its order unless a separate explicit reorder is requested

### Requirement: Reorder operations validate scope and persist atomically
The API SHALL accept a single moved record, a before/after anchor, and an explicit ordering scope for regions, areas, summits, routes, day ascents, and participants. It SHALL validate both records against that scope and persist the resulting order atomically. Reordering SHALL NOT change parentage, dates, participant metadata, or rows outside that scope.

#### Scenario: Reorder within a geographic parent
- **WHEN** a client moves a route before another route belonging to the same summit
- **THEN** HTTP 200 returns the committed scope order and subsequent reads preserve it after reload

#### Scenario: Hidden siblings remain in canonical order
- **WHEN** a user moves a visible record after a visible anchor while other siblings are filtered out or on another page
- **THEN** the move applies to the complete stored scope without dropping hidden rows or changing their relative order

#### Scenario: Reorder ascents or persisted participants
- **WHEN** a client moves an ascent relative to another ascent on the same date, or a participant relative to another participant of the same ascent
- **THEN** only that day's ascent positions or that ascent's participant positions change, with IDs and metadata preserved

#### Scenario: Invalid or missing reorder targets
- **WHEN** either record is missing, records belong to different scopes, the move anchors to itself, or the requested entity has no position column
- **THEN** missing records yield HTTP 404, invalid operations yield HTTP 422, unavailable write schema yields HTTP 503, and no rows change

#### Scenario: Failed persistence rolls back
- **WHEN** an error occurs while storing a reordered scope
- **THEN** all position updates roll back and the prior order remains intact

### Requirement: Reordering keeps personal history live
Ascent reordering SHALL be reflected in live personal running counters and summit discovery ordinals computed from date/day order. It SHALL NOT change ascent totals, historical numbering, roles, or stored legacy counters.

#### Scenario: Same-day owner ascents exchange order
- **WHEN** two successful owner ascents are reordered within their date
- **THEN** refreshed detail counters follow the new order, while aggregate ascent totals remain unchanged
