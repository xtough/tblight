# Tasks

## 1. Backend `POST /api/nutzer` Write API & OpenAPI Contract

- [x] 1.1 Add `Nutzer` response model to `api_models.py` and `NutzerCreatePayload` + `POST /api/nutzer` endpoint to `app.py` (schema-integrity `503` guard for `NUTZER` and `PERSONEN`, single-owner `409` guard when `NUTZER` is non-empty, `404` when `PERSON` does not exist, `AVATAR = 'F'` when column is present, HTTP `201` returning `Nutzer`); verify offline OpenAPI export (`py scripts/export_openapi.py`) includes typed request and `201` response schemas for `POST /api/nutzer` while keeping `GET /api/owner` read-only.
- [x] 1.2 Add backend unit and API tests in `test_app_api.py` covering initial `NUTZER` creation from an empty canonical database (`201` + subsequent `GET /api/owner` and `GET /api/personen` flags), existing-`NUTZER` refusal (`409`), nonexistent person (`404`), invalid payload (`422`), missing `NUTZER`/`PERSONEN` schema integrity (`503`), and minimal `NUTZER` table without `AVATAR`; verify `py -m pytest test_app_api.py -v` passes.

## 2. Frontend Typed API Client & Query Mutation

- [x] 2.1 Add `Nutzer` / `NutzerCreateInput` type aliases in `frontend/src/api/types.ts`, `createNutzer` in `frontend/src/api/endpoints.ts`, and `useCreateNutzer` (calling `invalidateLogbook`) in `frontend/src/api/queries.ts`, plus unit coverage in `frontend/src/api/queries.test.tsx`; verify frontend OpenAPI type generation, `npm run typecheck`, and `npx vitest run src/api/queries.test.tsx` pass.

## 3. Web UI Owner Setup Flow & Discoverability (DE/EN)

- [x] 3.1 Add German and English i18n strings in `frontend/src/i18n/de.ts` and `frontend/src/i18n/en.ts` for owner setup notices, promote action, create-and-promote checkbox, dismissible banner, and Database status owner row; verify `npm run typecheck` confirms key parity between `de.ts` and `en.ts`.
- [x] 3.2 Update `frontend/src/views/PersonenView.tsx`, `frontend/src/views/PersonDetailPanel.tsx`, and their CSS modules to display the inline ownerless notice on `/personen`, the *"Set as logbook owner"* action in `PersonDetailPanel` when no owner exists, and the *"Set as logbook owner"* checkbox in `PersonCreatePanel` (checked by default only when `PERSONEN` is empty) chaining `POST /api/personen` -> `POST /api/nutzer` with clear error handling; add Vitest tests in `frontend/src/views/PersonenView.test.tsx` and verify they pass.
- [x] 3.3 Update `frontend/src/components/Layout.tsx` (+ CSS) to render a compact, non-blocking, session-dismissible ownerless notice linking to `/personen` when `useOwner()` succeeds with `owner === null` (suppressed on `/personen`, during loading, and on errors), and update `frontend/src/views/DatenbankView.tsx` `StatusCard` to display the active owner name or an unset indicator linking to `/personen`; add Vitest tests in `frontend/src/components/Layout.test.tsx` and `frontend/src/views/DatenbankView.test.tsx` and verify they pass.

## 4. Documentation & Full Verification

- [x] 4.1 Update `README.md` (Quick Start / Starting from Scratch / owner setup API & UI flow), `CHANGELOG.md`, and `.github/development-journal.md` to document initial logbook owner setup in the web UI and `POST /api/nutzer`; verify documentation matches implemented behavior and endpoints.
- [x] 4.2 Run full backend test suite (`py -m pytest`), full frontend checks (`npm run typecheck`, `npm run lint`, `npm test`, `npm run build`), and `openspec validate initial-logbook-owner-setup --strict`; verify all checks pass and no generated contract files are left untracked in `git status`.

## Workflow follow-up

- Review PR and CI checks, then archive `initial-logbook-owner-setup` before merging.
