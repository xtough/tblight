# Spec Delta

## MODIFIED Requirements

### Requirement: Area and summit browsing view
The UI SHALL provide an area view listing climbing areas with region, summit count, and route
count. It SHALL filter by region and by text search, open an area's summit list, and open a
summit's detail with its routes. Ascent counts in the summit list and summit detail SHALL count
only the logbook owner's successful ascents.

#### Scenario: Filter areas by region and text
- **WHEN** a user selects a region and enters a search text in the area view
- **THEN** only areas of that region whose name contains the text (case-insensitive) are listed

#### Scenario: Drill down from area to summit detail
- **WHEN** a user selects an area and then a summit in its summit list
- **THEN** the summit detail shows the summit's name, area, region, height if known, note if present, and its routes with grade and ascent count

#### Scenario: No matching areas
- **WHEN** the region filter and search text match no area
- **THEN** the view shows an explicit empty-state message instead of an empty grid

#### Scenario: Summit ascent count ignores first-ascent records and attempts
- **WHEN** a route of a summit has one successful owner ascent, one owner attempt, and one historical first-ascent record without the owner
- **THEN** the route's ascent count in the summit detail is 1

### Requirement: Route browsing view
The UI SHALL provide a paginated route list with area, summit, route name, grade, character,
protection, and ascent count. It SHALL filter by area, minimum grade, maximum grade, and text
search, and open a route's detail. The ascent count SHALL count only the logbook owner's
successful ascents. The route detail SHALL list all ascents of the route and mark those that
are not the owner's.

#### Scenario: Filter routes by grade range
- **WHEN** a user selects a minimum and a maximum grade and applies the filter
- **THEN** only routes whose grade index lies within the selected range (inclusive) are listed and the total count reflects the filter

#### Scenario: Route detail content
- **WHEN** a user opens a route's detail
- **THEN** the detail shows grades (base, and onsight/redpoint if present), quality, character/protection/requirement/inclination tags, description, crux and tip if present, and the route's ascents with date, partners, and style

#### Scenario: Route detail keeps first-ascent records reachable
- **WHEN** a user opens the detail of a route that has a historical first-ascent record without the owner
- **THEN** that ascent is listed, visibly marked as not the owner's, and its detail can be opened

### Requirement: Ascent browsing view
The UI SHALL provide a paginated ascent list, newest first, with date, area, summit, route,
grade, style, and partners. It SHALL list only the logbook owner's ascents, including attempts,
and visibly mark the owner's attempts. It SHALL filter by person and by year, and open an
ascent's detail with its rope team. The person filter SHALL offer persons with their number of
successful ascents shared with the owner.

#### Scenario: Filter ascents by person and year
- **WHEN** a user selects a person and a year and applies the filter
- **THEN** only owner ascents in that year with that person in the rope team are listed

#### Scenario: Ascent detail shows rope team
- **WHEN** a user opens an ascent's detail
- **THEN** the detail shows date, route, summit, area, region, grade, note if present, and each rope-team member with role, style, and ascent grade

#### Scenario: First-ascent records are not listed
- **WHEN** the database contains an ascent whose rope team does not include the owner
- **THEN** the ascent list does not show it and the total count excludes it

#### Scenario: Owner attempts are listed and marked
- **WHEN** the owner's rope-team entry of an ascent is marked as an attempt
- **THEN** the ascent list shows the ascent with a visible attempt marker

### Requirement: Statistics view
The UI SHALL provide a statistics view with summary figures (ascents, distinct routes,
summits, areas, first and last ascent year) and charts for ascents per year, grade
distribution, top rope partners, and most visited areas. All figures and charts SHALL count
only the logbook owner's successful ascents. Top rope partners SHALL exclude the owner.

#### Scenario: Statistics render from current data
- **WHEN** a user opens the statistics view
- **THEN** the summary figures and all four charts reflect the data currently returned by the statistics API

#### Scenario: Historical records do not distort statistics
- **WHEN** the database contains an 1886 first-ascent record without the owner and the owner's earliest ascent is in 1993
- **THEN** the first ascent year shown is 1993 and the ascent count excludes the 1886 record

#### Scenario: Attempts are not counted
- **WHEN** the owner has 2987 ascents of which 218 are the owner's attempts
- **THEN** the statistics show 2769 ascents, and the attempts don't appear in the per-year, grade, partner, or area figures

#### Scenario: Owner is not their own partner
- **WHEN** a user opens the statistics view
- **THEN** the top rope partners chart does not contain the logbook owner
