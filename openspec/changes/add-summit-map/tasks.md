# Tasks

## 1. Backend Map Endpoint & WGS84 Coordinate Validation

- [x] 1.1 Add Pydantic models for `GET /api/gipfel/map` (`SummitMapStatus`, `SummitMapItem`, `UnpositionedSummitItem`, `SummitMapResponse`) in `api_models.py`, and add finite WGS84 range validation (`-90 <= GPS_B <= 90`, `-180 <= GPS_L <= 180`) on newly supplied non-null values in `GipfelPayload`; verify offline OpenAPI export (`scripts/export_openapi.py`) emits the explicit schemas and pytest covers valid, zero, null, omitted, and out-of-range HTTP 422 writes.
- [x] 1.2 Implement `GET /api/gipfel/map` in `app.py` supporting `land_id`, `region_id`, `gebiet_id`, `gruppe_id`, `grdmin`, `grdmax`, `search`, and `only_mine` using a single set-based query with `owner_role_cte` (4-state `led`/`follow`/`attempt`/`unclimbed` plus owner-less `climbed`/`unclimbed` fallback, coverage totals, unpositioned summit list, and `_has_column` guard for minimal legacy schemas); verify with pytest covering all filter combinations, owner vs. ownerless classification, historical first ascents, and minimal schema compatibility.
- [x] 1.3 Document `GET /api/gipfel/map` and WGS84 coordinate validation in `README.md` and verify backend pytest passes without modifying `TB6.sqlite`.

## 2. Frontend Domain Modules (Coordinate Parser & Basemap Config)

- [x] 2.1 Implement framework-free guidebook coordinate parser and WGS84 formatter in `frontend/src/domain/coordinates.ts` supporting `DD`, `DDM`, and `DMS` (prefix/suffix `N`/`S`/`E`/`W`/`O`, dot/comma decimals, longitude-first with explicit hemispheres, range checks, and clear-to-null handling); verify with Vitest unit tests covering all three formats, German `O`/comma inputs, valid `0`, and malformed/out-of-range rejection.
- [x] 2.2 Implement framework-free basemap configuration and validation in `frontend/src/domain/map-config.ts` (OpenFreeMap default with style options, BKG TopPlusOpen zero-key preset, optional user Mapy.com `outdoor` API key, custom XYZ URL template validation rejecting unsafe schemes or missing `{z}`/`{x}`/`{y}`, and `localStorage` persistence under `tb.map.config`); verify with Vitest unit tests covering defaults, persistence, invalid URL rejection, and zero secret exposure.
- [x] 2.3 Extend `frontend/src/domain/search.ts`, `frontend/src/api/endpoints.ts`, and `frontend/src/api/queries.ts` for `WegeViewMode = 'tree' | 'list' | 'map'` and typed `useGipfelMap` queries generated from OpenAPI; verify `npm run codegen`, `npm run typecheck`, and Vitest search/query tests pass.

## 3. Lazy-Loaded MapLibre Canvas & Basemap Switcher

- [ ] 3.1 Add `maplibre-gl` to `frontend/package.json`, build a lazy-loaded `MapCanvas` wrapper (`frontend/src/components/MapCanvas.tsx`) with GeoJSON clustering, 4-state marker styling/highlighting, auto-fit bounding box, pick-mode crosshair + draggable draft pin, required attribution control, WebGL fallback, and offline/tile-error notice; verify `npm run build` emits `maplibre-gl` in a separate lazy chunk without increasing the main bundle.
- [ ] 3.2 Add localized DE/EN message catalog entries (`frontend/src/i18n/de.ts`, `en.ts`) and build the map toolbar, status legend, coverage/unpositioned-summits popover, and React Aria basemap settings modal (`MapSettingsDialog`); verify with Vitest/Testing Library tests covering preset switching, masked API key persistence in `localStorage`, custom XYZ validation errors, offline error recovery, and DE/EN switching.

## 4. `/wege` Map Mode & Detail-Pane Shortcuts

- [ ] 4.1 Wire `Map` as the 3rd toggle in `WegeView.tsx` (`Tree | List | Map`), rendering lazy `SummitMapView` beside `HierarchyDetailPane` so clicking a marker or unpositioned summit opens `GipfelDetailPanel` (`?view=map&...&sel=gipfel:<id>`) and browser Back closes it; verify with Vitest tests covering filter sharing, URL restoration, marker selection, and zero external tile requests while in `Tree` or `List` mode.
- [ ] 4.2 Add localized *"Show on map"* actions to `Land`, `Region`, `Gebiet`, `Gipfelgruppe`, and `Gipfel` detail panes (`HierarchyDetailPane.tsx`, `GipfelDetailPanel.tsx`) that navigate to `/wege?view=map` scoped to that node; verify with Vitest tests covering scoped navigation and browser history Back.

## 5. Guidebook Coordinate Input & Click-to-Place Editing

- [ ] 5.1 Upgrade `SummitEditor.tsx` to use the unified DD/DDM/DMS coordinate text input with live normalized WGS84 decimal-degree preview, validation feedback, explicit clear, and preserved dirty-diff / valid-zero semantics; verify with `SummitEditor.test.tsx` covering DD/DDM/DMS saves, invalid-input blocking, untouched `0`, and explicit clear to `null`.
- [ ] 5.2 Add click-to-place coordinate picking to `SummitEditor.tsx`: coordinate live pick mode on the main map when `WegeView` is in `view=map` (preserving dirty drafts under `EditorGuard`), and open a lazy-loaded `MapCoordinatePickerModal` when editing from `Tree` or `List` mode (initialized to existing coordinates or geocoded sibling summits in the summit's `Gebiet`/`Region`); verify with Vitest tests covering both pick flows, cancellation without writes, and query cache invalidation on Save.

## 6. Integration, Offline Boundary & Browser Smoke Verification

- [ ] 6.1 Run full backend pytest, offline OpenAPI export, frontend codegen, `npm run typecheck`, `npm run lint` (`oxlint --deny-warnings`), bounded-worker Vitest suite, and production `npm run build` with zero tracked generated artifacts.
- [ ] 6.2 Run isolated production-asset Chromium smoke checks verifying: (a) 100% same-origin zero-external-traffic on `Tree`/`List`/`Begehungen`/`Personen`/`Statistik`/`Datenbank`, (b) `/wege?view=map` clustering, 4-state markers, basemap switching, unpositioned summit selection, and offline tile-error degradation, (c) DD/DDM/DMS guidebook entry and click-to-place from both `Map` and `Tree` modes in DE and EN on an isolated temporary SQLite fixture; update `CHANGELOG.md` and `.github/development-journal.md`.

## Workflow follow-up

- Review and archive `add-summit-map` via `/opsx:archive` after implementation and CI pass.
