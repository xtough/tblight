# Proposal

## Why

Opening a route's detail panel never displays its onsight (`GRDXOU`) or redpoint (`GRDXRP`) grade, even though `WegDetailPanel` already renders them when `GRAD_OU_TEXT` and `GRAD_RP_TEXT` are present (GitHub issue #17). `GET /api/wege/{id}` only resolves the base grade text (`GRAD_TEXT`) and omits the onsight and redpoint grade texts, unlike `GET /api/wege` which resolves all three.

## What Changes

- Include resolved onsight (`GRAD_OU_TEXT`) and redpoint (`GRAD_RP_TEXT`) grade texts in the route detail response (`GET /api/wege/{id}`), returning `null` when the corresponding grade index is unset or has no matching `GRADE` entry.
- Because `POST /api/wege` and `PUT /api/wege/{id}` return the same route detail payload, newly created and updated routes also include `GRAD_OU_TEXT` and `GRAD_RP_TEXT`.
- Add backend API tests covering routes with onsight and redpoint grades set and routes without them.
- Remove the resolved #17 entry from the legacy quirks list in `.github/development-journal.md` and record the bug fix in `CHANGELOG.md`.
- No frontend changes are required: `WegDetailPanel` and its types/fixtures already support `GRAD_OU_TEXT` and `GRAD_RP_TEXT`.

## Capabilities

### New Capabilities

_(none)_

### Modified Capabilities

- `web-ui`: require the route detail endpoint to return resolved human-readable onsight and redpoint grade texts alongside the base grade text so the route detail view displays them when present.

## Impact

- `app.py`: `_fetch_weg_detail()` (used by `GET /api/wege/{id}`, `POST /api/wege`, and `PUT /api/wege/{id}`).
- `test_app_api.py`: backend tests verifying `GRAD_OU_TEXT` and `GRAD_RP_TEXT` on route detail responses (present and absent).
- `.github/development-journal.md` and `CHANGELOG.md`: remove #17 from the open legacy quirks list and add a `Fixed` entry.
- No database schema, migration, or frontend changes. `TB6.sqlite` remains the sole contract.
