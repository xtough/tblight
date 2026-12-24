# Tasks

## 1. Backend route detail grade & scale resolution

- [ ] 1.1 In `app.py`, update `_fetch_weg_detail()` to add `LEFT JOIN GRADE gou ON gou.GRDX = w.GRDXOU`, `LEFT JOIN GRADE grp ON grp.GRDX = w.GRDXRP`, and `LEFT JOIN SKALEN sk ON sk.ID = ge.SKALA`, selecting `gou.GRDR as GRAD_OU_TEXT`, `grp.GRDR as GRAD_RP_TEXT`, `sk.SKALA as SKALA`, and `sk.AKZ as SKALA_AKZ` alongside `w.*` and `g.GRDR as GRAD_TEXT`. Verify that `GET /api/wege/{id}`, `POST /api/wege`, and `PUT /api/wege/{id}` return all resolved fields.
- [ ] 1.2 In `test_app_api.py`, extend `CONSTRAINED_SCHEMA` and `SEED_SQL` with `SKALEN`, `GEBIETE.SKALA`, `WEGE.GRDO`, and `GRADE(0, NULL, NULL)` (matching `TB6.sqlite`), and add tests covering: (a) `GET /api/wege/{id}` returning `GRAD_TEXT`, `GRAD_OU_TEXT`, and `GRAD_RP_TEXT` when set; (b) `None` for both texts when `GRDXOU`/`GRDXRP` are unset or `0`; (c) `GRDO`, `SKALA`, and `SKALA_AKZ` present for a scaled area and `None` when `GEBIETE.SKALA` is unset or unnamed; (d) `POST /api/wege` and `PUT /api/wege/{id}` returning resolved `GRAD_OU_TEXT` and `GRAD_RP_TEXT`. Verify by running `pytest test_app_api.py`.

## 2. Frontend route detail labels and original grade display

- [ ] 2.1 In `frontend/src/api/types.ts`, add optional `GRDO?: string | null`, `SKALA?: string | null`, and `SKALA_AKZ?: string | null` fields to `WegDetail`. In `frontend/src/i18n/de.ts` and `frontend/src/i18n/en.ts`, replace `weg.onsight` with `weg.withoutSupport` (`'Ohne Unterstützung (o.U.)'` / `'Without support (o.U.)'`) and add `weg.originalGrade` (`'Originalgrad'` / `'Original grade'`). Verify with `npm run typecheck` in `frontend/`.
- [ ] 2.2 In `frontend/src/views/WegDetailPanel.tsx`, update `ratingItems()` to use `t('weg.withoutSupport')` for `GRAD_OU_TEXT` and render a `t('weg.originalGrade')` row when `weg.GRDO?.trim()` is non-empty, displaying `<Grade grdx={null} text={grdo} />` with ` ({scale})` when `SKALA` (or fallback `SKALA_AKZ`) is non-empty. Update `frontend/src/test/fixtures.ts` and `frontend/src/views/WegeView.test.tsx` to assert `o.U.`, `Rotpunkt` / `Redpoint`, and `Originalgrad` / `Original grade` (both with a named scale and without one) in German and English, and confirm "Onsight" no longer appears in route detail. Verify by running `npm run typecheck`, `npm run lint`, `npm test`, and `npm run build` in `frontend/`.

## 3. Documentation

- [ ] 3.1 Update `.github/development-journal.md` to document the TB6 Saxon grading model (`GRDX` = `a.f.`, `GRDXOU` = `o.U.`, `GRDXRP` = `RP` / `o.s.` / `flash`, plus `GRDO` + `GEBIETE.SKALA` → `SKALEN`) and remove the resolved `#17` item from the "Legacy quirks kept on purpose" list; add a `### Fixed` entry to `CHANGELOG.md` describing the corrected route detail grades and original grade display. Verify both files read accurately and follow Keep a Changelog format.

## Workflow follow-up

- Run `openspec archive fix-weg-detail-grade-texts` (syncing the `web-ui` spec delta) once implementation is verified.
- Rebase branch `fix/weg-detail-grade-texts` onto latest `main`, push to `origin` as `xtough`, and open a PR referencing `Closes #17`.
