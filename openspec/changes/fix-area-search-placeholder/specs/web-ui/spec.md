# Spec Delta

## MODIFIED Requirements

### Requirement: Area and summit browsing view
The UI SHALL provide an area view listing climbing areas with region, summit count, and route
count. It SHALL filter by region and by area-name text search (with a search placeholder that
reflects area-only filtering in the active UI language), open an area's summit list, and open a
summit's detail with its routes. Ascent counts in the summit list and summit detail SHALL count
only the logbook owner's successful ascents.

#### Scenario: Filter areas by region and text
- **WHEN** a user selects a region and enters a search text in the area view
- **THEN** only areas of that region whose name contains the text (case-insensitive) are listed

#### Scenario: Area search placeholder matches area-only search in both languages
- **WHEN** a user opens the area view in German or English
- **THEN** the search field placeholder indicates area search only (`Gebiet…` in German, `Area…` in English) rather than promising summit search

#### Scenario: Drill down from area to summit detail
- **WHEN** a user selects an area and then a summit in its summit list
- **THEN** the summit detail shows the summit's name, area, region, height if known, note if present, and its routes with grade and ascent count

#### Scenario: No matching areas
- **WHEN** the region filter and search text match no area
- **THEN** the view shows an explicit empty-state message instead of an empty grid

#### Scenario: Summit ascent count ignores first-ascent records and attempts
- **WHEN** a route of a summit has one successful owner ascent, one owner attempt, and one historical first-ascent record without the owner
- **THEN** the route's ascent count in the summit detail is 1
