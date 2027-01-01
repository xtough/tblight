# Tasks

## 1. Shared editing layout and disclosure primitives

- [x] 1.1 Add explicit editing layout to `DetailPanel` and wire geographic, ascent, temporal, creation, and person entry points so inline editing uses page scrolling and modal editing uses one modal scroll region; verify panel tests plus a real-browser short-desktop/narrow-modal smoke check, including background scroll locking and read-only regression checks.
- [x] 1.2 Preserve the authoritative draft across responsive panel transitions without duplicating state; verify dirty values and usable focus survive crossing 960px in both directions in panel/editor tests and a browser.
- [x] 1.3 Add shared responsive compact field/group styles and a small accessible disclosure wrapper using existing React Aria capabilities; verify keyboard expansion, multiple open sections, preserved values, unchanged dirty state, long labels, and no inner group scrollbars with component tests and browser inspection.
- [x] 1.4 Add complete-draft validation and explicit section/field reveal-focus support, including collapsed required/numeric/date controls and general server-error fallback; verify focused invalid controls, associated feedback, unchanged failed drafts, and sticky-header clearance in tests and a browser.
- [x] 1.5 Explain the shared desktop/modal scrolling and disclosure behavior in both user manuals and record the architecture decision in `.github/development-journal.md`; verify documentation lint and internal links and commit this logical shared-layout step with its tests.

## 2. Route and summit editors

- [x] 2.1 Compact `RouteEditor` primary fields and group attribute collections, descriptions, guidebooks, and other secondary metadata into selective disclosures while preserving Alpine/Multi-pitch defaults and explicit removal; extend route/MSL tests for collapsed edits, all seven memberships, unresolved IDs, valid zero values, and unchanged payloads, then verify browser reachability with all sections expanded.
- [x] 2.2 Compact `SummitEditor` and group seasonal closure and secondary metadata while retaining inline group creation and coordinate picking; extend summit tests for hidden invalid recurring dates, group mismatch, collapsed draft retention, and picker interaction, then verify the compact layout in a browser.
- [x] 2.3 Update both user manuals with actual route/summit group labels and capture focused synthetic editor illustrations where needed under `docs/assets/en/` and `docs/assets/de/`; inspect existing `wege.png` images and refresh only if inaccurate, verify language/privacy/alt text and docs checks, then commit this logical editor step with its tests and docs.

## 3. Ascent and comparable editors

- [x] 3.1 Compact `AscentEditor` route/date controls and keep participant person/role/style/attempt fields and reorder handles readily available, with optional notes/numbering/manual grades in disclosures; extend ascent tests for collapsed details, automatic versus stored grades, stable-key add/remove/reorder, failed saves, and route/day entry-point parity, then verify keyboard ordering in a browser.
- [x] 3.2 Apply comparable compact layout conventions to `UpperHierarchyEditor`, `HierarchyCreatePanel`, person creation/editing, and embedded day-note editing where shared layout applies, without forcing groups onto short forms; extend nearby tests for data preservation, owner setup, cancellation/dirty guards, and focus, and verify representative forms in desktop and modal layouts.
- [x] 3.3 Update both manuals with ascent and comparable-editor guidance and synthetic illustrations where useful; review existing `begehungen.png` and `personen.png` images in both languages and refresh only those made inaccurate, verify image privacy/language/alt text and docs checks, then commit this logical editor step with its tests and docs.

## 4. Integration and handoff

- [ ] 4.1 Run the cross-editor browser matrix from `design.md`: 1440x900, 1024x600, 390x700, actual 200% browser zoom, and dirty-draft breakpoint transitions; verify scroll ownership, no horizontal form overflow, all-expanded sections, multi-participant/MSL forms, collapsed errors, keyboard Save/Cancel, and modal return focus, recording evidence and any limitations.
- [ ] 4.2 Run frontend typecheck, lint, tests, and build, plus documentation lint/internal-link/build checks and strict OpenSpec validation; verify all pass and unchanged read-only navigation, guards, and mutation refresh behavior remain covered.
- [ ] 4.3 Update `CHANGELOG.md` with the delivered user-facing fix and the development journal with final decisions/verification evidence; verify no unrelated screenshot, real-database, API, schema, dependency, or workflow changes are included, commit the handoff updates, and rebase the feature branch onto latest main with a clean working tree.
