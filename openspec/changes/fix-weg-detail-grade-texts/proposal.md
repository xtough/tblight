# Proposal

## Why

Opening a route's detail panel never displays its `GRDXOU` or `GRDXRP` grades (GitHub issue #17), because `GET /api/wege/{id}` (`_fetch_weg_detail()`) only resolves the base grade text (`GRAD_TEXT`) and omits `GRAD_OU_TEXT` and `GRAD_RP_TEXT`.

Fixing this also surfaced a domain-semantic error in the existing UI, i18n catalogs, specs, and issue description: `GRDXOU` was mislabeled as "Onsight". In Tourenbuch VI, a route carries up to three grades in the Saxon scale — base `a.f.` (*alles frei*, `GRDX`), unsupported `o.U.` (*ohne Unterstützung*, `GRDXOU`), and redpoint `RP` (*Rotpunkt*, `GRDXRP`, which also applies to *onsight* and *flash* ascents) — plus an optional original grade string (`GRDO`) in the area's native grading scale (`GEBIETE.SKALA` → `SKALEN`). Showing `GRAD_OU_TEXT` under the label "Onsight" would display misleading climbing information.

## What Changes

- **Backend (`app.py`)**:
  - Resolve `GRAD_OU_TEXT` (`GRDXOU`) and `GRAD_RP_TEXT` (`GRDXRP`) via `LEFT JOIN GRADE` in `_fetch_weg_detail()`, matching `GET /api/wege` (returning `null` when unset or `0`). Because `POST /api/wege` and `PUT /api/wege/{id}` also return `_fetch_weg_detail()`, created and updated routes include both texts as well.
  - Join `SKALEN` via `GEBIETE.SKALA` in `_fetch_weg_detail()` and expose `SKALA` and `SKALA_AKZ` alongside `w.GRDO` (already selected via `w.*`).
- **Frontend (`WegDetailPanel.tsx`, `frontend/src/i18n/{de,en}.ts`, `frontend/src/api/types.ts`)**:
  - Replace the incorrect `weg.onsight` label with `weg.withoutSupport`: `"Ohne Unterstützung (o.U.)"` (DE) / `"Without support (o.U.)"` (EN). Keep base `"Grad"` / `"Grade"` and `"Rotpunkt"` / `"Redpoint"`.
  - Add an `"Originalgrad"` / `"Original grade"` row (`weg.originalGrade`) in the rating section when `GRDO` is non-empty, appending the area's scale name (`SKALA`, falling back to `SKALA_AKZ`) in parentheses when present.
- **Tests & Documentation**:
  - Add backend tests in `test_app_api.py` covering `GRAD_OU_TEXT`, `GRAD_RP_TEXT` (set, unset/`null`, and `0`), and `GRDO` + `SKALA` / `SKALA_AKZ` (with and without scale).
  - Update frontend fixtures and `WegeView.test.tsx` to cover `o.U.`, `RP`, and `Originalgrad` / `Original grade` in both German and English.
  - Document the TB6 Saxon grading model and remove the resolved #17 item from `.github/development-journal.md`; record the fix in `CHANGELOG.md`.

## Capabilities

### New Capabilities

_(none)_

### Modified Capabilities

- `web-ui`: correct the route detail grade semantics from "onsight/redpoint" to Saxon base (`a.f.`), unsupported (`o.U.`), redpoint (`RP`), and original grade with area scale; require the route detail endpoint to return resolved `GRAD_OU_TEXT`, `GRAD_RP_TEXT`, `GRDO`, and scale fields.

## Impact

- `app.py`: `_fetch_weg_detail()` (used by `GET /api/wege/{id}`, `POST /api/wege`, and `PUT /api/wege/{id}`).
- `test_app_api.py`: add `SKALEN` table, `GEBIETE.SKALA`, and `WEGE.GRDO` to `CONSTRAINED_SCHEMA`, plus route detail grade tests.
- `frontend/src/api/types.ts`, `frontend/src/i18n/de.ts`, `frontend/src/i18n/en.ts`, `frontend/src/views/WegDetailPanel.tsx`, `frontend/src/test/fixtures.ts`, `frontend/src/views/WegeView.test.tsx`.
- `.github/development-journal.md` and `CHANGELOG.md`.
- No database schema or migration changes. `TB6.sqlite` remains the sole contract.
