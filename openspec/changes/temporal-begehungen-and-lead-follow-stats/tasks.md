# Tasks

## 1. Backend Role Classification & Statistics Split (#13)

- [x] 1.1 Add reusable SQL helper in `app.py` classifying each `BEGEHUNGEN` row live from `SEILSCHAFT` + `BEGART.V` into `lead`, `follow`, `attempt`, or `other`, and add unit tests in `test_app_api.py` verifying `N_LEAD + N_FOLLOW + N_ATTEMPTS + N_OTHER == N_TOTAL`, `g.F.` as lead, `Teilnahme` as follow, and owner-less DB fallback (`pytest test_app_api.py`).
- [x] 1.2 Extend `GET /api/stats` in `app.py` to include `N_LEAD`, `N_FOLLOW`, and `N_ATTEMPTS` in `summary` and `N_LEAD`/`N_FOLLOW` on `per_year` and `grade_dist` (preserving `N` and `N_BEGEHUNGEN`), and verify with API tests in `test_app_api.py` that `N_LEAD + N_FOLLOW == N_BEGEHUNGEN`, attempts are excluded from charts, and non-owner records are excluded (`pytest test_app_api.py`).

## 2. Backend Temporal Ascent Read Endpoints & List Toggle (#4)

- [x] 2.1 Extend `GET /api/begehungen` in `app.py` with `only_mine: bool = True` plus `EIGENE` and `OWNER_ROLE` fields on returned items, and add tests in `test_app_api.py` confirming default owner-only filtering, `only_mine=false` inclusion of non-owner rows, and combined `person_id`/`year` filtering (`pytest test_app_api.py`).
- [x] 2.2 Implement `GET /api/begehungen/tree` (`level=year|month|day`, `year`, `month`, `person_id`, `only_mine=true`) registered before `/api/begehungen/{beg_id}` in `app.py`, returning role-split bucket counts, climbing day counts, and `N_NOTIZEN`, with unit tests covering all three levels, filter pruning, invalid levels, and route ordering (`pytest test_app_api.py`).
- [x] 2.3 Implement `GET /api/begehungen/zeit/{year}`, `GET /api/begehungen/zeit/{year}/{month}`, and `GET /api/begehungen/zeit/{year}/{month}/{day}` in `app.py` (using sargable `DATUM` range queries, returning year `days` for the heatmap, `tagesnotizen` for the day, and `POSNR`-ordered ascents with `NULL`s last then `ID`), and verify valid responses, `POSNR` ordering, and HTTP 422 on invalid dates like `2024/02/31` (`pytest test_app_api.py`).

## 3. Backend `TAGESNOTIZ` Write Endpoints

- [x] 3.1 Add `_owner_nutzer_id` and `TAGESNOTIZ` PK/FK integrity check helpers plus `POST /api/tagesnotizen`, `PUT /api/tagesnotizen/{notiz_id}`, and `DELETE /api/tagesnotizen/{notiz_id}` in `app.py`, enforcing `YYYY-MM-DD` date validation, `'F'`/`'T'` flag validation, non-empty `TITEL` or `NOTIZ`, active `NUTZER` resolution, and HTTP 503 on un-constrained schemas; verify all happy paths and 404/422/503 error paths in `test_app_api.py` (`pytest test_app_api.py`).

## 4. Frontend API Contract, Routing, Temporal Domain & Localization

- [x] 4.1 Extend `frontend/src/api/{types,endpoints,queries}.ts` with TypeScript contracts, fetchers, React Query options, and `TAGESNOTIZ` mutations (invalidating `['begehungen', 'zeit']` and `['begehungen', 'tree']`), plus `de.ts` and `en.ts` localization keys for temporal navigation, heatmap, day notes, and lead/follow/attempt labels; verify with `npm run typecheck` and `npm run lint` in `frontend/`.
- [x] 4.2 Add pure temporal parsing, date formatting (`Intl.DateTimeFormat`), breadcrumb builder, and Monday-first year heatmap layout helpers in `frontend/src/domain/temporal.ts` and `frontend/src/domain/heatmap.ts`, and update `frontend/src/domain/search.ts` (`all?: 1`, `view?: 'list'`) with unit tests covering leap years, invalid dates, localized labels, intensity scaling, and search parsing (`npm test` in `frontend/`).
- [x] 4.3 Register `/begehungen`, `/begehungen/$year`, `/begehungen/$year/$month`, and `/begehungen/$year/$month/$day` in `frontend/src/router.tsx` (including legacy `/begehungen?jahr=<year>` compatibility) and verify route matching, param parsing, and redirects in `frontend/src/router.test.ts` (`npm test` in `frontend/`).

## 5. Frontend Temporal Explorer, Year Heatmap & Editable Day Notes (#4)

- [x] 5.1 Build `YearHeatmap` component (`frontend/src/components/YearHeatmap.tsx` + CSS + theme tokens in `tokens.css`) rendering the offline 52/53-week x 7-weekday grid with localized month/weekday labels, 5 intensity levels, accessible tooltips, and click/keyboard navigation to active days, and verify rendering and click behavior in unit tests (`npm test` in `frontend/`).
- [x] 5.2 Build `TagesnotizEditor` component (`frontend/src/views/TagesnotizEditor.tsx` + CSS) supporting viewing, creating, editing (`TITEL`, `NOTIZ`, `PRIVAT`), and deleting day notes when a logbook owner is resolved (hiding write controls without an owner), and verify create/edit/delete flows and error handling in Vitest (`npm test` in `frontend/`).
- [ ] 5.3 Build lazy 3-level `BegehungenTree` (`Year -> Month -> Day`, mirroring `WegeTree.tsx`) and `TemporalDetailPane` (Year pane with summary + `YearHeatmap` + months table; Month pane with summary + clickable days + note indicator; Day pane with summary + `TagesnotizEditor` + `POSNR`-ordered ascents), and wire them with the interactive breadcrumb, `Nur meine Begehungen` default-on toggle, `Tree | List` toggle, and `?beg=<id>` ascent detail into `BegehungenView.tsx`; verify deep links, breadcrumb clicks, browser back, owner toggle, and list mode in `BegehungenView.test.tsx` (`npm test` in `frontend/`).

## 6. Frontend Lead / Follow / Attempts Statistics View (#13)

- [ ] 6.1 Extend `frontend/src/components/BarChart.tsx` to support multi-dataset stacked bars with Chart.js `Legend` while preserving backwards-compatible single-series props, and update `frontend/src/views/StatistikView.tsx` to display Lead, Follow, and Attempts summary cards and stacked Lead + Follow charts for *Ascents per year* and *Grade distribution*; verify summary values, stacked datasets, and localization in `StatistikView.test.tsx` (`npm test` in `frontend/`).

## 7. Integration Verification & Documentation

- [ ] 7.1 Run full backend test suite (`pytest`), frontend checks (`npm run typecheck`, `npm run lint`, `npm test`, `npm run build` in `frontend/`), and smoke-test live endpoints against `TB6.sqlite` (confirming lead + follow = 2,769, attempts = 218, year heatmap data, and `TAGESNOTIZ` visibility).
- [ ] 7.2 Update `CHANGELOG.md` (Keep a Changelog format) and `.github/development-journal.md` (if present/applicable) with user-facing descriptions of temporal ascent browsing, editable day notes, and lead/follow/attempt statistics.

## Workflow follow-up

- Archive the change with `/opsx:archive` after implementation and review are complete.
