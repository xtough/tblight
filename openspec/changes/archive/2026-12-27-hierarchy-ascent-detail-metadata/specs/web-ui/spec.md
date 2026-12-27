# Spec Delta

## ADDED Requirements

### Requirement: Upper hierarchy details expose ratings and notable flags
Region, area, and summit-group detail APIs and panes SHALL expose region `B`, area `Q` and `B`, and group `QGR`, `KINDFGR`, and `B`. Ratings SHALL use the existing quality scale, preserving `0` as valid, with child-friendliness hints from `Q.K_HINT`. Raw ratings SHALL accompany resolved hints. Only populated ratings and flags equal to `'T'` SHALL be displayed.

#### Scenario: Region and area metadata
- **WHEN** a user selects a notable region and an area with `Q = 0` and `B = 'T'`
- **THEN** their detail APIs return the stored flags and area rating, the panes show notable badges, and the area's quality is displayed as `~` rather than hidden

#### Scenario: Group quality and child-friendliness
- **WHEN** a user opens a group with `QGR = 2` and `KINDFGR = 0`
- **THEN** the API returns both raw ratings and the resolved child-friendliness hint, and the pane shows `★★` quality and the valid child-friendliness rating with its hint

### Requirement: Summit details display populated descriptive metadata
`GET /api/gipfel/{id}` and summit detail SHALL expose and display alternate name, resolved summit type, quality (`QG`), child-friendliness (`KINDF` with `Q.K_HINT`), GPS coordinates, and active notable/marked/private flags. Raw IDs, ratings, and flags SHALL remain available alongside resolved labels. Empty metadata SHALL be hidden; numeric zero SHALL NOT be mistaken for an empty rating or coordinate.

#### Scenario: Fully populated summit
- **WHEN** a summit has an alternate name, a type resolving to `Massiv`, `QG = 3`, `KINDF = 1`, coordinates, and `B`, `X`, and `PRIVAT` equal to `'T'`
- **THEN** the detail API exposes those values and the pane displays the alternate name, type, `★★★` quality, child-friendliness with its hint, coordinates, and the three flags without removing its routes or note

#### Scenario: Empty metadata and zero coordinates
- **WHEN** a summit has `QG = 0`, `GPS_B = 0`, and no alternate name, child-friendliness, or active flags
- **THEN** the pane displays `~` quality and the available zero coordinate but no empty metadata rows or inactive flag badges

### Requirement: Summit closure details display recurring seasonal bounds
Summit detail SHALL expose raw `STATUS`, `SPERRDATAB`, and `SPERRDATBIS`, resolve nonzero closure status, and display valid recurring day/month bounds without inventing a year. Bounds SHALL use one-based non-leap-year day numbers; `0`, missing values, and values outside `1..365` SHALL have no formatted date. A positive status SHALL remain visible without dates, including when its lookup is unavailable.

#### Scenario: Seasonal closure
- **WHEN** a summit has `STATUS = 2`, `SPERRDATAB = 46`, and `SPERRDATBIS = 150`
- **THEN** its detail shows `zeitweilig` and the recurring interval 15 February through 30 May, formatted for the UI language without a calendar year

#### Scenario: Interval crosses year-end
- **WHEN** a summit has a positive closure status and seasonal bounds `46` and `45`
- **THEN** the pane displays 15 February through 14 February as a recurring interval crossing year-end rather than rejecting it or swapping its bounds

#### Scenario: Missing or invalid bounds
- **WHEN** a summit has positive closure status, one valid bound, and another bound of `0` or `366`
- **THEN** the raw values remain in the API, only the valid bound is formatted with an explicit from/to label, and the closure warning remains visible

#### Scenario: No closure
- **WHEN** a summit's status is `0` or missing
- **THEN** no closure warning or seasonal closure section is displayed

### Requirement: Ascent detail displays historical numbering and uncertain dates
`GET /api/begehungen/{id}` SHALL expose `GEZ`, `DU`, and `DU_TEXT`. Ascent detail SHALL display positive `GEZ` as historical route ascent numbering, distinct from personal counters. When `DU = 'T'`, nonempty `DU_TEXT` SHALL be the displayed historical date; otherwise detail SHALL retain `DATUM` and indicate uncertainty. Exact dates SHALL retain their existing display, and fuzzy-date editing SHALL NOT be added.

#### Scenario: Historical route ascent numbering
- **WHEN** an ascent has `GEZ = 17`
- **THEN** detail displays historical route ascent number 17, and `GEZ = 0` or a missing value displays no such number

#### Scenario: Uncertain historical date with text
- **WHEN** an ascent has `DU = 'T'` and `DU_TEXT = 'Sommer 1917'`
- **THEN** its detail title displays `Sommer 1917` as stored rather than presenting `DATUM` as an exact date

#### Scenario: Uncertain date without text
- **WHEN** an ascent has `DU = 'T'` and empty `DU_TEXT`
- **THEN** detail retains the available `DATUM` or existing missing-date fallback and visibly marks the date as uncertain

### Requirement: Ascent detail displays participant notes
Ascent detail SHALL display each rope-team member's nonempty `SEILSCHAFT.NOTIZ` without replacing role, style, or grade information. If no member has a note, no empty note column or section SHALL be shown. Participant notes SHALL remain database content shown unchanged in both UI languages.

#### Scenario: Mixed participant notes
- **WHEN** an ascent's rope team includes one member with a note and another without one
- **THEN** detail displays the note on the correct member's row and preserves both members' existing information and ordering

### Requirement: Ascent rows display original route grades
Flat ascent and temporal day APIs SHALL include `WEGE.GRDO` on their items. Their rows SHALL append a nonempty original grade in brackets beside the Saxon grade only when it differs from that grade; with no Saxon grade, the original grade SHALL still be visible. Existing grade semantics, row ordering, filters, counts, and navigation SHALL remain unchanged.

#### Scenario: Different original grade in both views
- **WHEN** a route has Saxon grade `IV` and original grade `4-`
- **THEN** its ascent rows in flat list and day detail display `IV [4-]`

#### Scenario: Duplicate, missing, or standalone original grade
- **WHEN** ascent rows have matching Saxon/original grades, empty original grade, or only original grade `6a`
- **THEN** matching grades are not duplicated, empty originals add no brackets, and the standalone original grade remains visible

### Requirement: Ascent details expose live personal running counters
Ascent detail SHALL expose `OWNER_BEG_NR` and `OWNER_VORSTIEG_NR` for dated successful owner ascents: successful ascent count and successful lead count through the selected ascent. Counters SHALL be global, independent of browsing filters, use date then day order (`POSNR`, nulls last, then ID), and count each ascent once. Attempts, non-owner ascents, undated ascents, and unresolved owners SHALL have null counters. Detail SHALL show available counters subtly.

#### Scenario: Personal counters distinguish successful leads and follows
- **WHEN** the owner's dated history contains a lead, an attempt, and a follow in that order
- **THEN** the lead returns counters `1` and `1`, the attempt returns null counters, and the follow returns counters `2` and `1`

#### Scenario: Deterministic day order and duplicate rope-team entries
- **WHEN** same-day successful owner ascents have tied or missing `POSNR` and duplicate owner rope-team entries
- **THEN** counters use non-null `POSNR` first with ID tie-breaking and missing `POSNR` last, and each ascent contributes once

#### Scenario: Owner counters do not inherit unscoped fallback
- **WHEN** the selected ascent is historical/non-owner or undated, or the database has no resolvable owner
- **THEN** its counters are null and no personal counter badges are displayed, while existing unscoped browsing behavior remains intact

#### Scenario: Counters update after history changes
- **WHEN** an earlier successful owner ascent or its owner role changes and detail is fetched again
- **THEN** counters reflect the current history rather than a stored legacy count or a view-filtered count

### Requirement: Summit details expose live personal summit progress
Summit detail SHALL expose `OWNER_GIPFEL_NR`, the summit's ordinal among distinct summits first successfully climbed by the owner, and `OWNER_N_BEGEHUNGEN`, its successful owner ascent count. Ordinals SHALL use the first dated success in date/day order with ID tie-breaking. Attempts and other climbers SHALL NOT contribute. Unresolved owners SHALL yield null values; never-successfully-climbed summits SHALL yield null ordinal and zero count. Detail SHALL show only positive progress.

#### Scenario: Repeat climbs do not change discovery ordinal
- **WHEN** the owner successfully climbs summit A, summit B, and summit A again
- **THEN** A has ordinal `1` and count `2`, B has ordinal `2` and count `1`, and the summit panes display those values

#### Scenario: Attempt-only, ownerless, or undated summit history
- **WHEN** a summit has only owner attempts, no resolved owner, or successful owner ascents without a usable date
- **THEN** attempt-only history yields null ordinal and zero count, ownerless history yields null progress, and undated successes count without receiving a discovery ordinal unless a dated success exists

### Requirement: Read metadata extensions preserve compatibility and localization
Metadata additions SHALL preserve existing detail fields, ancestor IDs, children, filters, and navigation. Missing optional columns or lookups SHALL yield null metadata, not failed reads. Existing missing detail IDs SHALL still return HTTP 200 `{}`. New UI labels and formatted dates/counts SHALL follow German/English selection while stored names, notes, and lookup text remain unchanged. Reading metadata SHALL NOT modify the database.

#### Scenario: Minimal database and missing detail
- **WHEN** detail and ascent list/day APIs read a minimal database lacking the newly surfaced optional columns or lookups, or request a nonexistent detail ID
- **THEN** supported reads still succeed with null optional metadata, and nonexistent detail IDs still return HTTP 200 `{}`

#### Scenario: Switching language preserves content and context
- **WHEN** a user switches between German and English with a populated detail open
- **THEN** new labels, dates, and counters follow the language, stored text remains unchanged, and selection, URL, filters, and navigation context are preserved
