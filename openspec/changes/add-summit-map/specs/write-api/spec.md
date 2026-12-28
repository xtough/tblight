# Spec Delta

## ADDED Requirements

### Requirement: Summit writes validate WGS84 coordinate bounds
When `POST /api/gipfel` or `PUT /api/gipfel/{gipfel_id}` supplies a non-null `GPS_B` or `GPS_L` value, the backend SHALL validate that it is a finite number within WGS84 bounds (`-90 <= GPS_B <= 90`, `-180 <= GPS_L <= 180`), returning HTTP 422 without modifying stored data when out of range or non-finite. Numeric `0`, explicit `null` clearing, and untouched omitted coordinates on updates SHALL remain valid.

#### Scenario: Reject out-of-range latitude or longitude on summit write
- **WHEN** a client sends `POST /api/gipfel` or `PUT /api/gipfel/{id}` with `GPS_B: 91.5` or `GPS_L: -181.0`
- **THEN** the backend responds with HTTP 422 and leaves the database unchanged

#### Scenario: Accept valid decimal coordinates, numeric zero, and explicit null clear
- **WHEN** a client sends `PUT /api/gipfel/{id}` with `GPS_B: 50.91639, GPS_L: 14.22167`, with `GPS_B: 0, GPS_L: 0`, or with `GPS_B: null, GPS_L: null`
- **THEN** the backend persists those values and returns the updated summit detail with HTTP 200

#### Scenario: Unrelated summit edit preserves omitted coordinates
- **WHEN** a client updates only a summit's name or note without supplying `GPS_B` or `GPS_L`
- **THEN** existing stored coordinates remain untouched
