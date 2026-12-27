# Tasks

## 1. Edit-ready detail and lookup contracts

- [x] 1.1 Add optional positions, country `TYPISCH`, area `X`, participant `ART_ID/STIL_ID`, and route attribute lookup IDs/positions to `api_models.py` and guarded `app.py` projections; verify full detail, duplicate-label, missing-lookup, minimal-schema, and HTTP 200 `{}` tests in `test_app_api.py` pass without removing current resolved fields.
- [x] 1.2 Add typed read-only lookup endpoints for rock/scale/quality/protection/jump/aspect/status/guidebook ratings and all seven attribute lookup tables, plus unfiltered `GET /api/gipfelgruppen?gebiet_id=...`; verify deterministic ordering, valid zero IDs, missing optional tables, parent scoping, and no binary-symbol payloads with isolated API tests.
- [x] 1.3 Add typed frontend lookup and parent-selection calls/queries in `frontend/src/api/{types,endpoints,queries}.ts`; verify generated contract checks and API tests exercise exact paths/params and do not inherit explorer content filters.
- [x] 1.4 Document the additive edit-ready API contract and lookup mapping in `.github/development-journal.md`; verify documented array/key mappings match the exported OpenAPI schema and no generated files enter git.

## 2. Upper hierarchy writes and subtree moves

- [x] 2.1 Implement affected-table/column integrity guards without changing shared backup core ownership; verify 503 and no-write tests for missing PK/FK/columns and supported-read/unrelated-endpoint regression tests using minimal fixtures and a separate canonical-schema fixture.
- [x] 2.2 Implement country and region POST/PUT with name/NKZ/flag validation and optional region country; verify 201/200 complete detail, 404 updates, nullable parent preservation, and invalid payload/reference no-write tests.
- [x] 2.3 Implement area and group POST/PUT for all specified metadata and lookups; verify full field round-trip, zero ratings, omission preservation, explicit null clearing, and invalid parent/lookup rollback tests.
- [x] 2.4 Implement validated re-parenting of regions/areas and atomic occupied-group moves with member summit area consistency; verify descendant IDs, routes/ascents, metadata, and membership survive, and failed subtree moves roll back completely.
- [x] 2.5 Document supported upper hierarchy fields and subtree-move semantics in runtime API/usage documentation, `CHANGELOG.md`, and `.github/development-journal.md`; verify examples match exported schemas and describe only implemented behavior.

## 3. Complete summit and route writes

- [x] 3.1 Extend summit writes with group, child-friendliness, flags, status, and recurring closure bounds using omission-aware optional updates; verify full/minimal detail round-trips, explicit group clearing, mismatched area/group rejection, zero/partial/wrap-around bounds, and unchanged legacy metadata tests.
- [x] 3.2 Extend route scalar writes with jump/original grades, protection/aspect/status/flags, guidebook number/first-ascent fields, and both guidebooks' warning/rating/grade fields; verify name-only edits preserve fully populated metadata and `SI=0` remains valid.
- [x] 3.3 Implement ordered replacement of all seven route attribute collections using explicit table/key mappings and the route transaction; verify omitted-versus-empty behavior, duplicate/nonexistent ID rejection, supplied ordering, and rollback of scalar and all join changes on failure.
- [x] 3.4 Preserve existing source keys/GUIDs/uneditable data and support route summit moves and explicit summit area/group moves; verify complete GET→edit→PUT→GET and direct SQLite row comparisons catch unrelated field loss and descendant detachment.
- [x] 3.5 Document complete field/collection semantics and seasonal bounds in runtime docs, changelog, and journal; verify documented sentinels, nullable values, and collection names match tests and the exported API contract.

## 4. Complete ascent writes and participant derivation

- [x] 4.1 Add ascent `GEZ/POSNR` payload/read support while preserving strict ISO dates and read-only DU/TB5 metadata; verify numbering `null/0/1..99`, invalid date/number rollback, and unchanged uncertain-date/source fields with isolated API tests.
- [x] 4.2 Derive participant `V` from BEGART and omitted `GRDXBEG` from style classification and route grade with manual override; verify base/o.U./RP/flash/onsight, missing/zero style grades, no Saxon grade, explicit override, conflicting V, and attempt flags in parameterized tests.
- [x] 4.3 Verify atomic ascent/team replacement preserves supplied participant notes and existing explicit grades, and rejects invalid references without partial writes; retain the established team-replacement contract and test empty teams and ordered members.
- [x] 4.4 Document derivation/fallback, strict historical-date limits, and manual override in runtime docs, changelog, and journal; verify documentation distinguishes write support here from #5's deferred statistics and #31 multi-pitch work.

## 5. Persisted default ordering and reorder API

- [x] 5.1 Implement shared scope-aware effective order and append-last helpers inside serialized write transactions; verify empty/null/tied/negative/large positions, hidden siblings, unchanged metadata edits, and SQLite integer overflow handling with isolated tests.
- [x] 5.2 Wire append-last into positioned creates and scope changes for regions/areas/summits/routes/ascents and ordered participant creation; verify re-parent/date/group moves append in destination scopes and client creation positions cannot bypass append-last.
- [x] 5.3 Add six typed relative-anchor reorder endpoints with scope validation and committed `ordered_ids` responses; verify before/after, cross-parent/group/day/ascent rejection, self/missing anchors, unsupported schema, preserved participant IDs/metadata, outside-scope isolation, and transaction rollback tests.
- [x] 5.4 Apply default positions consistently to geographic tree branches, parent detail children, flat route hierarchy ordering, date-first ascent lists, and participant reads with supported missing-column fallbacks; verify endpoint order parity and stable pagination/counts on mixed groups, nulls, and multiple parents.
- [x] 5.5 Verify day reorder updates live ascent running counters and summit discovery ordinals without changing aggregate totals or stored legacy counters; add focused history API tests with successful leads/follows, attempts, and same-day summit discoveries.
- [ ] 5.6 Document default stored order, scopes, append-last, relative-anchor API/error behavior, and countries/groups remaining alphabetical in runtime docs, changelog, and journal; verify examples against typed OpenAPI and test results.

## 6. Safe upper hierarchy deletion and empty-node browsing

- [ ] 6.1 Extend set-based dependency counts and bottom-up deletion to country/region/area/group subtrees using existing route/ascent helpers; verify initial 409 counts, force success, no-dependent success, missing 404, group-member cascades, external variant clearing, all joins/MSL, and unchanged persons/day notes/unrelated subtrees.
- [ ] 6.2 Handle target-scoped polymorphic tags/source keys through explicit ZIELTYPEN mappings and refuse unsupported extra FK dependencies; verify count accuracy, only target-linked rows removed, unknown dependency rollback, and a large-subtree fixture avoiding SQLite parameter limits.
- [ ] 6.3 Include empty scoped geographic nodes in unfiltered lazy tree and country lookups while retaining route-content filter pruning; verify empty-database population, zero counts, grouped/ungrouped branches, owner attempts, ownerless fallback, and route-list/tree matching total regression tests.
- [ ] 6.4 Document destructive subtree semantics, dependency warnings, and unfiltered empty-node reachability in runtime docs, changelog, and journal; verify the docs explicitly distinguish group-subtree deletion from detachment and preserve backup guidance.

## 7. Geographic inline forms and mutation integration

- [ ] 7.1 Add typed geographic/ascent write/delete/reorder API adapters and mutation hooks with narrowly shared error/dependency parsing and query invalidation; verify exact generated payloads/paths and invalidation of affected geographic, temporal, person, progress, and statistics caches in frontend tests.
- [ ] 7.2 Add shared form actions, numeric/flag conversion helpers, and recoverable confirmation UI based on existing Personen patterns; verify null-versus-zero, T/F mapping, pending/failed/cancelled states, dependency parsing, and typed DE/EN messages with Vitest and typecheck.
- [ ] 7.3 Wire root country and parent child-create actions into the master explorer/tree and responsive panes; verify creation at all six geographic levels, prefilled parent, selected created ID, zero-route nodes, and filtered-out selection feedback in view tests.
- [ ] 7.4 Add explicit country/region/area/group inline edit forms and parent selectors; verify full prefill, save/cancel, occupied-group move explanation, returned ancestors, and preserved unrelated filters in panel/view tests.
- [ ] 7.5 Add summit form with all editable metadata, recurring day/month closure controls, scoped select/clear group, and inline group creation; verify mismatch prevention, partial/wrap-around intervals, valid zero values, and summit cancellation preserving independently created groups.
- [ ] 7.6 Add route form with basic/advanced scalar sections and seven lookup-ID attribute selectors; verify guidebook/flag/zero-protection prefill, unresolved selected values, complete scalar/collection round-trip, and explicit empty collections in panel tests.
- [ ] 7.7 Wire hierarchy deletion confirmations and post-move/delete selection recovery plus dirty-draft navigation blocking; verify no force without a second confirmation, failed deletes retain context, compatible Back/Forward behavior, and navigation cancellation preserves drafts.
- [ ] 7.8 Document delivered inline CRUD and filtered selection behavior in runtime usage docs, changelog, and journal; verify DE/EN terminology and examples against observable panel behavior.

## 8. Shared ascent editor and quick logging

- [ ] 8.1 Build one ascent form with exact date/route/GEZ/note and stable-key participant fields for person/role/style/attempt/note/grade override; verify raw-ID prefill, ordered payloads, suggested grade changes, unchanged historical grades, invalid dates, and recoverable errors in Vitest.
- [ ] 8.2 Integrate create/edit/delete into both WegDetailPanel and temporal day detail, retaining existing ascent detail links and no extra tree level; verify identical payloads/validation, parent/date prefill, selection/history, and route/day synchronization in view tests.
- [ ] 8.3 Add shared session-scoped last-successful-date/team state and Today/Last used date/Repeat last rope team controls; verify local-date boundaries, cross-entry-point reuse, initial disabled state, no update after failure/cancel, and no copied notes/grade overrides.
- [ ] 8.4 Preserve read-only uncertain-date/TB5 data and clearly disable editing when a historical ascent has no valid stored exact date; verify unchanged DU display/data and available safe deletion without inventing an exact date or adding a fuzzy editor.
- [ ] 8.5 Document dual logging entry points, grade overrides, helper lifetime, and historical-date limitations in runtime docs, changelog, and journal; verify no claims of partner ranking or multi-pitch support.

## 9. Accessible drag-and-drop wiring

- [ ] 9.1 Add framework-free event-key/scope/anchor conversion helpers; verify mixed node types, grouped/ungrouped scopes, filtered/paginated anchors, invalid self/cross-scope targets, and single-item reorder payloads in domain unit tests.
- [ ] 9.2 Wire React Aria Tree drag handles/drop indicators and same-scope onReorder into geographic branches; verify selected/expanded keys remain stable, countries/groups cannot reorder, and failed persistence retains committed order using keyboard interaction/view tests.
- [ ] 9.3 Add a narrow React Aria ordered table/list wrapper for reorderable parent children and flat route siblings without altering unrelated DataTable users; verify valid anchor moves in paginated/filtered results, rejected cross-parent moves, and pointer handles not activating row navigation.
- [ ] 9.4 Wire day ascent and draft/persisted participant drag-and-drop using the shared primitives; verify cross-day rejection, draft-only reorder until save, persisted participant ID preservation, and related live-detail cache refresh in frontend tests.
- [ ] 9.5 Document handle-based pointer/touch/keyboard operation, invalid target behavior, and persisted-versus-draft reordering in runtime docs, changelog, and journal; verify localized feedback and no additional drag-and-drop dependency.

## 10. Integration verification

- [ ] 10.1 Run the complete backend pytest suite with isolated fixtures and the offline OpenAPI export; verify all legacy read/write tests and new canonical CRUD/reorder/cascade tests pass without Firebird or writes to the repository's `TB6.sqlite`.
- [ ] 10.2 Run frontend codegen/typecheck, lint, Vitest, and production build; verify generated sources/build assets remain ignored and all new API operations have structured success schemas.
- [ ] 10.3 Browser-smoke the full country→region→area→optional group→summit→route→ascent path on a fresh isolated canonical database and a populated test copy; verify both ascent entry points, round-trip metadata, re-parenting, safe deletion cancel/confirm, and reload-persisted ordering.
- [ ] 10.4 Verify pointer/touch/keyboard drag-and-drop and screen-reader labels/drop feedback, narrow/wide panes, dirty draft navigation, DE/EN/offline use, and hidden-sibling preservation; record test evidence and any environment limitations without changing real logbook data.
- [ ] 10.5 Run strict OpenSpec validation and `git diff --check`, review all #23 acceptance scenarios and downstream non-goals, and check changelog/journal/runtime docs against actual delivered behavior; verify no schema/migration files or generated artifacts changed and rebase the implementation branch onto latest main before handoff.

## Workflow follow-up

- This planning PR does not implement or close #23. Start the apply workflow only after explicit user authorization.
- Commit each logical implementation step; verify CI through GitHub as the repository's private identity before merging implementation.
- Archive this change only after implementation, verification, and review; sync its deltas through the archive workflow.
- Close #23 only when the implemented acceptance criteria are satisfied. Keep #3, #5 statistics, and #31 downstream work separate.
