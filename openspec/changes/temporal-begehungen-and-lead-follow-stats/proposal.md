# Proposal

## Why

Ascents in `/begehungen` can currently only be browsed as a flat paginated table filtered by person or year, making it hard to revisit climbing seasons, months, and individual climbing days or read and maintain personal day notes (`TAGESNOTIZ`) (issue #4). At the same time, neither `/begehungen` nor `/statistik` distinguishes between the logbook owner's lead ascents, follow ascents, and attempts, even though `SEILSCHAFT` and `BEGART.V` already capture every role (issue #13). Addressing both together establishes a single live SQL classification rule for lead, follow, and attempt counts across chronological browsing and statistics.

## What Changes

- **Temporal drill-down under `/begehungen` (issue #4)**:
  - Add path-addressable routes `/begehungen`, `/begehungen/$year`, `/begehungen/$year/$month`, and `/begehungen/$year/$month/$day`, preserving `?beg=<id>` for ascent detail, `?person=<id>` across views, and `?view=list` (+ `?jahr=`, `?page=`) for the existing flat paginated list (keeping legacy `/begehungen?jahr=<year>` deep links functional).
  - Mirror `/wege`'s layout: a 3-level lazy collapsible tree (`Year -> Month -> Day`) on the left, an interactive breadcrumb trail (`All > Year > Month > Day`), and a responsive split detail pane on the right (inline on wide viewports, slide-over modal on narrow viewports).
  - Add an optional *"Only my ascents"* (`Nur meine Begehungen`) toggle in `/begehungen` (enabled by default in both Tree and List modes). Turning it off (`?all=1`) includes non-owner/historical records across all years, visibly marked as non-owner (`fremd` / `foreign`).
  - Add a **GitHub-style calendar heatmap** on the Year detail pane (52/53 weeks x 7 weekdays, color intensity by daily ascent count, hover tooltip, clicking an active day opens `/begehungen/$year/$month/$day`) alongside year summary figures and clickable months.
  - Display a Month detail pane with summary figures and clickable days (showing area/summit context and day-note indicator).
  - Display a Day detail pane with summary figures, an **editable `TAGESNOTIZ` section** (create, edit, and delete title, note text, and private flag), and a flat chronological ascent list ordered by `BEGEHUNGEN.POSNR` (`NULL`s last), then `ID`.
  - Format localized month and weekday names in German and English using standard `Intl.DateTimeFormat` without relying on the German-only `MONATSNAMEN` table.
- **Backend temporal read endpoints and `TAGESNOTIZ` write endpoints**:
  - Add lazy temporal tree and detail endpoints under `/api/begehungen/tree` and `/api/begehungen/zeit/...` (year, month, day, including daily counts for the year heatmap and day notes for the day view) and extend `GET /api/begehungen` with `only_mine` (default `true`), `EIGENE` flag, and owner role metadata.
  - Add `POST /api/tagesnotizen`, `PUT /api/tagesnotizen/{notiz_id}`, and `DELETE /api/tagesnotizen/{notiz_id}` to create, edit, and delete day notes for the active `NUTZER`, guarded by SQLite schema-integrity verification and `YYYY-MM-DD` date validation.
- **Lead / Follow / Attempts split across temporal counts and statistics (issue #13)**:
  - Compute lead (`VERSUCH='F'` and `BEGART.V='T'`), follow (`VERSUCH='F'` and `BEGART.V='F'`), and attempt (`VERSUCH='T'`) counts live from `SEILSCHAFT` joined to `BEGART` (never reading stale `COUNT_GIPFELBEST`), plus `N_OTHER` for non-owner ascents when `only_mine=false`.
  - Expose lead, follow, and attempt counts on temporal buckets and in `GET /api/stats` (`summary` gains `N_LEAD`, `N_FOLLOW`, `N_ATTEMPTS`; `per_year` and `grade_dist` gain `N_LEAD` and `N_FOLLOW` while retaining `N`).
  - Update `/statistik` to display Lead, Follow, and Attempts summary figures alongside the successful ascent total and render stacked Lead + Follow bar charts (with legend) for *Ascents per year* and *Grade distribution*. Ascent-grade (`GRDXBEG`) distribution remains out of scope (tracked in issue #5).

## Capabilities

### New Capabilities

- *(None — all requirements extend existing durable capabilities.)*

### Modified Capabilities

- `web-ui`: Add temporal Year -> Month -> Day drill-down under `/begehungen` with path URLs, lazy tree, interactive breadcrumb, responsive split detail pane, year calendar heatmap, editable `TAGESNOTIZ` UI, optional owner-only toggle (default on), `POSNR` chronological day ordering, and Lead / Follow / Attempts split in temporal counts and `/statistik`.
- `write-api`: Add create, update, and delete endpoints for `TAGESNOTIZ` day notes scoped to the active `NUTZER` with schema-integrity checks and date validation.

## Impact

- **Backend**: `app.py` (shared owner role classification SQL helper, temporal tree/detail read endpoints, `only_mine` on `GET /api/begehungen`, lead/follow/attempt fields on `GET /api/stats`, `/api/tagesnotizen` CRUD endpoints) and `test_app_api.py`.
- **Frontend**: `frontend/src/router.tsx`, `frontend/src/domain/search.ts`, new temporal domain/view/component modules (`BegehungenView.tsx`, lazy temporal tree, temporal detail panes, `YearHeatmap`, `TagesnotizEditor`), `frontend/src/components/BarChart.tsx`, `frontend/src/views/StatistikView.tsx`, `frontend/src/api/{types,endpoints,queries}.ts`, `frontend/src/i18n/{de,en}.ts`, and Vitest suites.
- **Database & Migration**: No schema or migration changes required. `TB6.sqlite` already contains `TAGESNOTIZ` with primary/foreign key constraints, `BEGART.V`, `BEGEHUNGEN.POSNR`, and secondary indexes `idx_BEGEHUNGEN_DATUM` and `idx_SEILSCHAFT_PERSON_ID_VERSUCH_BEGEHUNG_ID`.
- **Dependencies**: None — heatmap uses lightweight SVG/CSS and stacked charts use the existing `chart.js` dependency, preserving full offline operation.
