# Tasks

Implementation only starts after leaving Explore. Use isolated fixtures, never write the repository logbook, and commit each logical implementation step with its tests and relevant documentation. Keep runtime changelog and development-journal entries current as features land.

## 1. Lossless detail and UIAA lookup

- [x] 1.1 Add typed MSL detail states/records and resolved route type in `api_models.py`; implement schema-aware detail reads and UIAA label resolution. Verify isolated API tests for unavailable/absent/single/conflict states, sparse rows, unknown grades, A0, partial columns, and HTTP 200 `{}` missing IDs.
- [x] 1.2 Implement typed `GET /api/gradeuiaa` with deterministic ordering and optional-lookup resilience. Verify canonical seed mappings 14/15/16, missing lookup tests, and offline OpenAPI export without a database/server.
- [x] 1.3 Document delivered MSL read states/fields and UIAA lookup in `README.md`, recording implemented behavior separately from pending UI/writes; verify examples against API tests and update the development journal.

## 2. Atomic MSL route writes

- [x] 2.1 Add nested presence-aware MSL payload handling inside route POST/PUT transactions, preserving type independence, row IDs/APUNKT, omission, nullable subfield clears, and explicit removal. Verify create/update/empty-object/remove/no-op tests and full rollback of route/attributes/MSL on injected persistence failure or duplicate conflict.
- [x] 2.2 Validate edited positive integer pitches/meters, decimal-hour text, UIAA references, and nullable aid 0..5; preserve unchanged legacy values. Verify zero/fraction/bool/overflow rejection, comma/dot/blank/negative/nonfinite times, unknown changed versus unchanged grades, A0, and no normalization on unrelated edits.
- [x] 2.3 Apply affected MSL schema/lookup guards without disabling ordinary route edits. Verify canonical/minimal/partial/legacy fixtures, HTTP 503 for unsupported supplied mutations, and byte-for-value preservation of MSL/source metadata after route name edits, attribute edits, and re-parenting.
- [x] 2.4 Document atomic MSL payload semantics, validation, type independence, and error statuses with tested examples; add user-facing changelog and journal entries for delivered API behavior.

## 3. Manual duplicate resolution and safe deletion

- [x] 3.1 Implement typed route-scoped selected-duplicate DELETE with same-transaction ownership/cardinality checks and standard deleted counts. Verify exactly-one-row deletion, preserved surviving records/type/ascents, missing/mismatched IDs, stale conflict refusal, partial-schema rejection, and unsupported-FK rollback.
- [x] 3.2 Retain/extend existing route and hierarchy MSL deletion regressions for type-0 and type-10 routes, duplicate rows, warning counts, confirmation, and unrelated-data preservation. Verify unsupported nonempty SL/SLBEGEHUNGEN dependencies refuse/roll back even with force, without introducing legacy cascades.
- [x] 3.3 Document selected-row resolution, irreversible deletion/backup guidance, and the supported-versus-legacy cascade boundary; verify documented statuses against tests and update changelog/journal for delivered behavior.

## 4. Set-based inline metadata

- [x] 4.1 Add schema-aware grouped MSL summaries and typed fields to route list/tree/summit and ascent flat/day/detail responses. Verify all classification combinations, absent/partial schema, empty records, duplicate conflicts with null totals, stable route/ascent counts, filtering, ordering, and pagination.
- [x] 4.2 Verify summary reads have bounded query count independent of displayed rows and use no detail query per row; test a multi-row fixture plus duplicate MSL data, documenting the shared summary decision in the journal.
- [x] 4.3 Document the delivered inline fields and duplicate-summary semantics; verify API examples agree across every affected response and run offline contract export tests.

## 5. Shared frontend metadata and detail display

- [ ] 5.1 Extend generated-contract aliases/query adapters and add the UIAA lookup/duplicate deletion mutation through existing typed API paths and invalidation. Verify query/mutation tests, non-2xx error semantics, and `npm run typecheck` without tracking generated output.
- [ ] 5.2 Add pure MSL grade/time/indicator formatting with DE/EN labels and a shared inline component. Verify unit tests for A0, unknown grades, sparse values, type-only routes, MSL sport routes, duplicates, and unchanged original/Saxon grade formatting.
- [ ] 5.3 Add one accessible collapsible MSL detail section and wire indicators into geographic tree/list/summit and ascent flat/day/detail surfaces. Verify component tests for populated/empty/type-only/conflict data, multiline notes, keyboard expand/collapse, DE/EN, and no per-row route-detail requests.
- [ ] 5.4 Document delivered read UI and classification semantics in `README.md`; verify every documented surface in tests and update changelog/journal.

## 6. Create edit remove and resolve interactions

- [ ] 6.1 Share MSL draft fields/changed-field conversion between `RouteEditor` and a route-specific parent-context creation form, leaving other hierarchy creators unchanged. Verify atomic creation from summit context, opt-in anywhere, alpine summit suggestions, and independent route type selection in all summit/route/MSL combinations.
- [ ] 6.2 Add explicit sole-row removal intent distinct from collapse/visibility, nullable clearing, and unknown-value preservation. Verify unchanged payload omission, decimal-comma input, A0 selection, confirmation/cancellation, failed-save draft retention, dirty navigation, and no writes before Save.
- [ ] 6.3 Add duplicate record display and selected-row deletion confirmation using existing accessible controls. Verify normal MSL editing is blocked during conflict, ordinary route edits remain available, exact selected ID is sent, cancellation makes no request, failures/stale conflicts remain recoverable, dirty drafts are guarded, and editing resumes when one row remains.
- [ ] 6.4 Verify successful create/edit/remove/duplicate-resolution refreshes detail and every affected geographic/ascent indicator while preserving compatible filters/pages/selection and existing re-parenting recovery. Cover DE/EN and offline requests in interaction tests.
- [ ] 6.5 Document complete MSL entry/removal/duplicate-resolution workflows and exclusions; verify instructions against interaction tests and update user-facing changelog/journal without claiming per-pitch or statistics support.

## 7. Integrated verification

- [ ] 7.1 Run the complete isolated Python suite and offline OpenAPI export; verify existing route/ascent/deletion/minimal-schema tests remain green and no real SQLite or migration/schema files changed.
- [ ] 7.2 Run frontend offline codegen/typecheck, lint, bounded-worker Vitest suite, and production build; verify contract drift tests cover new states/fields/lookup/payload/deletion paths and all generated artifacts remain ignored.
- [ ] 7.3 Perform browser smoke on isolated canonical and legacy fixtures in DE/EN: route creation, independent selections, comma-time save, A0, explicit removal, duplicate cancellation/confirmation, refreshed indicators, dirty Back/close, and narrow/wide views. Verify offline use by blocking external requests and record any hardware/accessibility verification limitations accurately.
- [ ] 7.4 Review implementation against all four delta specs; run strict OpenSpec validation and `git diff --check`, confirm scoped documentation/changelog/journal reflect delivered behavior, and rebase the working branch onto latest main without discarding unrelated work.

## Workflow follow-up

- Publish/review/merge only when explicitly authorized; do not close issue #31 based on planning alone.
- Sync/archive the completed change after implementation and acceptance through the appropriate OpenSpec workflow when requested.
