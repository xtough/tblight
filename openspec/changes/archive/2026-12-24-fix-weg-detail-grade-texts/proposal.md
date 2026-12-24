# Proposal

## Why

1. **Missing and mislabeled route grades (issue #17)**: Opening a route's detail panel never shows its `GRDXOU` or `GRDXRP` grades because `GET /api/wege/{id}` (`_fetch_weg_detail()`) only resolves `GRAD_TEXT`. Worse, the existing UI, i18n catalogs, specs, and issue description mislabeled `GRDXOU` as "Onsight". In Tourenbuch VI, a route carries up to three grades in the Saxon scale — base `a.f.` (*alles frei*, `GRDX`), unsupported `o.U.` (*ohne Unterstützung*, `GRDXOU`), and redpoint `RP` (*Rotpunkt*, `GRDXRP`, shared with *onsight* and *flash*) — plus an optional original grade (`GRDO`) in the area's native scale (`GEBIETE.SKALA` → `SKALEN`).
2. **Broken route quality scale and missing list rating (issue #16)**: `WEGE.QW` values `0` and `1` both rendered as three stars (`★★★☆`) in `format.ts`, deviating from TB6's own `Q` table (`-2..3`: `--`, `-`, `~`, `*`, `**`, `***`). Furthermore, route quality was shown only in `WegDetailPanel`, not in the `Wege` list.
3. **Flat route browsing without geographic hierarchy**: `WegeView` only lets users filter by `Gebiet` and browse a flat paginated table of 16,261 routes, ignoring the full TB6 hierarchy (`LAND → REGIONEN → GEBIETE → [GIPFELGRUPPEN] → GIPFEL → WEGE`).

## What Changes

- **Backend (`app.py`)**:
  - In `_fetch_weg_detail()` (used by `GET /api/wege/{id}`, `POST /api/wege`, and `PUT /api/wege/{id}`), resolve `GRAD_OU_TEXT` (`GRDXOU`), `GRAD_RP_TEXT` (`GRDXRP`), and area scale (`SKALA`, `SKALA_AKZ` via `GEBIETE.SKALA` → `SKALEN`) alongside `w.*` (which includes `GRDO`).
  - Add `GET /api/laender` returning countries that have at least one region; add `LAND_ID` (and optional `land_id` filter) to `GET /api/regionen` and `GET /api/gebiete`.
  - Extend `GET /api/wege` with `land_id`, `region_id`, and `gruppe_id` filters, return `LAND_ID`, `LAND`, `REGION_ID`, `REGION`, `GRUPPE_ID`, `GRUPPE`, and order by `Land → Region → Gebiet → [Gipfelgruppe] → Gipfel → Grad → Weg`.
  - Add `GET /api/wege/tree` to lazily serve one hierarchy level at a time (`land`, `region`, `gebiet`, `gebiet_children` returning both `GIPFELGRUPPEN` and ungrouped `GIPFEL`, `gruppe_gipfel`, and `wege`) with active filter pruning and matching route counts.
- **Frontend**:
  - **Route detail & i18n**: Replace `weg.onsight` with `weg.withoutSupport` (`"Ohne Unterstützung (o.U.)"` / `"Without support (o.U.)"`), add `weg.originalGrade` (`"Originalgrad"` / `"Original grade"`) rendering `GRDO` with its area scale when present.
  - **TB6 quality scale (`QW`)**: Align `format.ts` with TB6's `Q` table (`-2`: `--`, `-1`: `-`, `0`: `~` *normal*, `1`: `★`, `2`: `★★`, `3`: `★★★`) via `qualitySymbol()` and `qualityLabel()`. Display route quality in `WegDetailPanel`, the `Wege` flat table, and route rows in the `Wege` tree.
  - **`Wege` hierarchy & filters**: Add cascading `Land → Region → Gebiet` filters (URL params `land`, `region`, `gebiet`), a `Tree | List` view toggle (`view` URL param, defaulting to `tree`, keeping deep links with `page` backward-compatible), and a lazy collapsible tree component built with `react-aria-components` `Tree` and TanStack Query.
- **Tests & Documentation**:
  - Update `test_app_api.py` schema/seed with `SKALEN`, `GIPFELGRUPPEN`, `GEBIETE.SKALA`, `GIPFEL.GRUPPE_ID`, `WEGE.GRDO`, `GRADE(0, NULL, NULL)` and add tests for detail grades/scale, `/api/laender`, `/api/wege` hierarchy filters, and `/api/wege/tree`.
  - Update frontend unit and view tests (`format.test.ts`, `search.test.ts`, `WegeView.test.tsx`).
  - Update `.github/development-journal.md` (document TB6 grading/quality model and lazy tree; remove resolved #16 and #17 quirks) and `CHANGELOG.md`.

## Capabilities

### New Capabilities

_(none)_

### Modified Capabilities

- `web-ui`: extend the route browsing view with a lazy collapsible `Land → Region → Gebiet → [Gipfelgruppe] → Gipfel → Wege` tree alongside the flat paginated list, cascading `Land`/`Region`/`Gebiet` filters, distinct monotonic TB6 route quality symbols across list/tree/detail, corrected Saxon `a.f.`/`o.U.`/`RP` grade semantics, and original grade (`GRDO`) with area scale in route detail.

## Impact

- `app.py`, `test_app_api.py`
- `frontend/src/api/{types,endpoints,queries}.ts`
- `frontend/src/domain/{format,search}.ts` and their tests
- `frontend/src/i18n/{de,en}.ts`
- `frontend/src/views/{WegeView,WegeTree,WegDetailPanel}.tsx`, `WegeTree.module.css`, `frontend/src/test/fixtures.ts`, `frontend/src/views/WegeView.test.tsx`
- `.github/development-journal.md`, `CHANGELOG.md`
- No database schema or migration changes. `TB6.sqlite` remains the sole contract.
