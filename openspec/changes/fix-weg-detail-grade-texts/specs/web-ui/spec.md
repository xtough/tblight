# Spec Delta

## ADDED Requirements

### Requirement: Route detail exposes resolved grade texts
The backend route detail endpoint (`GET /api/wege/{id}`) SHALL include the resolved human-readable
onsight (`GRAD_OU_TEXT`) and redpoint (`GRAD_RP_TEXT`) grade texts alongside the base grade text
(`GRAD_TEXT`), matching the grade texts returned by `GET /api/wege`. When a route has no onsight
or redpoint grade index, the corresponding text field SHALL be `null`.

#### Scenario: Route with onsight and redpoint grades
- **WHEN** a client requests `GET /api/wege/{id}` for a route whose `GRDX`, `GRDXOU`, and `GRDXRP` reference entries in `GRADE`
- **THEN** the response includes `GRAD_TEXT`, `GRAD_OU_TEXT`, and `GRAD_RP_TEXT` matching each grade's `GRDR` text

#### Scenario: Route without onsight or redpoint grades
- **WHEN** a client requests `GET /api/wege/{id}` for a route whose `GRDXOU` and `GRDXRP` are unset
- **THEN** the response includes `GRAD_OU_TEXT` and `GRAD_RP_TEXT` as `null`

#### Scenario: Created and updated route responses include resolved grade texts
- **WHEN** a client creates a route via `POST /api/wege` or updates a route via `PUT /api/wege/{id}` with `GRDXOU` and `GRDXRP` values
- **THEN** the returned route detail includes the corresponding `GRAD_OU_TEXT` and `GRAD_RP_TEXT` values
