# Proposal

## Why

`WegDetailPanel` and `/api/wege/{id}` currently surface only a fraction of the route metadata populated in `TB6.sqlite`, hiding thousands of real attributes that climbers rely on — including compass aspect (`4,147` routes), variant relationships (`2,166` routes), original non-Saxon grades inline in route lists (`1,554` routes), overall protection ratings (`1,272` routes), Standardführer/Kompaktführer guidebook ratings (`~1,000+` routes), sun/shade conditions (`593` routes), jump grades (`371` routes), personal notes (`168` routes), suitability hints (`129` routes), and active route closures (`27` routes). Delivering issue `#30` now brings `WEGE` read views to parity with Tourenbuch VI/VII and establishes the complete `WegDetail` read model required as a prerequisite before Hierarchy & Ascent CRUD (`#23`).

## What Changes

- **Backend `WEGE` Detail & List Read API (`app.py`, `api_models.py`)**:
  - Extend `WegDetail` and `_fetch_weg_detail()` to return all remaining populated `WEGE` metadata (defensively guarding optional lookup/join tables for minimal test fixtures and normalizing TB6 `0`-sentinel values to `null`):
    - Alternate name (`NAME2`), guidebook route number (`NR`), first-ascent text (`EB_TEXT`, `EBEG`), personal note (`NOTIZ`), closure status (`STATUS`, `STATUS_TEXT` when `STATUS > 0`), and flags (`B`, `X`, `PRIVAT`).
    - Jump grade (`GRDSP`, `GRDSP_TEXT` from `GRDSPRUNG`, treating `0` as unset) and overall protection rating (`SI`, `SI_AKZ`, `SI_TEXT` from `SI`, preserving `0` = `±` as a valid value).
    - Guidebook ratings: Standardführer (*Heini*: `A_HEINI`, `W_HEINI`, `W_HEINI_TEXT`, `GRDX_HEINI`..`GRDSP_HEINI` + resolved grade texts) and Kompaktführer (*KKF*: `A_KKF`, `W_KKF`, `W_KKF_TEXT`, `W_KKF_KLASSIKER`, `GRDX_KKF`..`GRDSP_KKF` + resolved grade texts).
    - Compass aspect (`AUSRICHTUNG`, `AUSRICHTUNG_HR`, `AUSRICHTUNG_TEXT`), additional route attribute tag lists (`lage` via `VL`/`LAGE`, `eignung` via `VE`/`E`, `info` via `VI`/`INFO`), and bidirectional variant links (`VAR_ZU` parent route summary `parent_weg` + direct child `varianten` list).
  - Extend `WegListItem` (`GET /api/wege`), `WegeTreeWegItem` (`GET /api/wege/tree?level=wege`), and `GipfelWeg` (`GET /api/gipfel/{id}`) with `GRDSP`, `GRDSP_TEXT`, and `GRDO` (and `STATUS` / `STATUS_TEXT` when closed) for inline route-row display.
- **Frontend `WegDetailPanel` & Inline Route Rows (`frontend/src/`)**:
  - Update `WegDetailPanel.tsx` to render populated metadata cleanly while hiding empty fields in read mode: alternate name, closure warning badge, notable/marked/private badges, jump grade, overall protection rating, first-ascent text, guidebook comparison section (*Standardführer* / *Kompaktführer*), compass aspect, `Lage` / `Eignung` / `Info` tags, clickable parent-route and child-variant links (updating `?sel=weg:<id>` in place), and personal `NOTIZ` (*Notizen*) section.
  - Display inline jump grades (`1 / V`, `2 / I`, or standalone jump grade `3`) and original grades (`IV [4-]`, `VI [6]`) in `WegeTree`, `WegeView` flat list, and `GipfelDetailPanel` route rows via a shared pure formatting helper.
  - Add German and English i18n keys in `de.ts` and `en.ts`.

## Capabilities

### New Capabilities
<!-- None: all new behaviors extend the existing web-ui capability. -->

### Modified Capabilities
- `web-ui`: Expand `WegDetailPanel` and `/api/wege/{id}` read metadata parity (`NAME2`, `GRDSP`, `SI`, `AUSRICHTUNG`, `VL`/`VE`/`VI`, `VAR_ZU` parent/variant navigation, `STATUS`, `NR`, `EB_TEXT`, `NOTIZ`, `B`/`X`/`PRIVAT`, and *Standardführer*/*Kompaktführer* guidebook ratings) and surface inline `GRDSP` and `GRDO` on route rows in tree, list, and summit detail views.

## Impact

- **Backend**: `api_models.py`, `app.py`, `test_app_api.py` (extended response models, defensive lookup joins, sentinel normalization, unit tests).
- **Frontend**: `frontend/src/api/types.ts`, `frontend/src/domain/format.ts` (+ tests), `frontend/src/components/Badges.tsx`, `frontend/src/views/WegDetailPanel.tsx`, `frontend/src/views/HierarchyDetailPane.tsx`, `frontend/src/views/WegeTree.tsx`, `frontend/src/views/WegeView.tsx`, `frontend/src/views/GipfelDetailPanel.tsx`, `frontend/src/i18n/de.ts`, `frontend/src/i18n/en.ts`, `frontend/src/test/fixtures.ts`, and view unit tests.
- **API Contract**: Re-exported OpenAPI 3.1 schema and regenerated TypeScript types via `openapi-typekit`.
- **Unblocks**: Issue `#23` (Hierarchy & Ascent CRUD — complete `WegDetail` read model for route edit forms).
- **Out of Scope**: Multi-pitch `MSL` (`#31`), Teufelsturm.de outbound links (`#37`), route write/edit forms (`#23`), and tree variant indentation / entity icons (`#29`).
