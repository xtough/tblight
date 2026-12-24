# Design

## Context

See `proposal.md` for motivation (issues #17, #16, and the hierarchical `Wege` browsing extension).

### Tourenbuch VI domain facts (verified against `TB6.sqlite`)

#### 1. Saxon three-grade model + original grade (`WEGE` / `GRADE` / `SKALEN`)

Each `WEGE` row stores up to three difficulty indices in the **Saxon climbing scale**, referencing `GRADE(GRDX, GRD, GRDR)`:

| Column | Style (`BEGSTIL`) | Meaning | `TB6.sqlite` non-zero rows |
|---|---|---|---|
| `GRDX` | `af` (`BEWERTUNG=1`) | **Base grade (`a.f.`, *alles frei*)**: Saxon style permitting resting in rings and teammate support (*mit Unterstützung*). | 16,133 / 16,261 |
| `GRDXOU` | `af (o.U.)` (`BEWERTUNG=2`) | **Unsupported (`o.U.`, *ohne Unterstützung*)**: resting in rings permitted, no teammate support. | 815 (plus 3,958 with `0`, 11,488 `NULL`) |
| `GRDXRP` | `RP` / `flash` / `o.s.` (`BEWERTUNG=3`) | **Redpoint (`RP`, *Rotpunkt*)**: full pitch in one go without resting. *Onsight* (`o.s.`) and *flash* share this same grade. | 2,814 (plus 3,132 with `0`, 10,315 `NULL`) |

Example in Saxon guidebook notation (`WEGE.GRAD`): `IXa (IXb) RP IXc` → `GRDX = IXa` (*a.f.*), `GRDXOU = IXb` (*o.U.*), `GRDXRP = IXc` (*RP*).

Routes in non-Saxon (or converted) areas also carry an **original grade**:
- `WEGE.GRDO` (`TEXT`, non-empty on 1,554 rows): grade as published in the area's scale (e.g. `'5+'`, `'6b+'`, `'5.10a'`).
- `GEBIETE.SKALA` (`INTEGER`, nullable, no FK in Firebird/TB6) → `SKALEN(ID, SKALA, AKZ)`.
- Edge cases in `TB6.sqlite`:
  - `GRADE` contains row `(0, NULL, NULL)`; unset `GRDXOU`/`GRDXRP` appear as both `NULL` and `0`.
  - 107 routes with non-empty `GRDO` have `GEBIETE.SKALA IS NULL`; 39 belong to `SKALEN.ID = 11` (`SKALA = NULL, AKZ = NULL`).
  - `SKALEN.ID = 13` (`'norwegisch'`) has `AKZ = NULL`.

#### 2. Route quality (`WEGE.QW` / table `Q`)

Table `Q` in `TB6.sqlite` defines TB6's canonical quality scale (`ID`, `Q`, `TT_TEXT`, `W_HINT`):

| `QW` | `Q.Q` | UI symbol | `Q.TT_TEXT` (DE) | EN | `WEGE` count |
|---:|---|---|---|---|---:|
| `-2` | `--` | `--` | `sehr schlecht` | `very poor` | 7 |
| `-1` | `-` | `-` | `schlecht` | `poor` | 82 |
| `0` | `~` | `~` | `normal` | `average` | 23 |
| `1` | `*` | `★` | `gut` | `good` | 1,075 |
| `2` | `**` | `★★` | `sehr gut` | `very good` | 478 |
| `3` | `***` | `★★★` | `herausragend` | `outstanding` | 240 |
| `NULL` | — | `–` | — | — | 14,356 |

#### 3. Geographic hierarchy (`ER_diagram.md` & `TB6.sqlite`)

`LAND` (191 rows total; **13** have regions) → `REGIONEN` (45; max 11/country; 0 `LAND_ID IS NULL`) → `GEBIETE` (231; max 18/region; 0 `REGION_ID IS NULL`) → optional `GIPFELGRUPPEN` (75 groups across 21 areas covering 438 of 4,710 summits; ~91% of summits have `GRUPPE_ID IS NULL`, and areas like Rathen have both 14 groups / 100 grouped summits AND 48 ungrouped summits) → `GIPFEL` (4,710; max 261/area, max 35/group) → `WEGE` (16,261; max 103/summit).

### Constraints

- `TB6.sqlite` remains the sole contract between migration and app; no schema or migration changes.
- Only UI labels/chrome are translated; database values (`LAND`, `REGION`, `GEBIET`, `GRUPPE`, `GIPFEL`, `SKALA`, `GRDO`) stay as stored.
- Use existing libraries (`react-aria-components` 1.23.0 `Tree` / `ToggleButtonGroup`, TanStack Query, TanStack Router) instead of building custom accessibility widgets.

## Goals / Non-Goals

**Goals:**
- Resolve `GRAD_OU_TEXT`, `GRAD_RP_TEXT`, `SKALA`, and `SKALA_AKZ` in `_fetch_weg_detail()`.
- Fix the mislabeled `o.U.` grade and render `GRDO` + scale in `WegDetailPanel`.
- Fix the `QW` scale to match TB6's `Q` table (`--`, `-`, `~`, `★`, `★★`, `★★★`) and show quality in `Wege` list, `Wege` tree route rows, and `WegDetailPanel`.
- Provide a lazy collapsible `Land → Region → Gebiet → [Gipfelgruppe] → Gipfel → Wege` tree in `/wege` alongside the paginated flat list (with a `Tree | List` toggle) and cascading `Land` / `Region` / `Gebiet` filters.

**Non-Goals:**
- Adding `GRDO` to `WegPayload` (`POST`/`PUT /api/wege`) — write API payload expansion is out of scope.
- Adding a `Gipfelgruppe` filter dropdown (user opted for optional grouping only in the tree).
- Modifying `GebieteView` / `GipfelListView` (`/gebiete`) — scoped strictly to `Wege` and `WegDetailPanel`.
- Displaying `WEGE.GRDSP` (jump grades) or translating `SKALEN.SKALA` database values.

## Decisions

### 1. Backend `_fetch_weg_detail()` joins

Add three `LEFT JOIN`s in `_fetch_weg_detail()`:
- `LEFT JOIN SKALEN sk ON sk.ID = ge.SKALA` → `sk.SKALA as SKALA, sk.AKZ as SKALA_AKZ`
- `LEFT JOIN GRADE gou ON gou.GRDX = w.GRDXOU` → `gou.GRDR as GRAD_OU_TEXT`
- `LEFT JOIN GRADE grp ON grp.GRDX = w.GRDXRP` → `grp.GRDR as GRAD_RP_TEXT`

Because `GRADE(0)` has `GRDR = NULL`, both `NULL` and `0` indices resolve to `None` automatically. Selecting `w.*` already exposes `GRDO`. We do not read TB6's cached `WEGE.GRAD` string so writes via `POST`/`PUT /api/wege` always reflect live grade columns.

### 2. Shared route filter helper + lookup endpoints + `GET /api/wege/tree`

- **`GET /api/laender`**: returns countries that have at least one `REGIONEN` row (`ID`, `LAND`, `NKZ`), ordered by `l.LAND` (13 rows instead of 191 UN entries).
- **`GET /api/regionen`**: adds `r.LAND_ID` to the projection and optional `land_id: Optional[int] = None` filter.
- **`GET /api/gebiete`**: adds `r.LAND_ID, l.LAND` to the projection (`LEFT JOIN LAND l ON l.ID = r.LAND_ID`) and optional `land_id: Optional[int] = None` filter.
- **Shared `_weg_filter_sql(...)` helper**: builds the `FROM` joins (`WEGE w JOIN GIPFEL gp ... LEFT JOIN GEBIETE ge ... LEFT JOIN REGIONEN r ... LEFT JOIN LAND l ... LEFT JOIN GIPFELGRUPPEN gg ...`) and `WHERE` conditions for `land_id`, `region_id`, `gebiet_id`, `gruppe_id`, `gipfel_id`, `grdx_min`, `grdx_max`, and `search` (matching `w.WEG`, `w.NAME2`, `gp.GIPFEL`, `gg.GRUPPE`). Both `GET /api/wege` and `GET /api/wege/tree` reuse this helper so counts and filtering are guaranteed identical.
- **`GET /api/wege`**: adds `land_id`, `region_id`, `gruppe_id` query params, returns `LAND_ID`, `LAND`, `REGION_ID`, `REGION`, `GRUPPE_ID`, `GRUPPE`, and orders by `l.LAND, r.REGION, ge.GEBIET, CASE WHEN gg.GRUPPE IS NULL THEN 1 ELSE 0 END, gg.GRUPPE, gp.GIPFEL, w.GRDX, w.WEG`.
- **`GET /api/wege/tree`**: accepts all route filter params plus `level` and optional `parent_id: Optional[int] = None`:
  - `level=land` (default): `{"level": "land", "items": [{"ID", "LAND", "N_WEGE"}, ...]}` (only `N_WEGE > 0`, ordered by `l.LAND`).
  - `level=region` (requires `parent_id` = `land_id`): `{"level": "region", "items": [{"ID", "REGION", "N_WEGE"}, ...]}` (ordered by `r.REGION`).
  - `level=gebiet` (requires `parent_id` = `region_id`): `{"level": "gebiet", "items": [{"ID", "GEBIET", "N_WEGE"}, ...]}` (ordered by `ge.GEBIET`).
  - `level=gebiet_children` (requires `parent_id` = `gebiet_id`): `{"level": "gebiet_children", "gruppen": [{"ID", "GRUPPE", "N_GIPFEL", "N_WEGE"}, ...], "gipfel": [{"ID", "GIPFEL", "NAME2", "N_WEGE"}, ...]}` where `gipfel` contains only **ungrouped** summits (`gp.GRUPPE_ID IS NULL`) matching the filters, so areas with mixed grouped/ungrouped summits (e.g. Rathen) render cleanly without a fake "Ungrouped" bucket.
  - `level=gruppe_gipfel` (requires `parent_id` = `gruppe_id`): `{"level": "gruppe_gipfel", "items": [{"ID", "GIPFEL", "NAME2", "N_WEGE"}, ...]}` (ordered by `gp.GIPFEL`).
  - `level=wege` (requires `parent_id` = `gipfel_id`): `{"level": "wege", "items": [...]}` (matching routes of that summit with `ID, WEG, NAME2, GRDX, GRAD_TEXT, QW, CHARAKTER, SICHERUNG, N_BEGEHUNGEN`, ordered by `w.GRDX, w.WEG`).
  - Invalid `level` or missing required `parent_id` returns HTTP `422`.
  - **Rationale**: Every expand executes one small query (max 13 countries, 11 regions, 18 areas, 261 summits, 103 routes), keeping latency sub-10ms without transferring 16,261 rows.
  - **Alternative considered**: Loading the full hierarchy skeleton in one giant JSON blob. Rejected — with 4,710 summits it would bloat initial load and still require re-fetching on every grade/search filter change.

### 3. Frontend URL state, cascading filters, and `Tree | List` toggle

- Extend `WegeSearch` in `frontend/src/domain/search.ts`:
  - Add `land?: number`, `region?: number`, `view?: 'tree' | 'list'`.
  - `view` defaults to `'tree'` (omitted from URL when `'tree'`, encoded as `view=list` when flat list is chosen).
  - **Backward compatibility for deep links**: `effectiveView = search.view ?? (search.page !== undefined ? 'list' : 'tree')`, so existing links like `/wege?gebiet=12&page=3` still open page 3 of the flat list. Switching to `'tree'` clears `page`.
- **Cascading filters in `WegeFilters`**:
  - `Land` (all countries from `/api/laender`), `Region` (filtered by selected `land` when set), `Gebiet` (filtered by selected `region`, or by `land` when only `land` is set).
  - Changing `Land` clears `region` and `gebiet` if they don't belong to the new country; changing `Region` clears `gebiet` if it doesn't belong to the new region.
  - View toggle uses React Aria's `ToggleButtonGroup` (same accessible radio-group pattern as the `DE | EN` language switcher in `Layout.tsx`), switching between `Baum` / `Tree` and `Liste` / `List`.

### 4. Lazy collapsible tree with `react-aria-components` `Tree` + TanStack Query `useQueries`

- Build `frontend/src/views/WegeTree.tsx` using `react-aria-components`'s built-in `Tree`, `TreeItem`, `TreeItemContent`, and `Button slot="chevron"` (keyboard navigation with arrow keys, ARIA `treegrid` semantics, `hasChildItems` for unloaded lazy branches).
- **Node keys**: typed string keys `land:<id>`, `region:<id>`, `gebiet:<id>`, `gruppe:<id>`, `gipfel:<id>`, `weg:<id>`.
- **Query placement**: Manage `expandedKeys: Set<Key>` in `WegeTree` and fetch children for all currently expanded keys via TanStack Query's `useQueries()` at the `WegeTree` component level (keyed by `['wege', 'tree', filters, level, parentId]`), then render the pure `<Tree>` / `<TreeItem>` tree from the query map.
  - **Rationale**: React Aria's `CollectionBuilder` traverses `<TreeItem>` children statically and forbids custom hook-running wrapper components inside `<TreeItem>`. Lifting `useQueries()` above `<Tree>` avoids collection-builder issues, satisfies React Compiler rules, and caches every expanded branch in TanStack Query.
- **Auto-expansion on geographic filter**: When `land`, `region`, or `gebiet` is set in the active filters, seed `expandedKeys` with the matching ancestor keys (`land:<id>`, `region:<id>`, `gebiet:<id>`) derived from the loaded lookup data so users immediately see the filtered branch contents without manual clicks.
- **Route leaf rows**: Clicking or activating (`onAction`) a `weg:<id>` leaf opens `WegDetailPanel`. Each route leaf displays route name, `<Grade>`, compact quality symbol (`qualitySymbol(w.QW)` with full `qualityLabel` title/tooltip), character/protection tags, and owner ascent count.

### 5. Grade labels, original grade formatting, and TB6 quality scale

- **`WegDetailPanel.tsx` (`ratingItems()`)**:
  - `col.grad` (`Grad` / `Grade`) → `<Grade grdx={weg.GRDX} text={weg.GRAD_TEXT} />`
  - `weg.withoutSupport` (`Ohne Unterstützung (o.U.)` / `Without support (o.U.)`, replacing `weg.onsight`) → `<Grade grdx={weg.GRDXOU} text={weg.GRAD_OU_TEXT} />` (when `GRAD_OU_TEXT` truthy)
  - `weg.redpoint` (`Rotpunkt` / `Redpoint`) → `<Grade grdx={weg.GRDXRP} text={weg.GRAD_RP_TEXT} />` (when `GRAD_RP_TEXT` truthy)
  - `weg.originalGrade` (`Originalgrad` / `Original grade`) → `<Grade grdx={null} text={grdo} />` plus ` ({scale})` when `scale = weg.SKALA?.trim() || weg.SKALA_AKZ?.trim()` is non-empty (when `GRDO?.trim()` non-empty)
  - `weg.quality` (`Qualität` / `Quality`) → `qualityLabel(weg.QW, t)`
- **`format.ts` (`QUALITY`)**:
  - Map `-2: '--'`, `-1: '-'`, `0: '~'`, `1: '★'`, `2: '★★'`, `3: '★★★'`, updating German `quality.average` from `'mittel'` to `'normal'` (matching `Q.TT_TEXT`).
  - Export `qualitySymbol(qw)` for compact table/tree cells (`–` when null/undefined, raw `String(qw)` for unknown integers) and `qualityLabel(qw, t)` (`"${symbol} ${t(key)}"`, e.g. `"★★ sehr gut"`, `"~ normal"`).

## Risks / Trade-offs

- **Route ordering in FastAPI (`/api/wege/tree` vs `/api/wege/{weg_id}`)** → FastAPI evaluates routes in registration order, and `weg_id: int` would otherwise attempt to parse `"tree"` as an integer if registered first. **Mitigation**: register `@app.get("/api/wege/tree")` *before* `@app.get("/api/wege/{weg_id}")` in `app.py` and test it in `test_app_api.py`.
- **`test_app_api.py` `CONSTRAINED_SCHEMA` drift** → Currently lacks `SKALEN`, `GIPFELGRUPPEN`, `LAND.NKZ`, `GEBIETE.SKALA`, `GIPFEL.GRUPPE_ID`, and `WEGE.GRDO`. **Mitigation**: update `CONSTRAINED_SCHEMA` and `SEED_SQL` to match real `TB6.sqlite` DDL (keeping `legacy_client` untouched since its tests only hit `/api/gipfel`).
- **Existing `WegeView.test.tsx` defaults** → Tests rendering `/wege` directly previously expected the flat table immediately. **Mitigation**: update `WegeView.test.tsx` to cover both the default tree view (lazy expand through `Land → Region → Gebiet → [Gipfelgruppe] → Gipfel → Weg` + opening route detail) and the flat list view (`/wege?view=list`, pagination, reload restore with `/wege?gebiet=12&grdmin=5&grdmax=9&page=3`, and quality column).
- **Large areas (e.g. Elbtal: 261 summits)** → Expanding one area renders up to 261 `TreeItem` nodes, which is lightweight in React 19 and avoids pagination complexity inside the tree.
