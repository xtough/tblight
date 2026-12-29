# Proposal

## Why

When Tourenbuch light starts on a freshly initialized canonical database (such as the first double-click launch of `tblight.cmd` in the prebuilt Windows 11 release, or `py init_db.py` without `--owner-*` flags), both `PERSONEN` and `NUTZER` start empty and `GET /api/owner` returns `{"owner": null}`. Users can add themselves on the Persons (`/personen`) tab, but currently have no API or web UI way to link a person to `NUTZER`, leaving owner-scoped features (*"Only my ascents"*, lead/follow breakdown, summit discovery ordinals, partner statistics, day-note creation, and ascent owner prefill) unavailable without dropping to the CLI. This resolves issue #79 while keeping `GET /api/owner` read-only and preparing the `/api/nutzer` resource for future multi-user evolution (#34).

## What Changes

- **Backend Write API (`app.py`, `api_models.py`)**:
  - Add `POST /api/nutzer` accepting `{"PERSON": <person_id>}` and returning HTTP `201` with a typed `Nutzer` record (`ID`, `PERSON`, `NAME`, `VORNAME`, `SPITZNAME`, `IS_OWNER`).
  - Keep `GET /api/owner` unchanged and read-only.
  - Guard `POST /api/nutzer` with `NUTZER`/`PERSONEN` schema integrity checks (`503`), single-owner conflict refusal when any `NUTZER` row already exists (`409`), and person existence validation (`404`), populating `AVATAR = 'F'` when the `AVATAR` column is present.
- **OpenAPI Contract**:
  - Publish explicit typed OpenAPI request/response schemas for `POST /api/nutzer` via `api_models.py` and verify the frontend API client against offline-generated TypeScript types.
- **Web UI (`Layout`, `PersonenView`, `PersonDetailPanel`, `DatenbankView`, i18n DE/EN)**:
  - Add a compact, non-blocking, session-dismissible notice in `Layout` when `GET /api/owner` resolves to `null` (suppressed on `/personen` and while loading/errored) linking directly to `/personen`.
  - Add an inline owner-setup notice on `/personen` when no owner exists, a **"Set as logbook owner"** action in `PersonDetailPanel` to promote an existing person via `POST /api/nutzer`, and a **"Set as logbook owner"** checkbox in `PersonCreatePanel` (checked by default when `PERSONEN` is empty, unchecked otherwise) that chains `POST /api/personen` followed by `POST /api/nutzer`.
  - Display the active logbook owner (or an unset notice with a link to `/personen`) in the `/datenbank` Status card.
  - Invalidate all logbook queries (`invalidateLogbook`) when a `NUTZER` record is created so owner-scoped views refresh immediately without a reload.
- **Documentation (`README.md`)**:
  - Document the first-run logbook owner setup flow in the Web UI (alongside the existing CLI `--owner-*` option) and the `POST /api/nutzer` endpoint.

## Capabilities

### New Capabilities

### Modified Capabilities
- `write-api`: Add `POST /api/nutzer` to create the initial `NUTZER` record referencing an existing `PERSONEN` row while enforcing schema integrity (`503`), single-owner conflict protection (`409`), and person existence (`404`).
- `api-contract`: Declare explicit typed OpenAPI request and response schemas for `POST /api/nutzer` and verify frontend mutations against the generated contract.
- `web-ui`: Provide initial logbook owner setup in `/personen` (promote existing person, create-and-promote checkbox, inline notice), first-run discoverability via a dismissible `Layout` notice (suppressed on `/personen`), and an owner row in `/datenbank` Status card, localized in DE and EN.

## Impact

- **Backend**: `app.py`, `api_models.py`, `test_app_api.py`.
- **Frontend**: `frontend/src/api/types.ts`, `frontend/src/api/endpoints.ts`, `frontend/src/api/queries.ts`, `frontend/src/components/Layout.tsx`, `frontend/src/components/Layout.module.css`, `frontend/src/views/PersonenView.tsx`, `frontend/src/views/PersonenView.module.css`, `frontend/src/views/PersonDetailPanel.tsx`, `frontend/src/views/PersonDetailPanel.module.css`, `frontend/src/views/DatenbankView.tsx`, `frontend/src/i18n/de.ts`, `frontend/src/i18n/en.ts`, and corresponding Vitest tests.
- **Docs**: `README.md`, `CHANGELOG.md`, `.github/development-journal.md`.
- **Database / Migration**: No schema change; uses the canonical `NUTZER` table (`ID`, `PERSON`, `AVATAR = 'F'`). Zero coupling to Firebird migration modules.
