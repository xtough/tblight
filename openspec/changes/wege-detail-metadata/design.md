# Design

## Context

See `proposal.md` for motivation and scope.

Current state observed in `app.py`, `api_models.py`, `TB6.sqlite`, and `frontend/src/views/`:
- `_fetch_weg_detail()` already runs `SELECT w.*` from `WEGE` joined with `GRADE` (`GRDX`/`GRDXOU`/`GRDXRP`), `SKALEN`, and hierarchy ancestors, plus 4 tag tables (`VC`, `VS`, `VA`, `VN`) and `begehungen`. However, `WegDetail` in `api_models.py` strips unmodeled columns, so `GRDSP`, `SI`, `AUSRICHTUNG`, `NR`, `STATUS`, `EB_TEXT`, `EBEG`, `W_HEINI`/`W_KKF`, `GRDX*_HEINI`/`*_KKF`, and `KEY_TT` are dropped at serialization time, and `VL`, `VE`, `VI`, `VAR_ZU` parent, and child variants are never queried.
- `TB6.sqlite` uses `0` as an unset sentinel on several integer lookup columns (`GRDSPRUNG.ID = 0 -> NULL`, `WERTUNGHEINI.ID = 0 -> NULL`, `WERTUNGKKF` `0`, `STATUS.ID = 0 -> 'keine'`, `GRADE.GRDX = 0 -> NULL`), whereas **`SI = 0` is a valid real value** (`±` / `durchschnittlich gesichert`, 419 routes; only `NULL` is unset).
- Minimal test fixtures in `test_app_api.py` (e.g. `legacy_client` at line 265) omit optional lookup and join tables (`GRDSPRUNG`, `SI`, `AUSRICHTUNG`, `STATUS`, `WERTUNGHEINI`, `WERTUNGKKF`, `VL`/`LAGE`, `VE`/`E`, `VI`/`INFO`) and omit optional `WEGE` columns (`GRDSP`, `GRDO`, `STATUS`, `SI`, etc.).
- `WegDetailPanel` currently does not receive an `onSelectWeg` callback from `HierarchyDetailPane` (unlike `GipfelDetailPanel`, which receives `onOpenWeg`).

## Goals / Non-Goals

**Goals:**
- Surface every remaining populated TB6/TB7 `WEGE` metadata field in `WegDetail` and `WegDetailPanel` cleanly, hiding empty fields in read mode.
- Render inline jump grades (`GRDSP`) and original grades (`GRDO`) consistently across `WegeTree`, `WegeView` flat list, and `GipfelDetailPanel`.
- Preserve 100% compatibility with minimal/legacy SQLite test databases and keep the read model ready for `#23` edit forms.

**Non-Goals:**
- Editing or write payload changes for `WEGE` (owned by `#23`).
- Multi-pitch `MSL` fields (owned by `#31`).
- Outbound `teufelsturm.de` links via `KEY_TT` (owned by `#37`; we include `KEY_TT: Optional[int] = None` on `WegDetail` so `#37` needs zero schema changes).
- Tree variant indentation and entity icons (owned by `#29`).

## Decisions

### 1. Explicit Sentinel Normalization in Backend Read Queries
- **Decision**: Normalize TB6 `0`-sentinels consistently on the backend so frontend components never need sentinel checks:
  - `GRDSP_TEXT`: join `GRDSPRUNG` only when `w.GRDSP > 0` (returns `None` for `NULL` or `0`).
  - `STATUS_TEXT`: join `STATUS` only when `w.STATUS > 0` (returns `None` for `NULL` or `0` = `'keine'`).
  - `W_HEINI_TEXT`: join `WERTUNGHEINI` only when `w.W_HEINI > 0`; `W_KKF_TEXT` + `W_KKF_KLASSIKER` (`bool(wk.K == 'T')`): join `WERTUNGKKF` only when `w.W_KKF > 0`.
  - Guidebook grade texts (`GRAD_HEINI_TEXT`, `GRAD_OU_HEINI_TEXT`, `GRAD_RP_HEINI_TEXT`, `GRDSP_HEINI_TEXT`, and `*_KKF_*`): resolve via `GRADE` / `GRDSPRUNG` treating `<= 0` as `None`.
  - **`SI` (`SI_AKZ`, `SI_TEXT`)**: join `SI` whenever `w.SI IS NOT NULL` (explicitly preserving `0` -> `'±'`, `'durchschnittlich gesichert'`).
  - Keep raw integer FK columns (`GRDSP`, `SI`, `AUSRICHTUNG`, `STATUS`, `W_HEINI`, `W_KKF`, `GRDX*_HEINI`, `GRDX*_KKF`, `KEY_TT`) on `WegDetail` alongside resolved text fields so `#23` edit forms can pre-fill dropdowns directly without a second fetch!
- **Alternatives considered**:
  - Returning only resolved text strings without raw FK IDs: Rejected because `#23` edit forms need the exact FK IDs from `WegDetail`.

### 2. Defensive Optional-Table & Column Queries for Minimal Fixtures
- **Decision**: Inspect `_existing_tables(con)` and `_table_columns(con, "WEGE")` in `_fetch_weg_detail()`, `get_wege()`, `get_wege_tree(level="wege")`, and `_fetch_gipfel_detail()`:
  - Only join `GRDSPRUNG`, `SI`, `AUSRICHTUNG`, `STATUS`, `WERTUNGHEINI`, `WERTUNGKKF` when both the lookup table and the `WEGE` column exist; otherwise emit `NULL`.
  - Only query `VL`/`LAGE`, `VE`/`E`, `VI`/`INFO` when both tables exist; otherwise return `[]`.
  - Only query `parent_weg` and `varianten` when `VAR_ZU` column exists on `WEGE`; otherwise return `None` and `[]`.
  - Extend `test_app_api.py`'s primary constrained `SCHEMA_SQL` with the canonical lookup/join tables (`GRDSPRUNG`, `SI`, `AUSRICHTUNG`, `STATUS`, `WERTUNGHEINI`, `WERTUNGKKF`, `LAGE`, `E`, `INFO`, `VL`, `VE`, `VI`) and `WEGE` columns so full metadata tests run against the standard fixture, while existing minimal/legacy fixtures stay untouched and green.
- **Alternatives considered**:
  - Rewriting all minimal legacy fixtures in `test_app_api.py`: Rejected — defensive queries also protect against older partial SQLite databases in the wild.

### 3. Bidirectional Variant Summary Model (`WegVariantRef`)
- **Decision**: Add a lightweight `WegVariantRef` Pydantic model (`ID`, `WEG`, `GRDX`, `GRAD_TEXT`, `GRDSP`, `GRDSP_TEXT`, `GRDO`) used for both `parent_weg: Optional[WegVariantRef]` (from `WEGE.VAR_ZU`) and `varianten: list[WegVariantRef]` (ordered by `POSNR, GRDX, WEG`, excluding self-loops `w.ID != weg_id`).
- Wire an optional `onSelectWeg?: (wegId: number) => void` prop into `WegDetailPanel` (passed from `HierarchyDetailPane` as `(wegId) => onSelect('weg', wegId)`). Clicking `parent_weg` or any item in `varianten` calls `onSelectWeg(id)` (falling back to `navigate({ to: '/wege', search: { sel: formatNodeKey('weg', id) } })` when rendered standalone).

### 4. Shared Pure Inline Grade Formatting Helper
- **Decision**: Add a pure helper `formatRouteGradeDisplay` (and `<RouteGrade>` or extended `<Grade>` props) in `frontend/src/domain/format.ts` + `frontend/src/components/Badges.tsx`:
  - Combines jump grade and Saxon base grade cleanly:
    - `GRDSP_TEXT` + `GRAD_TEXT` -> `${GRDSP_TEXT} / ${GRAD_TEXT}` (e.g. `2 / II`, `1 / V`)
    - `GRDSP_TEXT` only (when `GRAD_TEXT` is null, e.g. pure jump route) -> `${GRDSP_TEXT}` (e.g. `3`)
    - `GRAD_TEXT` only -> `${GRAD_TEXT}` (unchanged)
  - Appends `[GRDO]` as a compact muted suffix whenever `GRDO?.trim()` is non-empty and differs from `GRAD_TEXT?.trim()` (e.g. `IV [4-]`, `VI [6]`), avoiding redundant `VI [VI]`.
  - Used consistently in `WegeTree.tsx`, `WegeView.tsx` (`WegeList`), and `GipfelDetailPanel.tsx`.

### 5. Clean Read-Mode Layout in `WegDetailPanel`
- **Decision**: Preserve the minimalist vertical rhythm of `WegDetailPanel`:
  - Header subtitle: show `NAME2` (if present) on its own line above the geographic breadcrumb, plus a compact badge strip at the top of the body ONLY when at least one of `STATUS_TEXT` (closure warning styling), `B === 'T'` (*bedeutend*), `X === 'T'` (*markiert*), or `PRIVAT === 'T'` (*privat*) is active.
  - **Rating section**: add `Sprung` (`GRDSP_TEXT`), `Sicherung` (`SI_AKZ` + `SI_TEXT`), `Erstbegehung` (`EB_TEXT`), and `Führer-Nr.` (`NR`) rows ONLY when populated.
  - **Guidebooks (`Kletterführer`) section**: render ONLY when any Heini or KKF field is active (`A_* === 'T'`, `W_*_TEXT`, or any `GRAD*_HEINI`/`*_KKF` text); display a compact single-line summary per guidebook (e.g. `! · ** · VIIb (VIIc) RP VIIIa`).
  - **Character & Info section**: show `Ausrichtung` (`HR` + `HRTEXT`) and group `charakter`, `sicherung`, `anforderung`, `neigung`, `lage`, `eignung`, `info` cleanly (omitting empty groups; hiding the entire section only if all are empty).
  - **Variants section**: render ONLY when `parent_weg` or `varianten.length > 0` with clickable route links.
  - **Text sections**: keep `Wegverlauf` (`BESCHREIBUNG`), `Schlüsselstelle` (`CRUX`), `Tipp` (`TIPP`), and add **`Notiz` (`NOTIZ`)** when populated.

## Risks / Trade-offs

- **[Risk] Adding ~20 fields to `WegDetail` could slow down `_fetch_weg_detail()`** → **Mitigation**: All new scalar lookups are primary-key `LEFT JOIN`s on tiny static lookup tables (3–25 rows), and `VL`/`VE`/`VI`/`VAR_ZU` already have dedicated secondary indexes (`idx_VL_WEG_ID`, `idx_VE_WEG_ID`, `idx_VI_WEG_ID`, `idx_WEGE_VAR_ZU` from `#26` / `schema/schema.sql`), keeping query time sub-millisecond.
- **[Risk] Guidebook grade string formatting can look noisy if every null sub-grade shows `–`** → **Mitigation**: Format each guidebook line concisely by omitting empty sub-grades (e.g. `VIIa`, `VIIa (VIIb) RP VIIc`, `! · * · VIIb`), verified with unit tests covering all combinations.
- **[Risk] `WegeTree` and `WegeList` test fixtures (`frontend/src/test/fixtures.ts`) must carry the new fields** → **Mitigation**: Keep `GRDSP`, `GRDSP_TEXT`, `GRDO`, `STATUS`, `STATUS_TEXT` nullable on list/tree/detail items and update `fixtures.ts` in the same task group as codegen.

## Migration Plan

- Zero database or schema migration needed — all columns, lookup tables, and secondary indexes already exist in both migrated `TB6.sqlite` and `schema/schema.sql` / `schema/seed_reference.sql`.
- Re-export OpenAPI (`py scripts/export_openapi.py`) and regenerate frontend types (`npm --prefix frontend run codegen`).
