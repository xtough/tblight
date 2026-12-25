# Tasks

## 1. Backend: Owner-Only Route Filtering & Hierarchy Detail Endpoints

- [x] 1.1 Add `only_mine: bool = False` to `_weg_filter_sql()`, `GET /api/wege`, and `GET /api/wege/tree` in `app.py` (filtering via `SEILSCHAFT` membership of the active `NUTZER` including both successful ascents and attempts, with unscoped fallback when no owner exists), and verify with new unit tests in `test_app_api.py` covering successful ascents, attempt-only routes, third-party-only routes, tree/list count parity, and no-owner fallback (`pytest test_app_api.py`).
- [x] 1.2 Add `GET /api/laender/{land_id}`, `GET /api/regionen/{region_id}`, `GET /api/gebiete/{gebiet_id}`, and `GET /api/gipfelgruppen/{gruppe_id}` in `app.py` (returning metadata, ancestor IDs/names, summary counts with owner-scoped successful `N_BEGEHUNGEN`, ordered direct children, and `{}` for missing IDs) and enrich `_fetch_gipfel_detail()` and `_fetch_weg_detail()` with `LAND_ID`, `LAND`, `REGION_ID`, `GRUPPE_ID`, `GRUPPE` (plus `QW` in `gipfel.wege`); verify with API tests in `test_app_api.py` and a smoke latency check against `TB6.sqlite` (`pytest`).

## 2. Frontend: Domain State, Breadcrumb Logic, and API Client

- [x] 2.1 Extend `frontend/src/domain/search.ts` with `HierarchyLevel`, `HierarchyNodeKey` (`sel`), `parseNodeKey`, `mine`, `gruppe`, `gipfel`, and legacy `?weg=<id>` → `sel: "weg:<id>"` normalization, plus pure `buildBreadcrumbSegments` / ancestor-key helpers in `frontend/src/domain/hierarchy.ts`; verify with unit tests in `frontend/src/domain/search.test.ts` and `frontend/src/domain/hierarchy.test.ts` (`npm test`).
- [ ] 2.2 Add TypeScript interfaces, endpoint fetchers, and TanStack Query hooks (`useOwner`, `useLandDetail`, `useRegionDetail`, `useGebietDetail`, `useGruppeDetail`, plus `only_mine` on `WegeFilterParams`) in `frontend/src/api/types.ts`, `endpoints.ts`, `queries.ts`, and fixtures in `frontend/src/test/fixtures.ts`; verify with `npm run typecheck` and `frontend/src/api/queries.test.tsx`.
- [ ] 2.3 Add German and English UI messages for the unified tab label, *"Only my ascents"* toggle, breadcrumb root/aria-label, and new level detail labels (`Land`, `Region`, `Gebiet`, `Gipfelgruppe`, rock type, scale, summary counts) in `frontend/src/i18n/de.ts` and `frontend/src/i18n/en.ts`; verify key parity with `npm run typecheck`.

## 3. Frontend: Master-Detail Layout, Breadcrumb, and Level Detail Panes

- [ ] 3.1 Add inline/modal-capable `DetailPanel` mode (wide-viewport `<aside>` split pane + narrow-viewport modal drawer fallback with jsdom-safe `matchMedia` handling) in `frontend/src/components/DetailPanel.tsx` and `DetailPanel.module.css`, and verify existing + inline-mode tests in `frontend/src/components/DetailPanel.test.tsx` (`npm test`).
- [ ] 3.2 Implement `HierarchyBreadcrumb` component and detail panes for `Land`, `Region`, `Gebiet`, and `Gipfelgruppe` plus inline-capable `GipfelDetailPanel` and `WegDetailPanel` (supporting clicking child items to select them into the detail pane), and verify rendering and child-navigation tests (`npm test`).

## 4. Frontend: Unified Explorer, Navigation Consolidation & Legacy Redirects

- [ ] 4.1 Update `frontend/src/views/WegeTree.tsx` to use React Aria `Tree` single selection (`selectedKeys` / `onSelectionChange`) separated from chevron expand/collapse, plus ancestor auto-expansion for deep-linked `sel` nodes, and update `frontend/src/views/WegeView.tsx` with the master-detail split grid, `HierarchyBreadcrumb`, and owner-aware *"Only my ascents"* toggle; verify tree selection, breadcrumb jump/reset, `only_mine` filtering, list/tree parity, and browser back/forward history in `frontend/src/views/WegeView.test.tsx` (`npm test`).
- [ ] 4.2 Update `frontend/src/router.tsx` (`/` → `/wege`, `/gebiete` and `/gebiete/$gebietId` redirect routes preserving filters and selection) and `frontend/src/components/Layout.tsx` (3 navigation tabs), remove obsolete `GebieteView.tsx`, `GebieteView.module.css`, and `GipfelListView.tsx`, and replace `GebieteView.test.tsx` with legacy-redirect coverage plus update `Layout.test.tsx` and `router.test.ts`; verify all frontend tests pass (`npm test`).

## 5. End-to-End Verification & Documentation

- [ ] 5.1 Run full backend and frontend verification gates (`pytest`, `npm run typecheck`, `npm run lint`, `npm test`, `npm run build`) and manually verify `/`, `/gebiete`, `/gebiete/<id>`, `/wege` master-detail selection across all 6 levels, breadcrumb clicks, and *"Only my ascents"* toggle against live `py app.py` with `TB6.sqlite`.
- [ ] 5.2 Update `CHANGELOG.md` and `.github/development-journal.md` (`Core Features` / decisions) to reflect the unified master-detail geographic explorer, filter breadcrumb, and owner-only route filter; verify `git diff` is clean and focused.

## Workflow follow-up

- Archive the change (`openspec archive`) after implementation and verification are complete.
- Rebase the working branch onto the latest `main` before opening the PR.
