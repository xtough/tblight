# Proposal

## Why

Issue #23 is the next step toward maintaining a climbing logbook entirely in Tourenbuch light: geographic and temporal browsing exists, but hierarchy and ascent editing is still missing from those views. The prerequisite explorers (#2, #4), persons CRUD (#33), and read-detail parity (#30, #38, #53) have landed, allowing edit forms to build on the existing detail models without losing migrated metadata.

## What Changes

- Add country, region, area, and summit-group create/update/delete APIs and inline forms, including validated re-parenting and two-step dependency-aware deletion.
- Complete summit and route write payloads, including summit groups and closures, route guidebook metadata, and atomic replacement of all seven route attribute collections; expose the missing typed dropdown lookups and raw collection IDs needed for editing.
- Add ascent create/edit/delete from both route detail and temporal day detail, sharing one editor with historical numbering, participant notes, style-derived ascent grades with manual override, and date/rope-team quick helpers.
- Use existing `POSNR` columns as the default ordering wherever applicable, append newly created or re-parented items last, and persist accessible drag-and-drop reordering of geographic siblings, day ascents, and rope-team members. Countries and summit groups remain alphabetical because neither table has `POSNR`.
- Make empty hierarchy nodes reachable when no route-content filters are active, so a fresh database can be populated from the explorer; retain route-match pruning when filters are active.
- Preserve URL selection, browsing filters, responsive detail panes, existing API success/missing-ID contracts, and live owner counters; refresh affected caches after writes.
- No schema/migration changes, added ascent tree levels, persons CRUD duplication, TB5 editor, fuzzy-date editor, multi-pitch editor (#31), ranked partner picker (#3), or new statistics features (#5).

## Capabilities

### New Capabilities

- `entity-ordering`: Persisted sibling/day/participant ordering through existing `POSNR`, append-last placement, deterministic read ordering, and atomic scope-validated reorder operations.

### Modified Capabilities

- `write-api`: Upper hierarchy writes, complete lossless summit/route/ascent edits, lookup APIs, schema guards, re-parenting consistency, and safe cascading deletes.
- `web-ui`: In-place geographic and ascent CRUD, accessible drag-and-drop, quick logging, edit-ready detail metadata, and reachability of empty hierarchy nodes.

## Impact

- Backend: `app.py`, `api_models.py`, existing isolated `test_app_api.py` fixtures plus canonical-schema write/reorder tests; no dependency on Firebird or migration modules.
- Frontend: `frontend/src/api/{endpoints,queries,types}.ts`, geographic and temporal views/detail panels, shared form/confirmation/ordered-collection components, framework-free domain helpers, and typed DE/EN catalogs.
- Reuse React Aria Components' `useDragAndDrop`, Tree, and Table/ListBox support with TanStack Query mutations; no additional drag-and-drop or form library is planned. Generated OpenAPI/TypeScript files stay untracked.
- Default geographic/route ordering intentionally changes from name/grade-first to stored order; routes across multiple parents retain hierarchy grouping rather than comparing unrelated `POSNR` values globally. Existing read compatibility on minimal databases remains intact.
- Implementation will update runtime usage documentation, `CHANGELOG.md`, and `.github/development-journal.md`; this proposal PR changes planning artifacts only and does not close #23.
