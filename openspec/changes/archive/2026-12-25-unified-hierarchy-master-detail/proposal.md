# Proposal

## Why

The web UI currently splits geographic browsing across two overlapping views (`/gebiete` for `Region → Gebiet → Gipfel` and `/wege` for `Land → Region → Gebiet → [Gipfelgruppe] → Gipfel → Weg`), uses modal overlay drawers that block tree interaction and only exist for `Gipfel` and `Weg`, lacks an interactive breadcrumb and full per-level URL selection, and offers no owner-scoped filter on routes. Unifying both views into a single master-detail geographic explorer with a filter breadcrumb and *"only my ascents"* (`NUTZER`) toggle resolves issue #2 and creates the structural foundation required for planned in-place CRUD and `POSNR` reordering (#23).

## What Changes

- **BREAKING (navigation structure — legacy URLs preserved via redirects)**: Unify `/gebiete` and `/wege` into a single geographic hierarchy explorer at `/wege`, make `/wege` the default route for `/`, and reduce the top navigation bar from four tabs to three (`Areas & Routes`, `Ascents`, `Statistics`). Keep `/gebiete` and `/gebiete/$gebietId` bookmark-compatible by redirecting them to `/wege` with equivalent filters and node selection.
- **Master-detail layout for every hierarchy level**: Replace the modal-only overlay in `/wege` with a non-modal split master-detail layout (master tree/list on the left, selected node detail pane on the right on wide viewports; slide-over drawer fallback on narrow viewports). Support selecting and inspecting every level (`Land`, `Region`, `Gebiet`, `Gipfelgruppe`, `Gipfel`, `Weg`) without blocking the tree or list.
- **Backend detail endpoints for all hierarchy levels**: Add `GET /api/laender/{land_id}`, `GET /api/regionen/{region_id}`, `GET /api/gebiete/{gebiet_id}`, and `GET /api/gipfelgruppen/{gruppe_id}` returning node metadata, summary counts, ancestor IDs, and direct children, and include full ancestor IDs/names (`LAND_ID`, `LAND`, `REGION_ID`, `GRUPPE_ID`, `GRUPPE`) in `GET /api/gipfel/{gipfel_id}` and `GET /api/wege/{weg_id}`.
- **Interactive filter breadcrumb & URL-addressable selection**: Render an interactive breadcrumb (`All > Land > Region > Gebiet > [Gipfelgruppe] > Gipfel > Weg`) above the master-detail view, and encode the selected node (`sel=<level>:<id>`, keeping backward compatibility for `?weg=<id>`) plus all filters in URL search params with browser history support.
- **`NUTZER`-scoped "Only my ascents" filter on `Wege`**: Add `only_mine` query parameter to `GET /api/wege` and `GET /api/wege/tree` and a toggle in `/wege` filtering routes and pruning hierarchy branches to routes where the active logbook owner (`NUTZER`) appears in `SEILSCHAFT`, including both successful ascents and attempts (`VERSUCH = 'T'`). Distinguishing summitted vs. attempted-only summits per area/region is intentionally deferred to #24.

## Capabilities

### New Capabilities
<!-- None; all behavior changes belong to the existing web-ui capability. -->

### Modified Capabilities
- `web-ui`: Unify area/summit browsing into the geographic hierarchy explorer (removing the standalone area view while keeping `/gebiete` redirect compatibility), add non-modal master-detail inspection for every hierarchy level, add an interactive filter breadcrumb with URL-addressable node selection and history, and add the `NUTZER`-scoped *"only my ascents"* filter (including attempts) to the route list and lazy tree endpoint.

## Impact

- **Backend (`app.py`, `test_app_api.py`)**: Add four hierarchy detail `GET` endpoints (`laender`, `regionen`, `gebiete`, `gipfelgruppen`), enrich `gipfel/{id}` and `wege/{id}` with ancestor fields, and add `only_mine` filtering to `_weg_filter_sql`, `GET /api/wege`, and `GET /api/wege/tree`. No database schema or migration changes (`TB6.sqlite` remains unchanged).
- **Frontend (`frontend/src/`)**: Update router (`/` → `/wege`, `/gebiete` & `/gebiete/$gebietId` redirect routes), `Layout.tsx` (3 tabs), `domain/search.ts` (`sel`, `mine`, `gruppe`, `gipfel`, legacy `weg` compatibility), `api/` (`types.ts`, `endpoints.ts`, `queries.ts`), `WegeView.tsx` / `WegeTree.tsx`, new `HierarchyBreadcrumb`, `MasterDetail` layout, and detail views for `Land`, `Region`, `Gebiet`, `Gipfelgruppe` alongside inline-capable `GipfelDetailPanel` and `WegDetailPanel`; retire `GebieteView.tsx` and `GipfelListView.tsx`; update `de.ts` / `en.ts` and unit/integration tests.
