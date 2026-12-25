# Design

## Context

See `proposal.md` for motivation (issue #2 and architectural preparation for #23).

Current state in the codebase:
- `frontend/src/router.tsx` exposes `/gebiete`, `/gebiete/$gebietId`, `/wege`, `/begehungen`, and `/statistik`, with `/` redirecting to `/gebiete`.
- `frontend/src/views/WegeView.tsx` + `WegeTree.tsx` already implement a lazy `Land → Region → Gebiet → [Gipfelgruppe] → Gipfel → Weg` tree using React Aria `Tree` + TanStack Query `useQueries()` over `GET /api/wege/tree`, plus a `Tree | List` toggle.
- `frontend/src/components/DetailPanel.tsx` renders all detail views inside a fixed `ModalOverlay` + `Modal` (dimmed backdrop, blocking background clicks). Only `Gipfel`, `Weg`, and `Begehung` have detail panels.
- `app.py` already resolves the logbook owner (`NUTZER` lowest `ID` → `PERSONEN`) via `resolve_owner()` / `_owner_id()` and exposes `GET /api/owner`. All route filtering for both `GET /api/wege` and `GET /api/wege/tree` goes through `_weg_filter_sql()`.
- `TB6.sqlite` remains the sole contract between migration and app; no schema or migration changes are needed.

## Goals / Non-Goals

**Goals:**
- Consolidate `/gebiete` and `/wege` into a single geographic hierarchy explorer at `/wege` (new default for `/`), keeping `/gebiete` and `/gebiete/$gebietId` URLs functional via redirects.
- Provide a non-modal split master-detail layout on desktop (and responsive drawer fallback on narrow viewports) where every hierarchy level (`Land`, `Region`, `Gebiet`, `Gipfelgruppe`, `Gipfel`, `Weg`) can be selected and inspected.
- Provide an interactive filter breadcrumb reflecting the active path/selection and URL-addressable node selection with browser history.
- Add `NUTZER`-scoped `only_mine` filtering (including both successful ascents and attempts) to `GET /api/wege`, `GET /api/wege/tree`, and `/wege`.
- Keep detail-pane structure clean and level-uniform so #23 can drop in `+ Add child`, `Edit`, `Delete`, and `POSNR` reorder actions without another layout rewrite.

**Non-Goals:**
- Implementing create/edit/delete/reorder UI or new write endpoints — tracked in #23.
- Distinguishing summitted vs. attempted-only summits per area/region or adding summit progress bars/ratios — tracked in #24.
- Changing `N_BEGEHUNGEN` semantics: ascent counts on summits and routes keep counting successful owner ascents only (`VERSUCH='F'`), per `openspec/specs/logbook-owner/spec.md`.
- Converting `/begehungen` to a split master-detail layout (stays a modal `DetailPanel` for now; temporal drill-down is #4).

## Decisions

### 1. Unified URL contract (`sel=<level>:<id>`, `mine=1`, legacy redirects)

Extend `WegeSearch` in `frontend/src/domain/search.ts`:
- Keep `land`, `region`, `gebiet`, `grdmin`, `grdmax`, `q`, `view` (`'list'`), `page`.
- Add `gruppe?: number`, `gipfel?: number` (allows breadcrumb/filter scoping to any geographic ancestor, plus list filtering).
- Add `mine?: true` (serialized as `mine=1` when active, omitted when false).
- Add `sel?: HierarchyNodeKey` where `HierarchyNodeKey` is `<level>:<id>` (`land`, `region`, `gebiet`, `gruppe`, `gipfel`, `weg` — matching the exact key format already used by `WegeTree`).
- **Backward compatibility for `?weg=<id>`**: `parseWegeSearch` accepts legacy `weg` and normalizes it into `sel: "weg:<id>"` whenever `sel` is absent (omitting `weg` on subsequent navigations).
- **Legacy routes**:
  - `/` → `beforeLoad` redirect to `/wege` (`replace: true`).
  - `/gebiete` → `beforeLoad` redirect to `/wege` (`replace: true`), forwarding `region` and `q`.
  - `/gebiete/$gebietId` → `beforeLoad` redirect to `/wege` (`replace: true`), setting `gebiet: gebietId` and `sel: weg ? 'weg:'+weg : gipfel ? 'gipfel:'+gipfel : 'gebiet:'+gebietId`.
- **Rationale**: A single `sel` param guarantees at most one detail pane is active, maps 1:1 to React Aria `Tree`'s `selectedKeys`, works uniformly across all 6 levels, and avoids nested path-route complexity when the optional `Gipfelgruppe` level is absent.
- **Alternative considered**: Path-based nested routes (`/land/$id/region/$id/...`). Rejected — brittle when `Gipfelgruppe` is skipped or a summit is re-parented in #23, and duplicates filter state between path segments and query params.

### 2. Backend `only_mine` filtering in `_weg_filter_sql`

Add `only_mine: bool = False` query parameter to `GET /api/wege` and `GET /api/wege/tree`, passed through `_weg_filter_sql(..., only_mine=only_mine, owner_id=owner_id)`:
- When `only_mine` is `True` and `owner_id is not None`:
  ```sql
  w.ID IN (
      SELECT b.WEG_ID
      FROM BEGEHUNGEN b
      JOIN SEILSCHAFT s ON s.BEGEHUNG_ID = b.ID
      WHERE s.PERSON_ID = ?
  )
  ```
- When `owner_id is None`, the clause is omitted (unscoped fallback per `logbook-owner`).
- Notice no `AND s.VERSUCH = 'F'` clause: both successful ascents and owner attempts pass the filter, per user decision; `N_BEGEHUNGEN` continues to use `owner_ascent_filter(..., successful_only=True)`.
- **Rationale**: Putting the predicate inside `_weg_filter_sql` guarantees identical route matching and pruning counts between `GET /api/wege` and every level of `GET /api/wege/tree` (`land` → `wege`). Using non-correlated `w.ID IN (SELECT ...)` lets SQLite materialize the owner's ~2,000 route IDs once into a transient B-tree (~16 ms on `TB6.sqlite`), whereas a correlated `EXISTS` without secondary indexes on `BEGEHUNGEN.WEG_ID` / `SEILSCHAFT.BEGEHUNG_ID` caused a 160-second nested-loop scan.
- **Alternative considered**: Filtering on `N_BEGEHUNGEN > 0` in SQL. Rejected — `N_BEGEHUNGEN` excludes attempts (`VERSUCH='T'`).

### 3. Backend REST detail endpoints for every hierarchy level

Add four read endpoints matching the existing `GET /api/gipfel/{id}` and `GET /api/wege/{id}` convention (HTTP 200 with `{}` when ID does not exist):
- `GET /api/laender/{land_id}`: `ID, LAND, NKZ`, summary counts (`N_REGIONEN, N_GEBIETE, N_GIPFEL, N_WEGE, N_BEGEHUNGEN`), and `regionen: [{ID, REGION, NAME2, N_GEBIETE, N_WEGE}]`.
- `GET /api/regionen/{region_id}`: `ID, REGION, NAME2, NOTIZ, LAND_ID, LAND`, summary counts (`N_GEBIETE, N_GIPFEL, N_WEGE, N_BEGEHUNGEN`), and `gebiete: [{ID, GEBIET, NAME2, N_GIPFEL, N_WEGE}]`.
- `GET /api/gebiete/{gebiet_id}`: `ID, GEBIET, NAME2, NOTIZ, REGION_ID, REGION, LAND_ID, LAND, GESTEIN, SKALA, SKALA_AKZ`, summary counts (`N_GRUPPEN, N_GIPFEL, N_WEGE, N_BEGEHUNGEN`), `gruppen: [{ID, GRUPPE, N_GIPFEL, N_WEGE}]`, and ungrouped `gipfel: [{ID, GIPFEL, NAME2, GIPFELTYP, N_WEGE, N_BEGEHUNGEN}]`.
- `GET /api/gipfelgruppen/{gruppe_id}`: `ID, GRUPPE, NOTIZ, GEBIET_ID, GEBIET, REGION_ID, REGION, LAND_ID, LAND`, summary counts (`N_GIPFEL, N_WEGE, N_BEGEHUNGEN`), and `gipfel: [{ID, GIPFEL, NAME2, GIPFELTYP, N_WEGE, N_BEGEHUNGEN}]`.
- Enrich `_fetch_gipfel_detail()` and `_fetch_weg_detail()` with `LAND_ID, LAND, REGION_ID, GRUPPE_ID, GRUPPE` (and include `QW` in `gipfel.wege` for consistency with `WegeTree`).
- All `N_BEGEHUNGEN` counts in detail endpoints remain owner-scoped successful ascents (`owner_ascent_filter(..., successful_only=True)`).
- **Rationale**: Separate RESTful resource endpoints align 1:1 with the planned `PUT`/`DELETE` endpoints in #23 and let any deep link (`?sel=gipfel:88` or `?sel=weg:1001`) reconstruct its full breadcrumb and tree ancestor keys from a single query without fetching intermediate levels.
- **Alternative considered**: One polymorphic `GET /api/hierarchy/{level}/{id}` endpoint. Rejected — would diverge from existing `/api/gipfel/{id}` and `/api/wege/{id}` and duplicate resource URLs once write endpoints are added in #23.

### 4. Non-modal master-detail layout & React Aria `Tree` interaction

- Introduce a lightweight `DetailPane` layout mode (or `mode="inline" | "modal"` on `DetailPanel.tsx`, or a dedicated `MasterDetailLayout` + `DetailSurface` component):
  - Wide viewports (`@media (min-width: 960px)`): CSS Grid (`minmax(0, 1fr) minmax(360px, 480px)`) when a node is selected (`sel` present), with the right pane rendered inline (`<aside>` with sticky/scrollable content, title, subtitle, close button, and `DetailSection`/`KeyValue` reused verbatim). Full-width master when no node is selected.
  - Narrow viewports (`< 960px`): falls back to the existing modal slide-over `DetailPanel` so small screens remain uncluttered.
  - `/begehungen` keeps using modal `DetailPanel` unchanged.
- **Tree expand vs. select in `WegeTree.tsx`**:
  - Use React Aria `Tree` with `selectionMode="single"`, `selectedKeys={selectedKey ? [selectedKey] : []}`, and `onSelectionChange` to select any node (`land:*`, `region:*`, `gebiet:*`, `gruppe:*`, `gipfel:*`, `weg:*`) into the right detail pane.
  - Clicking the `<Button slot="chevron">` expands/collapses a branch without altering selection; double-clicking or pressing Enter (`onAction`) on a branch can also toggle expansion while keeping single-click selection responsive.
  - **Ancestor auto-expansion**: combine `computeAutoExpanded(filters, ...)` with ancestor keys derived from the selected node's detail response (`LAND_ID`, `REGION_ID`, `GEBIET_ID`, `GRUPPE_ID`, `GIPFEL_ID`) so opening a deep link like `/wege?sel=weg:1001` automatically reveals the selected node in the tree.
- **Navigation chrome (`Layout.tsx`)**:
  - Three tabs: `nav.wege` (labeled `Gebiete & Wege` / `Areas & Routes`, linking to `/wege`), `nav.begehungen`, `nav.statistik`.
  - Remove `GebieteView.tsx`, `GebieteView.module.css`, and `GipfelListView.tsx` once redirects and tests are migrated.

### 5. Interactive `HierarchyBreadcrumb`

- Pure helper `buildBreadcrumbSegments(filters, selectedDetail, lookups)` in `frontend/src/domain/` builds an ordered list of `{ level: 'root' | HierarchyLevel, id?: number, label: string, active: boolean }`.
- Data source priority: if a node is selected and its detail has loaded, derive the full path (`Land → Region → Gebiet → [Gipfelgruppe] → Gipfel → Weg`) from its ancestor fields; otherwise derive the path from active geographic filters (`land`, `region`, `gebiet`, `gruppe`, `gipfel`) resolved against cached `laender`/`regionen`/`gebiete` lookups.
- Click behavior:
  - Clicking `All` (`root`): clears `land`, `region`, `gebiet`, `gruppe`, `gipfel`, `sel`, `page`.
  - Clicking an ancestor level (e.g., `Region`): sets `sel: 'region:<id>'` and clears any geographic filter deeper than `region` (preserving `grdmin`, `grdmax`, `q`, `mine`, `view`), pushing a browser history entry.

## Risks / Trade-offs

- **Route ordering in `app.py`** → FastAPI matches routes in registration order. Registering `GET /api/laender/{land_id}`, `GET /api/regionen/{region_id}`, `GET /api/gebiete/{gebiet_id}`, `GET /api/gipfelgruppen/{gruppe_id}` has no static-path conflicts today, and `/api/wege/tree` MUST remain registered before `/api/wege/{weg_id}`. **Mitigation**: keep static subpaths above parameterized routes and add explicit tests in `test_app_api.py`.
- **Upper-level `N_BEGEHUNGEN` subquery performance on `Land`/`Region` detail** → Counting successful owner ascents across all routes in Germany (~13k routes) via `SEILSCHAFT` join on `TB6.sqlite` (~3k ascents, ~5.5k rope-team rows). **Mitigation**: filter starting from `SEILSCHAFT WHERE PERSON_ID = ? AND VERSUCH = 'F'` joined up to `WEGE`/`GIPFEL`/`GEBIETE`/`REGIONEN` (only ~2.8k rows) rather than scanning all 16k routes; verify sub-10ms latency against `TB6.sqlite`.
- **React Aria `Tree` click vs. chevron event handling** → Previously `WegeTree` used `onAction={() => toggleKey(...)}` on branch `TreeItem`s, which would conflict with single-click row selection. **Mitigation**: use `selectionMode="single"` + `onSelectionChange` for row selection (with React Aria's built-in chevron handling for expand/collapse) and verify keyboard + pointer interactions in `WegeView.test.tsx`.
- **Removing `GebieteView` / `GipfelListView` affects existing tests** → `GebieteView.test.tsx`, `Layout.test.tsx`, and `router.test.ts` assert the old `/gebiete` tab and cards. **Mitigation**: replace `GebieteView.test.tsx` with redirect tests (verifying `/`, `/gebiete?region=..&q=..`, and `/gebiete/$id?gipfel=..|weg=..`) and cover all summit/area detail behaviors in `WegeView.test.tsx`.
- **Narrow-viewport media query in jsdom tests** → `window.matchMedia` is undefined in jsdom by default. **Mitigation**: guard `matchMedia` safely (defaulting to wide/inline layout when unavailable) and test both inline detail rendering and close/Back behavior explicitly.
