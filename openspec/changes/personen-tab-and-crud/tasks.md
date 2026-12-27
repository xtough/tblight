# Tasks

## 1. Backend `PERSONEN` Read API & Models

- [ ] 1.1 Extend `Person` and add `PersonTopArea`, `PersonSummary`, `PersonBegehung`, and `PersonDetail` Pydantic response models in `api_models.py`, ensuring every new field is explicitly typed for OpenAPI 3.1 export; verify `py export_openapi.py` exits 0 without schema warnings.
- [ ] 1.2 Enrich `GET /api/personen` in `app.py` with `LAST_DATUM`, `IS_OWNER`, `IS_SEILPARTNER`, and `IS_NUTZER` (preserving `ID`, `NAME`, `VORNAME`, `SPITZNAME`, `N_BEGEHUNGEN` and handling databases without `NUTZER`) and implement `GET /api/personen/{person_id}` (defensively reading optional columns `GEB`, `GEST`, `NOTIZ`, `PRIOR`, computing owner-scoped shared summary statistics + top areas + newest-first shared `begehungen`, and returning HTTP 200 `{}` when not found); add unit tests in `test_app_api.py` covering owner, partner, zero-ascent person, missing ID `{}`, minimal 4-column `PERSONEN` schema, and missing-`NUTZER` fallback, and verify `py -m pytest test_app_api.py` passes.

## 2. Backend `PERSONEN` Write API

- [ ] 2.1 Add `PersonPayload` (normalizing blank strings to `None`, requiring non-empty `NAME` or `VORNAME`, validating optional `GEB`/`GEST` as `YYYY-MM-DD`) and `_ensure_personen_writable(con)` integrity helper in `app.py`; implement `POST /api/personen` (HTTP 201), `PUT /api/personen/{person_id}` (HTTP 200 / 404), and `DELETE /api/personen/{person_id}` (HTTP 404 for missing ID, unconditional HTTP 409 for `NUTZER`-referenced persons even with `force=true`, two-step HTTP 409 `dependents: {"SEILSCHAFT": n}` without `force=true`, and atomic deletion of only that person's `SEILSCHAFT` + `PERSONEN` rows with `force=true`, preserving `BEGEHUNGEN`).
- [ ] 2.2 Add comprehensive unit tests in `test_app_api.py` for `POST`/`PUT`/`DELETE /api/personen` (valid full & single-name creates, empty-name 422, invalid `GEB`/`GEST` 422, update 200/404, unreferenced delete 200, `NUTZER` delete refused 409 with and without `force=true`, `SEILSCHAFT` two-step 409 + `force=true` preserving `BEGEHUNGEN` and other participants, and HTTP 503 on un-constrained legacy `PERSONEN` table) plus OpenAPI contract assertions in `test_openapi_contract.py`; verify `py -m pytest` passes.

## 3. Frontend API Layer, URL State & Localization

- [ ] 3.1 Re-export OpenAPI (`py export_openapi.py`) and regenerate frontend TypeScript API types (`npm --prefix frontend run api:gen`), then add `fetchPersonDetail`, `createPerson`, `updatePerson`, and `deletePerson` in `frontend/src/api/endpoints.ts`, export aliases in `frontend/src/api/types.ts`, and add `queries.personDetail(id)` + mutation hooks (`useCreatePerson`, `useUpdatePerson`, `useDeletePerson`) with cache invalidation (`['personen']`, `['person-detail']`, `['owner']`, `['begehungen']`, `['begehungen-tree']`, `['begehungen-detail']`, `['stats']`) in `frontend/src/api/queries.ts`; add/update tests in `frontend/src/api/queries.test.tsx` and verify `npm --prefix frontend run test -- src/api/` passes.
- [ ] 3.2 Add `PersonenSort`, `PersonenSearch`, and `parsePersonenSearch` (`q`, `partners`, `sort`, `person`, `beg`) in `frontend/src/domain/search.ts` plus pure filtering/sorting helper (`filterAndSortPersonen`) in `frontend/src/domain/personen.ts` with unit tests in `search.test.ts` and `personen.test.ts`; verify `npm --prefix frontend run test -- src/domain/` passes.
- [ ] 3.3 Add `/personen` route in `frontend/src/router.tsx`, add the `Personen` / `Persons` tab to `TABS` in `frontend/src/components/Layout.tsx` (between `Begehungen` and `Statistik`), and add all German (`frontend/src/i18n/de.ts`) and English (`frontend/src/i18n/en.ts`) message keys for the view, form fields, validation errors, and delete confirmation; update `router.test.ts` and `Layout.test.tsx` and verify `npm --prefix frontend run test -- src/router.test.ts src/components/Layout.test.tsx src/i18n/` passes.

## 4. Frontend `Personen` Master-Detail View & In-Place CRUD UI

- [ ] 4.1 Implement `PersonDetailPanel.tsx` (+ CSS module) rendering populated person metadata (`VORNAME`, `NAME`, `SPITZNAME`, `GEB`, `GEST`, `NOTIZ`, `PRIOR`, logbook-user badge), shared climbing summary statistics (successful ascents, lead/follow, attempts, active years, max grade, top areas), clickable chronological shared ascents (opening `BegehungDetailPanel` via `?beg=<id>` and linking route names to `/wege?sel=weg:<id>`, with progressive *"Show all"* toggle when >200 rows), inline edit mode (`PUT /api/personen/{id}`), and safe delete flow (disabled/explained for `IS_NUTZER`, two-step confirmation showing `dependents.SEILSCHAFT` count on HTTP 409 before sending `force=true`).
- [ ] 4.2 Implement `PersonenView.tsx` (+ CSS module) with responsive split master-detail layout, search input (`?q=`), *"Nur meine Seilpartner"* / *"Only my rope partners"* toggle (`?partners=1`, hidden when no owner is resolved), sort selector (`?sort=name|count|recent`), `+ Person` inline create form/panel (selecting the new person and clearing conflicting filters on save), and `BegehungDetailPanel` integration for `?beg=<id>`; add thorough UI tests in `frontend/src/views/PersonenView.test.tsx` covering browsing, search, Seilpartner toggle, sorting, URL restoration, create, inline edit, two-step `SEILSCHAFT` delete confirmation, `NUTZER` delete guard, and missing-owner fallback; verify `npm --prefix frontend run test -- src/views/PersonenView.test.tsx` passes.

## 5. End-to-End Verification & Project Documentation

- [ ] 5.1 Run full backend test suite (`py -m pytest`) and full frontend verification (`npm --prefix frontend run typecheck`, `npm --prefix frontend run lint`, `npm --prefix frontend run test`, `npm --prefix frontend run build`), verifying zero errors and a clean `git status` with no tracked generated OpenAPI/TS files.
- [ ] 5.2 Update `CHANGELOG.md` (Keep a Changelog format) and `.github/development-journal.md` with the new `Personen` tab and `PERSONEN` CRUD decisions; verify both files reflect the delivered behavior accurately.

## Workflow follow-up

- Rebase `feat/personen-tab-and-crud` onto the latest `main` before finishing implementation and verify tests stay green.
- Archive the `personen-tab-and-crud` OpenSpec change after implementation and review are complete.
