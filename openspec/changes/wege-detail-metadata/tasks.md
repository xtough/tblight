# Tasks

## 1. Backend `WEGE` Read Models & Queries

- [x] 1.1 Extend `api_models.py` with `WegLageTag`, `WegEignungTag`, `WegInfoTag`, and `WegVariantRef`; add all missing TB6 route metadata fields to `WegDetail` (`GRDSP`/`GRDSP_TEXT`, `SI`/`SI_AKZ`/`SI_TEXT`, `AUSRICHTUNG`/`AUSRICHTUNG_HR`/`AUSRICHTUNG_TEXT`, `STATUS`/`STATUS_TEXT`, `NR`, `EB_TEXT`, `EBEG`, `KEY_TT`, `W_HEINI`/`W_HEINI_TEXT`/`GRDX*_HEINI` + resolved texts, `W_KKF`/`W_KKF_TEXT`/`W_KKF_KLASSIKER`/`GRDX*_KKF` + resolved texts, `lage`, `eignung`, `info`, `parent_weg`, `varianten`) and add `GRDSP`, `GRDSP_TEXT`, `GRDO`, `STATUS`, `STATUS_TEXT` to `WegListItem`, `WegeTreeWegItem`, and `GipfelWeg`; verify `py scripts/export_openapi.py` exits 0 without schema errors.
- [x] 1.2 Update `_fetch_weg_detail()`, `get_wege()`, `get_wege_tree(level="wege")`, and `_fetch_gipfel_detail()` in `app.py` to resolve all new lookups and join tables defensively (checking `_existing_tables` and `_table_columns`), normalizing `0`-sentinels (`GRDSP`, `STATUS`, `W_HEINI`, `W_KKF`, guidebook `GRDX*`/`GRDSP*`) to `None` while preserving `SI = 0` (`±`); extend `test_app_api.py` with unit tests covering full route metadata, sentinel normalization (`0` vs `SI = 0`), bidirectional `VAR_ZU` parent/variant links, inline list/tree/summit fields, and minimal/legacy DB compatibility, and verify `py -m pytest test_app_api.py` passes.

## 2. Frontend API Types, Formatting Helpers & Localization

- [ ] 2.1 Re-export OpenAPI (`py scripts/export_openapi.py`) and run `npm --prefix frontend run codegen`, export `WegVariantRef` and tag aliases in `frontend/src/api/types.ts`, and update route fixtures in `frontend/src/test/fixtures.ts`; verify `npm --prefix frontend run typecheck` passes.
- [ ] 2.2 Add pure formatting helpers (`formatRouteGradeText`, `formatGuidebookSummary`) in `frontend/src/domain/format.ts` and a reusable `<RouteGrade>` badge component in `frontend/src/components/Badges.tsx` rendering jump grades (`2 / II`, standalone `3`) and bracketed original grades (`IV [4-]`, omitting duplicate `[IV]`); add unit tests in `frontend/src/domain/format.test.ts` and `frontend/src/components/components.test.tsx` and verify `npm --prefix frontend run test -- src/domain/format.test.ts src/components/components.test.tsx` passes.
- [ ] 2.3 Add German (`frontend/src/i18n/de.ts`) and English (`frontend/src/i18n/en.ts`) message keys for all new `WegDetailPanel` labels, badges, and sections (`Sprung`, `Sicherung`, `Erstbegehung`, `Führer-Nr.`, `Kletterführer`, `Standardführer`, `Kompaktführer`, `Klassiker`, `Ausrichtung`, `Lage`, `Eignung`, `Info`, `Variante zu`, `Varianten`, `bedeutend`, `markiert`, `privat`, `Notiz`); verify `npm --prefix frontend run test -- src/i18n/` and `typecheck` pass.

## 3. Frontend `WegDetailPanel` & Inline Route Rows

- [ ] 3.1 Update `WegDetailPanel.tsx` (+ CSS module as needed) and `HierarchyDetailPane.tsx` (passing `onSelectWeg={(wegId) => onSelect('weg', wegId)}`) to display populated `NAME2`, active closure warning badge, notable/marked/private badges, jump grade, overall protection rating, first-ascent text, guidebook number, *Standardführer*/*Kompaktführer* guidebook summary, compass aspect, `lage`/`eignung`/`info` tags, clickable `parent_weg` and `varianten` links, and `NOTIZ` while hiding empty fields in read mode.
- [ ] 3.2 Update `WegeTree.tsx`, `WegeView.tsx` (`WegeList`), and `GipfelDetailPanel.tsx` to render `<RouteGrade>` (inline `GRDSP` and `[GRDO]`); add thorough UI tests in `frontend/src/views/WegeView.test.tsx` and `frontend/src/views/HierarchyDetailPane.test.tsx` covering full route metadata display, hidden empty fields / zero sentinels, `SI = 0`, closure badge, clickable parent/variant navigation, and inline jump + original grades across tree, list, and summit detail; verify `npm --prefix frontend run test -- src/views/WegeView.test.tsx src/views/HierarchyDetailPane.test.tsx` passes.

## 4. End-to-End Verification & Documentation

- [ ] 4.1 Run full backend suite (`py -m pytest`) and full frontend checks (`npm --prefix frontend run typecheck`, `lint`, `test`, `build`), verifying zero errors and a clean `git status` with no tracked generated files.
- [ ] 4.2 Update `CHANGELOG.md` and `.github/development-journal.md` to document the `WEGE` detail & inline route metadata parity (`#30`).

## Workflow follow-up

- Rebase `feat/wege-detail-metadata` onto the latest `main` before finishing implementation and verify CI passes.
- Archive the `wege-detail-metadata` OpenSpec change after local testing and review.
