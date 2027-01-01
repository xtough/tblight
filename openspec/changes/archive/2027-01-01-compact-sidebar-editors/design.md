# Design

## Context

See `proposal.md` for motivation and the capability deltas for observable behavior. `DetailPanel.module.css` currently gives inline panes `position: sticky`, a viewport-based maximum height, and `overflow-y: auto`, although the application page also scrolls. Narrow panels already use React Aria modal primitives and a scrollable panel. Shared editor styles stack labels and controls; route attributes and repeated ascent participant forms amplify vertical length. Routes and multi-pitch editors already use native `details` sections. Person forms have their own styles and must not be overlooked.

## Goals / Non-Goals

**Goals:**

- Separate scroll/layout responsibility from entity draft, validation, and mutation responsibility.
- Reuse small shared presentation primitives while preserving existing domain-specific payload builders and guards.
- Compact comparable fields based on available container width, without shrinking text or interaction targets.

**Non-Goals:**

- No tabs, generic schema-driven form engine, new dependency, or global viewport-sized workspace.
- No read-only browsing redesign, route-search redesign, API/schema changes, or changes to save semantics.
- No replacement of participant drag-and-drop or multi-pitch explicit-removal behavior.

## Decisions

### 1. Explicit editing layout in the shared panel

Give `DetailPanel` a small explicit editing-layout signal, passed by its callers for both creation and editing. During inline editing remove pane stickiness, height limits, and inner vertical overflow; the page is the scroll owner. Keep the existing split columns. During modal editing retain one scrollable panel using dynamic viewport sizing where appropriate and React Aria background scroll locking; the dialog, form, and disclosure bodies do not become scroll containers.

Read-only panes retain their current behavior unless a shared fix is required to prevent regression. Do not globally hide scrollbars or set the application body to `overflow: hidden`. Native textarea editing and popup choices are not additional form/pane scroll regions. The existing 960px responsive boundary stays; changing widths must not remount the entity draft and lose edits. Preserve the editor subtree across layout transitions, or lift only the draft owner above that boundary if required; test the live breakpoint transition rather than assuming it preserves state.

Alternative: a viewport-constrained workspace with scrolling sibling panes would keep the master stationary, but requires broader shell changes than the selected page-scroll policy.

### 2. Small layout primitives, CSS responsiveness, and one draft owner

Following [Thinking in React](https://react.dev/learn/thinking-in-react), keep entity editors responsible for the authoritative draft, baseline, payload, and mutation. Field groups and participant field components receive controlled values and callbacks. Derive dirty state and suggested grades as today; disclosure expansion is presentation state, not draft state.

Use shared CSS Modules for label/control rows, full-width multiline fields, wrapping checkbox groups, and related short-field grids. Use container-width responsiveness rather than JavaScript viewport state for field layout: a desktop sidebar can still be narrow. Preserve DOM focus order, allow labels to wrap, and use `min-width: 0` in grid/flex children. Person forms adopt comparable shared layout conventions without changing owner setup or deletion behavior.

Alternative: spacing-only changes are low risk but leave large route collections and participant details too long. A generic form configuration layer would add unnecessary abstraction and complicate specialized controls.

### 3. Selective disclosures using existing accessible capabilities

Use a small shared wrapper around React Aria `Disclosure`, `Heading`, a trigger `Button`, and `DisclosurePanel` for newly standardized groups. The library supplies keyboard semantics and controlled expansion, useful for revealing validation failures. Existing native `details` sections can remain if they satisfy the same reveal/focus contract; replacement is not an independent goal. No animation is needed. Disclosure content does not get its own scrollbar.

Keep required/common fields open and allow multiple secondary sections to be open simultaneously. Proposed grouping defaults:

| Editor | Readily available | Secondary groups |
| --- | --- | --- |
| Ascent | Route search/selection, date and helpers, participant person/role/style/attempt and drag handles | Ascent note/numbering; per-participant note and manual grade |
| Route | Name/location, type, primary grades, quality/protection, personal note | Attribute collections; descriptions/crux/tip; closure/flags/first ascent; guidebooks; existing Alpine/Multi-pitch section |
| Summit | Name/area/group, type/height/ratings, coordinates and picker, note | Alternate name/flags; seasonal closure |
| Upper hierarchy / creation / person | Existing primary fields and actions | Only secondary groups that meaningfully shorten the form |

Group labels use the DE/EN catalogs. Multi-pitch qualifying/default-open behavior remains intact. Participant rows retain stable keys and reorder handles outside collapsed details. Expansion never writes or removes values; edited details remain in the entity draft even if their controls unmount. Do not automatically collapse another section or introduce nested accordion navigation.

Alternative: React Aria Tabs offers built-in keyboard navigation, but hides more context and requires cross-tab validation and navigation. It is not selected.

### 4. Validate the entire draft and reveal before focusing

Preserve the existing domain validation and backend error details. Add a small shared reveal/focus mechanism with explicit field/section associations, not label matching. Required and numeric/date invalidity must be handled even when controls are collapsed: do not rely solely on the browser focusing a hidden invalid input or solely on validation of mounted controls. Reveal all ancestor sections of the first identifiable invalid field, then focus after rendering and bring it into view.

Associate feedback with the relevant control using native labels and `aria-describedby`/`aria-invalid` as appropriate. Keep general server errors as accessible alerts; do not fabricate field attribution for unstructured errors. Account for the sticky application header with scroll margins/padding, and avoid introducing a fixed/sticky action footer initially. Save/Cancel remain in normal form flow and reachable through the chosen scroll owner. Focus is restored predictably when cancelling editing or dismissing a modal.

### 5. Browser evidence and targeted documentation

Extend existing Vitest/Testing Library tests for collapsed draft retention, complete-draft validation, disclosure keyboard use, unchanged payloads, and stable participant ordering. These JSDOM tests cannot verify scroll geometry; use a real browser against an isolated synthetic database to verify layout and focus.

Browser matrix: 1440x900 desktop, 1024x600 short desktop, 390x700 narrow modal, and actual browser 200% zoom (not CSS transform). Exercise route tree/list/map entry points, ascent create from route and day and existing ascent edit, summit inline group/coordinate picker, and person/upper hierarchy/creation forms. Include a route with multi-pitch data, all sections expanded, multiple participants, long labels/notes, errors in collapsed groups, modal close/return focus, and resizing across 960px with a dirty draft. Confirm the active editor has only its intended page/modal scroll owner and no horizontal form overflow.

Update `docs/en/user-guide.md` and `docs/de/benutzerhandbuch.md` after implementation. Use `scripts/capture_doc_screenshots.py` to generate synthetic fixtures outside the repository/real logbook. Add focused editor illustrations for the changed workflow where useful; inspect existing `wege.png`, `begehungen.png`, and `personen.png` in both languages and refresh only images made inaccurate. Leave unrelated database/statistics images untouched. Review image language, privacy, and alt text, then run documentation lint/link/build checks.

## Risks / Trade-offs

- [Page-scrolling editors no longer keep the master stationary] -> Accepted tradeoff; keep split layout and preserve selection/filter state.
- [Hidden invalid fields or unmapped backend errors] -> Validate the whole draft, reveal identifiable fields, and retain general accessible alerts for unmapped failures.
- [Responsive panel branches remount drafts] -> Make draft ownership independent of the responsive wrapper and verify resize with unsaved edits.
- [Collapsed participant details disturb ordering/focus] -> Retain stable row keys and existing drag handles; regression-test keyboard ordering and focus after removal.
- [Over-compaction reduces readability] -> Reflow by container width, preserve font/control sizes, and test long DE labels and real zoom.
- [Shared panel changes affect unrelated read-only views] -> Opt into editing layout explicitly and test both read-only and editor entry points.

## Migration Plan

No data migration is required. Implement and test on `feature/compact-sidebar-editors` with separate logical commits, then update manuals/screenshots and the user-facing changelog/development journal. Rebase onto latest main before handoff. Rollback is a frontend/documentation revert; existing records and API payload contracts remain unchanged.
