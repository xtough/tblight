# Tasks

## 1. Return onsight and redpoint grade texts in route detail

- [ ] 1.1 In `app.py`, update `_fetch_weg_detail()` to add `LEFT JOIN GRADE gou ON gou.GRDX = w.GRDXOU` and `LEFT JOIN GRADE grp ON grp.GRDX = w.GRDXRP` and select `gou.GRDR as GRAD_OU_TEXT` and `grp.GRDR as GRAD_RP_TEXT` alongside `g.GRDR as GRAD_TEXT`, matching `GET /api/wege`. Verify that `GET /api/wege/{id}`, `POST /api/wege`, and `PUT /api/wege/{id}` return both text fields (or `None` when `GRDXOU`/`GRDXRP` are unset).
- [ ] 1.2 In `test_app_api.py`, add tests asserting that `GET /api/wege/{id}` (as well as `POST /api/wege` and `PUT /api/wege/{id}`) returns the resolved `GRAD_OU_TEXT` and `GRAD_RP_TEXT` for a route with `GRDXOU` and `GRDXRP` set, and `None` for a route without them. Verify by running `pytest test_app_api.py` and confirming all backend tests pass.
- [ ] 1.3 Update `.github/development-journal.md` to remove the resolved `#17` item from the "Legacy quirks kept on purpose" list and add a `### Fixed` entry to `CHANGELOG.md` describing that route details now display onsight and redpoint grades. Verify both files read accurately and follow Keep a Changelog format.

## Workflow follow-up

- Run `openspec archive fix-weg-detail-grade-texts` (syncing the `web-ui` spec delta) once implementation is verified.
- Rebase branch `fix/weg-detail-grade-texts` onto latest `main`, push to `origin` as `xtough`, and open a PR referencing `Closes #17`.
