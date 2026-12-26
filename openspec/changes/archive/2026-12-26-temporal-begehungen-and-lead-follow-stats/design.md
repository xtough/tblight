# Design

## Context

See `proposal.md` for motivation (issues #4 and #13).

Current state in the codebase:
- `frontend/src/views/WegeView.tsx` + `WegeTree.tsx` + `HierarchyDetailPane.tsx` + `DetailPanel.tsx` (`mode="responsive"`) already implement the app's established explorer pattern: React Aria `Tree` backed by TanStack Query `useQueries`, an interactive `HierarchyBreadcrumb`, and a CSS Grid split master-detail pane (inline on `>= 960px`, modal slide-over on narrow viewports).
- `frontend/src/views/BegehungenView.tsx` is a flat paginated table at `/begehungen` (`?person=`, `?jahr=`, `?page=`, `?beg=`), strictly owner-scoped via `owner_ascent_filter()` in `app.py`.
- `frontend/src/views/StatistikView.tsx` + `frontend/src/components/BarChart.tsx` wrap `chart.js` 4 imperatively for four single-series bar charts over `GET /api/stats`.
- `schema/schema.sql` and `TB6.sqlite` already include `BEGEHUNGEN.POSNR`, `BEGART.V`, `TAGESNOTIZ` (with `PRIMARY KEY` on `ID` and `FOREIGN KEY (NUTZER) REFERENCES NUTZER(ID)`), and secondary indexes `idx_BEGEHUNGEN_DATUM` and `idx_SEILSCHAFT_PERSON_ID_VERSUCH_BEGEHUNG_ID`.
- `TB6.sqlite` remains the sole contract between migration and application/UI; no schema or migration changes are needed.

## Goals / Non-Goals

**Goals:**
- Provide a unified `/begehungen` temporal explorer (`Year -> Month -> Day`) with clean path URLs (`/begehungen[/$year[/$month[/$day]]]`) while keeping the flat paginated list available via `?view=list` and preserving legacy `/begehungen?jahr=<year>` links.
- Share a single live SQL owner-role classification (`SEILSCHAFT` + `BEGART.V`) across temporal counts, flat ascent listing, and `/api/stats` so lead, follow, attempt, and foreign counts stay consistent everywhere.
- Deliver a lightweight, offline-capable GitHub-style calendar heatmap on the Year detail pane with zero new dependencies.
- Support creating, editing, and deleting `TAGESNOTIZ` records cleanly through REST endpoints and an inline editor on the Day detail pane.

**Non-Goals:**
- Ascent-grade (`SEILSCHAFT.GRDXBEG`) difficulty statistics — tracked separately in issue #5.
- Full CRUD UI for `Gipfel`, `Wege`, or `Begehungen` — tracked in issue #23.
- Reading or updating `COUNT_GIPFELBEST` — that table is a Firebird trigger cache that goes stale on SQLite writes; all counts are computed live.
- Reading `MONATSNAMEN` from SQLite — it only stores German month names; `Intl.DateTimeFormat` provides offline German and English localization.

## Decisions

### 1. Live SQL classification of Lead / Follow / Attempts / Other

Define one reusable SQL CTE/subquery helper in `app.py` classifying every `BEGEHUNGEN` row relative to `owner_id`:
- Aggregate the owner's `SEILSCHAFT` rows joined to `BEGART` by `BEGEHUNG_ID`:
  ```sql
  SELECT s.BEGEHUNG_ID,
         MIN(CASE WHEN s.VERSUCH = 'F' THEN 0 ELSE 1 END) AS is_attempt,
         MAX(CASE WHEN s.VERSUCH = 'F' AND ba.V = 'T' THEN 1 ELSE 0 END) AS is_lead
  FROM SEILSCHAFT s
  LEFT JOIN BEGART ba ON ba.ID = s.ART
  WHERE s.PERSON_ID = ?
  GROUP BY s.BEGEHUNG_ID
  ```
- Classify each ascent `b` left-joined to that owner CTE (`o`):
  - `o.BEGEHUNG_ID IS NULL` → `other` (non-owner / historical record; also all ascents when no `NUTZER` is resolved)
  - `o.is_attempt = 1` → `attempt`
  - `o.is_lead = 1` → `lead` (`BEGART.V = 'T'`, including `Vorstieg`, `solo`, `v.u.g.`, `Selbstsicherung`, `g.F.`, `v.M.g.`)
  - otherwise → `follow` (`BEGART.V = 'F'`, including `Nachstieg`, `v.o.g.`, `TR`, `Teilnahme`)
- Every bucket returns `N_TOTAL`, `N_LEAD`, `N_FOLLOW`, `N_ATTEMPTS`, and `N_OTHER` with invariant `N_LEAD + N_FOLLOW + N_ATTEMPTS + N_OTHER == N_TOTAL`.
- **Rationale**: Grouping by `BEGART.V` matches TB6's `COUNT_GIPFELBEST` across all 1,030 owner summits, does not rely on `SEILSCHAFT.V` (which API writers may omit), and scans only the owner's ~3k `SEILSCHAFT` rows via `idx_SEILSCHAFT_PERSON_ID_VERSUCH_BEGEHUNG_ID`.
- **Alternatives considered**:
  - Reading `SEILSCHAFT.V`: rejected because `POST /api/begehungen` accepts `V` independently of `ART` and defaults `V='F'`.
  - Hard-coding `BEGART.ID` values: rejected per issue #13; `BEGART.V` is the canonical schema flag.

### 2. Backend temporal read API & FastAPI route ordering

Add read endpoints in `app.py`, registered **above** `GET /api/begehungen/{beg_id}` so static path prefixes are never captured by the integer path parameter:
- `GET /api/begehungen/tree?level={year|month|day}&year=<int>&month=<int>&person_id=<int>&only_mine=<bool=true>`:
  - `level=year`: ordered by `YEAR DESC`, returning `YEAR`, `N_TOTAL`, `N_LEAD`, `N_FOLLOW`, `N_ATTEMPTS`, `N_OTHER`, `N_TAGE`, `N_NOTIZEN`.
  - `level=month` (requires `year`): ordered by `MONTH DESC`, returning `YEAR`, `MONTH`, `N_TOTAL`, `N_LEAD`, `N_FOLLOW`, `N_ATTEMPTS`, `N_OTHER`, `N_TAGE`, `N_NOTIZEN`.
  - `level=day` (requires `year`, `month`): ordered by `DATUM DESC`, returning `DATUM`, `YEAR`, `MONTH`, `DAY`, `N_TOTAL`, `N_LEAD`, `N_FOLLOW`, `N_ATTEMPTS`, `N_OTHER`, `N_NOTIZEN`, `GEBIETE` (distinct area names preview).
- `GET /api/begehungen/zeit/{year}` (`person_id`, `only_mine=true`):
  - Validates `1 <= year <= 9999` (else HTTP 422).
  - Uses sargable range `b.DATUM >= '{year:04d}-01-01' AND b.DATUM < '{year+1:04d}-01-01'` to hit `idx_BEGEHUNGEN_DATUM`.
  - Returns `YEAR`, `summary` (`N_TOTAL`, `N_LEAD`, `N_FOLLOW`, `N_ATTEMPTS`, `N_OTHER`, `N_TAGE`, `N_WEGE`, `N_GIPFEL`, `N_GEBIETE`), `months` (active months with counts & `N_NOTIZEN`), and `days` (all active dates in that year with `DATUM`, `N_TOTAL`, `N_LEAD`, `N_FOLLOW`, `N_ATTEMPTS`, `N_OTHER`, `N_NOTIZEN` — directly driving the calendar heatmap in a single request).
- `GET /api/begehungen/zeit/{year}/{month}` (`person_id`, `only_mine=true`):
  - Validates `month` in `1..12` (else HTTP 422), uses sargable month range.
  - Returns `YEAR`, `MONTH`, `summary`, and ordered `days` (`DATUM DESC`) with counts, `N_NOTIZEN`, and area/summit summary.
- `GET /api/begehungen/zeit/{year}/{month}/{day}` (`person_id`, `only_mine=true`):
  - Validates calendar date via `datetime.date(year, month, day)` (else HTTP 422).
  - Returns `DATUM`, `YEAR`, `MONTH`, `DAY`, `summary`, `tagesnotizen` (owner's `TAGESNOTIZ` rows on `DATUM`), and `items` (ascents of that day with route, summit, area, grade, partner, style, `ART`, `VERSUCH`, `EIGENE`, `OWNER_ROLE`, `POSNR`) ordered by `CASE WHEN b.POSNR IS NULL THEN 1 ELSE 0 END, b.POSNR, b.ID`.
- Extend `GET /api/begehungen` with `only_mine: bool = True` (default preserves existing behavior), returning `EIGENE: bool` and `OWNER_ROLE` on each item.
- Extend `GET /api/stats` additively:
  - `summary` adds `N_LEAD`, `N_FOLLOW`, `N_ATTEMPTS` (keeping `N_BEGEHUNGEN` = successful total = `N_LEAD + N_FOLLOW`).
  - `per_year` items add `N_LEAD`, `N_FOLLOW` (keeping `N`).
  - `grade_dist` items add `N_LEAD`, `N_FOLLOW` (keeping `N`).
- **Alternative considered**: Fetching all 365 days via 12 separate month requests for the heatmap. Rejected — a single `GROUP BY b.DATUM` over one year's index range takes <2 ms and keeps the Year detail pane one round-trip.

### 3. `TAGESNOTIZ` write API (`POST`, `PUT`, `DELETE /api/tagesnotizen`)

- Add `_owner_nutzer_id(con) -> Optional[int]` resolving `SELECT ID FROM NUTZER ORDER BY ID LIMIT 1` (note: `TAGESNOTIZ.NUTZER` references `NUTZER.ID`, whereas `SEILSCHAFT.PERSON_ID` references `PERSONEN.ID`).
- Add a focused schema check helper `_ensure_tagesnotiz_writable(con)` invoked inside `write_db()` for `TAGESNOTIZ` writes, verifying `TAGESNOTIZ` has a primary key and its `NUTZER` foreign key (returning HTTP 503 if missing), without changing `CORE_WRITABLE_TABLES` in `backup_db.py` so minimal test databases for other tables remain unaffected.
- Endpoints:
  - `POST /api/tagesnotizen` → HTTP 201, validates `DATUM` (`YYYY-MM-DD`), `PRIVAT`/`DRUCKEN` (`'F'`/`'T'`, default `'F'`), non-empty `TITEL` or `NOTIZ`, and resolved `NUTZER` (422 if missing); inserts row and returns it.
  - `PUT /api/tagesnotizen/{notiz_id}` → HTTP 200 (404 if not found), validates fields and updates `TITEL`, `NOTIZ`, `PRIVAT`, `DRUCKEN` (and `DATUM` if provided).
  - `DELETE /api/tagesnotizen/{notiz_id}` → HTTP 200 `{"deleted": {"TAGESNOTIZ": 1}}` (404 if not found).
- **Alternative considered**: Upsert keyed only by `DATUM` (`PUT /api/tagesnotizen/{datum}`). Rejected — RESTful `ID`-based endpoints match `gipfel`/`wege`/`begehungen`, avoid ambiguity if a migrated database ever has multiple notes on the same date, and stay clean for future multi-user support (#34).

### 4. Frontend routing, URL contract, and legacy compatibility

Register TanStack Router routes under `/begehungen`:
- `/begehungen`
- `/begehungen/$year`
- `/begehungen/$year/$month`
- `/begehungen/$year/$month/$day`

All four routes share `parseBegehungenSearch` (`person`, `all`, `view`, `jahr`, `page`, `beg`) and render `BegehungenView` with the active temporal selection derived from route params (`year`, `month`, `day`):
- **Default scope**: `onlyMine = search.all !== 1`. Unchecking *"Only my ascents"* sets `all: 1`; re-checking clears `all`.
- **Mode switching (`Tree | List`)**:
  - Switching from Tree on `/begehungen/2024/...` to `List` navigates to `/begehungen?view=list&jahr=2024` (carrying `person` and `all`).
  - Switching from List (`?view=list&jahr=2024`) back to `Tree` navigates to `/begehungen/2024` (or `/begehungen` if no year filter is set), carrying `person` and `all`.
- **Legacy `/begehungen?jahr=2024` deep links**:
  - When `/begehungen` is opened with `jahr` set and without `view=list`: if `page` is also set, treat as list mode; otherwise redirect (`replace: true`) to `/begehungen/$jahr` preserving `person`, `all`, and `beg` so bookmarks land directly in the new Year view without error.
- **Invalid path segments** (e.g. `/begehungen/2024/13` or `/begehungen/2024/02/31`): validated in a pure helper (`frontend/src/domain/temporal.ts`); invalid dates render a clear empty/not-found state in the detail pane without firing invalid API requests.

### 5. GitHub-style Year Calendar Heatmap (offline, zero dependencies)

Build a pure layout helper (`frontend/src/domain/heatmap.ts`) and lightweight `YearHeatmap.tsx` component:
- Builds a Monday-first calendar grid (`7` weekday rows × `52–53` week columns) covering `Jan 1` through `Dec 31` of `year`, padding leading/trailing out-of-year cells as empty placeholders.
- Computes 5 intensity levels (`0` for no ascents, `1..4` scaled smoothly from `1` up to `max(dayCount)` so both low-volume and high-volume years show clear visual contrast).
- Uses CSS custom properties (`tokens.css`) for the 5 fill colors so it fits the existing dark theme cleanly.
- Month column headers and weekday labels (`Mon`, `Wed`, `Fri`) are formatted via `Intl.DateTimeFormat(locale, ...)` for automatic German/English support.
- Active day cells are interactive `<button>` elements (or focusable SVG/HTML grid buttons) with accessible labels (`"<formatted date>: <N> ascents (<lead> lead, <follow> follow, <attempts> attempts)"`) that navigate to `/begehungen/$year/$month/$day` on click or keyboard activation.
- **Alternative considered**: Adding a third-party calendar heatmap npm package or Chart.js matrix plugin. Rejected — adds bundle/dependency weight and offline risk for a ~100-line deterministic pure-HTML/CSS grid component.

### 6. Stacked `BarChart` for `/statistik` (issue #13)

- Extend `frontend/src/components/BarChart.tsx` to accept either the existing `{ values, color }` props (backwards-compatible for single-series charts) or `{ datasets: { label: string; values: number[]; color: string }[]; stacked?: boolean }`.
- Register `Legend` from `chart.js` and display the legend whenever `datasets` has more than one series, with `scales.x.stacked = true` and `scales.y.stacked = true` when `stacked` is set.
- In `StatistikView.tsx`:
  - Add summary cards for Lead (`N_LEAD`), Follow (`N_FOLLOW`), and Attempts (`N_ATTEMPTS`) alongside successful Ascents (`N_BEGEHUNGEN`).
  - Render *Ascents per year* and *Grade distribution* as stacked Lead + Follow charts using distinct high-contrast theme colors.

## Risks / Trade-offs

- **FastAPI route shadowing between `/api/begehungen/tree` / `/api/begehungen/zeit/...` and `/api/begehungen/{beg_id}`** → Register all static `/api/begehungen/tree` and `/api/begehungen/zeit/...` endpoints strictly before `/api/begehungen/{beg_id}` and add explicit API tests covering all paths.
- **Performance of `only_mine=false` across 111 years and `N_NOTIZEN` subqueries** → Keep date filters sargable (`DATUM >= ? AND DATUM < ?`) so SQLite uses `idx_BEGEHUNGEN_DATUM`, and aggregate `TAGESNOTIZ` (tiny table, ~9 rows) by `DATUM` in a single CTE rather than correlated row-by-row subqueries.
- **Day-note mutation cache staleness across tree, month, and day views** → On `POST`/`PUT`/`DELETE /api/tagesnotizen`, invalidate `['begehungen', 'zeit']` and `['begehungen', 'tree']` in TanStack Query so day detail, month list, year heatmap indicators, and tree badges all update immediately.
- **Narrow viewport layout with Year heatmap** → Wrap the 53-column heatmap in a horizontally scrollable container (`overflow-x: auto`) so narrow screens and modal detail panels never clip or overflow the viewport.
- **Owner-less databases (`NUTZER` missing/empty)** → Consistent with `logbook-owner`, fall back to unscoped ascent browsing, hide the *"Only my ascents"* toggle and day-note edit controls, and report `N_LEAD = N_FOLLOW = N_ATTEMPTS = 0` with `N_OTHER = N_TOTAL` on temporal endpoints (while `/api/stats` keeps unscoped totals in `N_BEGEHUNGEN` / `N`).
