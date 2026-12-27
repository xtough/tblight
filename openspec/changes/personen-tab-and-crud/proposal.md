# Proposal

## Why

Tourenbuch light currently exposes `PERSONEN` only as a read-only dropdown filter inside `/begehungen`, with no way to browse climbing partners, inspect shared ascents, or create, edit, and delete person records. Implementing issue `#33` now delivers the dedicated `Personen` view from Tourenbuch VI/VII and establishes the prerequisite `PERSONEN` write API needed before Hierarchy & Ascent CRUD (`#23`) and the frequency/recency-ranked partner picker (`#3`) can create new climbing partners — especially on freshly bootstrapped SQLite databases (`#41`).

## What Changes

- **Backend `PERSONEN` Read API (`app.py`, `api_models.py`)**:
  - Enrich `GET /api/personen` (preserving full backward compatibility for existing callers and `N_BEGEHUNGEN`) with `LAST_DATUM` (most recent shared successful ascent date), `IS_OWNER`, `IS_SEILPARTNER`, and `IS_NUTZER` flags.
  - Add `GET /api/personen/{person_id}` returning full person metadata (`NAME`, `VORNAME`, `SPITZNAME`, `GEB`, `GEST`, `NOTIZ`, `PRIOR`, `IS_OWNER`, `IS_NUTZER`), shared climbing summary statistics relative to the active logbook owner (`N_BEGEHUNGEN`, `N_LEAD`, `N_FOLLOW`, `N_ATTEMPTS`, `ERSTE`, `LETZTE`, `MAX_GRDX`, `MAX_GRAD_TEXT`, top `GEBIETE`), and a chronological list of shared ascents (returning HTTP 200 with `{}` when the person does not exist, matching existing detail endpoints).
- **Backend `PERSONEN` Write API (`app.py`, `api_models.py`)**:
  - Add `POST /api/personen`, `PUT /api/personen/{person_id}`, and `DELETE /api/personen/{person_id}` guarded by SQLite `PERSONEN` schema-integrity checks.
  - Validate that at least one of `NAME` or `VORNAME` is non-empty, validate optional `GEB` / `GEST` dates as `YYYY-MM-DD`, and normalize empty optional text fields to `NULL`.
  - Enforce safe two-step deletion: unconditionally refuse deleting any person linked to `NUTZER` (HTTP `409`, non-cascadable even with `force=true`), and for persons referenced by `SEILSCHAFT`, return HTTP `409` with structured dependent counts unless `force=true` is supplied (in which case only that person's `SEILSCHAFT` entries are removed atomically, preserving the `BEGEHUNGEN` records for remaining rope-team members).
- **Frontend `Personen` Tab & Master-Detail View (`frontend/src/`)**:
  - Add a top-level **Personen** / **Persons** navigation tab (`/personen`) in `Layout.tsx` and `router.tsx` with German and English localization (`de.ts`, `en.ts`).
  - Provide a responsive split master-detail view (`PersonenView.tsx`, `PersonDetailPanel.tsx`) with URL-addressable search (`?q=`), *"Nur meine Seilpartner"* / *"Only my rope partners"* toggle (`?partners=1`, defaulting to all persons so newly created persons with zero ascents stay visible immediately), sort mode (`?sort=name|count|recent`, defaulting to alphabetical `NAME, VORNAME` like TB6), selected person (`?person=<id>`), and optional open ascent detail (`?beg=<id>`).
  - Support in-place **`+ Person`** creation, inline metadata editing (`VORNAME`, `NAME`, `SPITZNAME`, `GEB`, `GEST`, `NOTIZ`, `PRIOR`), and two-step confirmed deletion directly in the detail pane, invalidating cached person/owner/ascent/statistics queries on mutation.
  - Display shared climbing summary statistics and clickable shared ascents (opening `BegehungDetailPanel` or navigating to the route in `/wege`).

## Capabilities

### New Capabilities
<!-- None: all new behaviors extend established capabilities in openspec/specs/. -->

### Modified Capabilities
- `write-api`: Add `POST /api/personen`, `PUT /api/personen/{person_id}`, and `DELETE /api/personen/{person_id}` with schema-integrity verification, payload validation, `NUTZER` deletion protection, and two-step `SEILSCHAFT` dependency handling.
- `web-ui`: Add the `/personen` navigation tab, backend `GET /api/personen/{person_id}` and enriched `GET /api/personen` read contract, URL-addressable search/Seilpartner/sort/selection state, shared-ascent summary & list, and in-place `PERSONEN` CRUD UI.
- `api-contract`: Include `/api/personen/{person_id}` in the missing-detail `{}` contract alongside the other detail `GET` endpoints (with all new endpoints publishing explicit Pydantic response schemas).

## Impact

- **Backend**: `app.py`, `api_models.py`, `test_app_api.py` (new read/write endpoints, Pydantic request/response models, integrity helper, comprehensive unit tests including minimal-schema compatibility).
- **Frontend**: `frontend/src/router.tsx`, `frontend/src/components/Layout.tsx`, `frontend/src/domain/search.ts`, `frontend/src/api/endpoints.ts`, `frontend/src/api/queries.ts`, `frontend/src/api/types.ts`, `frontend/src/i18n/de.ts`, `frontend/src/i18n/en.ts`, new `frontend/src/views/PersonenView.tsx` + `PersonDetailPanel.tsx` + CSS modules + unit tests.
- **API Contract**: Re-exported OpenAPI schema (`export_openapi.py`) and regenerated frontend types (`openapi-typekit`), verified by frontend `typecheck`, `lint`, `test`, and `build`.
- **Unblocks**: Issue `#23` (Hierarchy & Ascent CRUD) and Issue `#3` (Frequency/recency-ranked partner picker).
- **No migration pipeline changes**: Strictly operates against `TB6.sqlite`; `migrate_to_sqlite.py` and `schema/schema.sql` remain untouched.
