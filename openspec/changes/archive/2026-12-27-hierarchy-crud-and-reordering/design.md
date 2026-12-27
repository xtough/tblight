# Design

## Context

See `proposal.md` for motivation and the three delta specs for observable behavior. Discovery against the current implementation established:

- `app.py` already has summit/route/ascent POST/PUT/DELETE, core integrity guards, route dependency counts/cascade helpers, and atomic `SEILSCHAFT` replacement. Upper hierarchy endpoints are read-only. Existing PUT handlers bind a small fixed field set; widening them without omission-aware updates would erase optional values.
- Geographic tree queries and parent-detail children currently sort by name, routes by grade/name. The day pane already sorts `BEGEHUNGEN.POSNR` nulls-last/ID, and live owner history uses that same date/day ordering.
- `api_models.py` retains substantial raw scalar metadata, but route attribute objects expose labels only and ascent participants expose resolved ART/STIL rather than edit-ready raw references. Positions, country `TYPISCH`, and area `X` also need additive read projections.
- `schema/schema.sql` has existing positions on regions, areas, summits, routes, ascents, and participants, not countries/groups. Summit membership has both area and optional group FKs, requiring application-level consistency checks. Canonical FK closure does not imply every legacy database has identical columns or tables.
- `WegeTree.tsx` already uses React Aria Tree with lazy TanStack Query branches. `DataTable.tsx` is a native HTML table and has no drag-and-drop integration. `PersonDetailPanel.tsx` supplies an existing in-place form/error/delete pattern; `TemporalDetailPane.tsx` and `BegehungDetailPanel.tsx` provide the two ascent integration sites.
- `test_app_api.py` deliberately has constrained minimal fixtures omitting some canonical columns. Preserve those supported reads rather than expanding all fixtures to accidentally hide regressions.

## Goals / Non-Goals

**Goals:**
- Extend resource-specific APIs and existing detail panes with a thin shared form/mutation layer, not a new application framework.
- Make metadata updates and dependency deletion atomic, and make ordering independent of filtered/lazy/paginated UI collections.
- Implement the user's ordering decision: use `POSNR` when available, append new records last, and reorder through accessible drag-and-drop.

**Non-Goals:**
- No schema changes, schema upgrades at runtime, migration changes, stored owner counters, generic ORM/repository framework, custom pointer-drag engine, new top-level navigation, or automatic saves.
- Dragging is sibling reorder only. Re-parenting uses explicit forms, not cross-parent drops. Do not build multi-select/bulk cross-parent operations.
- Do not change statistics aggregation or retroactively recalculate historical participant grades when route grades change; #5's chart work remains separate.

## Decisions

### 1. Extend existing resource endpoints with omission-aware updates

Keep `/api/laender`, `/api/regionen`, `/api/gebiete`, `/api/gipfelgruppen`, `/api/gipfel`, `/api/wege`, and `/api/begehungen`. Upper resources get POST, PUT `/{id}`, DELETE `/{id}` with existing detail models as success responses. Required names/parents retain validation; country NKZ is required and region LAND_ID remains nullable as in schema. Validate flags, grades, quality/child-friendliness, and lookup IDs even where TB6 did not declare FKs.

Use Pydantic field-presence tracking for optional update fields and collections. Omission preserves; explicit null clears nullable fields; empty arrays clear memberships. UI conversion helpers emit complete editable values from detail, but never spread derived/resolved fields into write payloads. Preserve GUIDs/source keys/legacy metadata not owned by the editor. For existing unresolved values or historical out-of-range closure bounds, unchanged fields are omitted; newly chosen values are validated. Do not turn zero quality or `SI=0` into null through truthiness checks. Normalize only documented unset sentinels.

The core guard remains unchanged in ownership (`backup_db.py` owns core integrity checks). Add affected-table/column checks for upper writes, joins, and reorder operations, returning 503 without weakening read fallbacks or gating unrelated endpoints on an unavailable optional table.

**Alternative:** Requiring full replacement PUT payloads would break existing callers and increase partial-field loss. PATCH-only editors would introduce a second write convention unnecessarily.

### 2. Add only the raw data required for lossless editing

Extend detail projections/models with optional `POSNR`, country `TYPISCH`, area `X`, raw participant `ART_ID/STIL_ID`, and each route attribute object's lookup `ID` and `POSNR`. Keep current resolved ART/STIL/attribute labels and list names. The seven write collection names follow existing detail arrays (`anforderung`, `charakter`, `eignung`, `info`, `lage`, `neigung`, `sicherung`) and accept ordered lookup-ID arrays. Their explicit table/key mapping is VA/A, VC/C, VE/E, VI/I→INFO, VL/L→LAGE, VN/N, VS/S.

Use explicit typed lookup response models containing IDs, labels, and relevant hints, excluding BLOB symbols. Static lookup query caching follows the existing five-minute policy. Parent selectors use unfiltered resources: add a typed `GET /api/gipfelgruppen?gebiet_id=...` for group selection; use existing country/region/area/summit/route APIs without explorer content filters for the remaining selectors.

Route and join replacements share one transaction. Validate selected IDs and duplicates before changing scalar data; assign join positions from supplied order. Preserve omitted collections exactly. Never parse labels or use duplicate-prone label-to-ID matching.

**Alternative:** A separate edit-only detail endpoint duplicates the existing models and permits read/edit drift; reverse label lookup is not reliable.

### 3. Re-parent explicitly and maintain the whole subtree

Region→country, area→region, route→summit are FK moves with unchanged descendant IDs. Summit→area/group validates both references; incompatible group membership must be explicitly replaced or cleared. Group→area moves its member summits' GEBIET_ID in the same transaction, preserving their group and attached routes/ascents. This treats a moved group as a subtree rather than leaving cross-area inconsistencies. The group form states the effect before saving.

Ordering scope is region LAND_ID (including null), area REGION_ID, summit `(GEBIET_ID, GRUPPE_ID)` including ungrouped, route GIPFEL_ID, ascent DATUM across all routes/owners, participant BEGEHUNG_ID. Records changing scope append in the destination; unchanged records retain position. A group move preserves its members' relative order while positioning them in the moved group's destination scope.

Inline group creation commits a real group independently and selects it in the summit draft; cancelling the summit must not delete that independently saved entity. This is disclosed in the form.

**Alternative:** Rejecting all moves of nonempty groups prevents ordinary subtree maintenance; silently clearing summit membership loses user data.

### 4. One ordering engine, relative-anchor requests, complete scopes

Add resource-specific `POST /api/{regionen|gebiete|gipfel|wege|begehungen|seilschaft}/reorder`. Request fields are `id`, `anchor_id`, `placement: before|after`, and scope: `parent_id` for geographic/participant collections; summits additionally carry nullable `gruppe_id` with parent_id meaning area; ascents carry ISO `datum`. Regions allow nullable parent_id. Response is a typed scope plus `ordered_ids` in committed order. No endpoint or control exists for LAND/GIPFELGRUPPEN ordering.

Within a SQLite write transaction (`BEGIN IMMEDIATE` before scope reads), load the complete current scope ordered `POSNR IS NULL, POSNR, ID`, validate IDs/scope, remove the moved ID, insert before/after the anchor, then store dense positions `1..n` using parameterized updates. This validates against current server state and serializes append/reorder without a new concurrency token. A stale/deleted or moved anchor returns 404/422 and leaves all rows unchanged. Invalid database constraints/columns yield 503. Use fixed internal table mappings, never user-supplied SQL identifiers.

Append uses `max(POSNR)+1` where all siblings are already positioned, starting at 1 in an empty scope. If nulls exist or position arithmetic would overflow SQLite integers, normalize the current effective order before appending. Reorder always normalizes only the affected scope. New creation positions supplied by a client do not override append-last. Existing metadata updates may carry the unchanged position, but a requested position change must use the reorder operation rather than bypass sibling validation.

Relative anchor operations work when siblings are hidden by filters or another page: inserting before/after an anchor changes no hidden-row membership and preserves other rows' relative order. Do not send a filtered full ID permutation. Keep reorders single-item for KISS.

**Alternative:** Full-order requests are unsafe with filtered/lazy lists and require loading all siblings in the browser. Fractional positions require a different storage representation and rebalance policy. Using a raw numeric POSNR field in forms lets users create ambiguous ties.

### 5. Apply stored order consistently without flattening hierarchy

Centralize SQL fragments for supported default order with column-presence fallbacks. Tree branches and parent child collections use stored sibling order. LAND and group lists use name/ID. Mixed area children retain the existing groups-first separation, with ungrouped summits ordered independently. Flat route browsing follows country name → positioned region → positioned area → group name/ungrouped placement → positioned summit → positioned route, adding deterministic IDs per level; do not globally compare sibling positions from unrelated parents. Preserve pagination and matching totals.

Ascent flat/route lists remain newest date first, then positions ascending/nulls-last/ID within a date. Day lists and live history share the same day-order rule. No chronological year/month/day buckets become draggable. Supported reads on missing POSNR columns retain their established fallback ordering.

Unfiltered tree branches include zero-route nodes so a newly created hierarchy can be filled. Search, grade, and resolved owner-only filters retain route-match pruning. Parent scope alone is not a route-content filter. Country lookups include empty countries for parent selection. Keep matching counts zero rather than inventing descendants.

**Alternative:** A manual/alphabetical mode toggle was considered and rejected by the user's decision to use positions by default.

### 6. Share ascent editor and derive grades without rewriting history

One editor serves route detail and day detail; parent context prefills route/date respectively. Existing ascent detail supplies participant IDs, role/style IDs, grades, flags, notes, and positions. Draft participants have stable local keys so reordering does not depend on array indices. Existing server participant IDs are retained by reorder operations, whereas explicit ascent PUT still uses the established atomic team replacement contract.

Derive `V` from selected BEGART.V server-side, ignoring conflicting input V. Derive an omitted GRDXBEG using selected BEGSTIL.BEWERTUNG (seed values 1=base, 2=o.U., 3=RP, including flash/o.s.); fallback to base for absent/unknown classification or missing style grade. Treat zero grades as unset; no usable Saxon grade yields null, never a GRDO/UIAA conversion. Explicit valid integer GRDXBEG remains an override. UI recalculates the suggested value after route/style changes unless override is active; unchanged historical grades are submitted as preserved values. Attempt flags do not become successes through grade derivation.

Dates remain strict ISO on every write. DU/DU_TEXT remain read-only and are never cleared merely by opening/saving a form. On uncertain-date records, lock DATUM and show the historical value; if no valid stored exact date exists, explain that this record is read-only for editing under the strict write contract (delete remains available). No fuzzy-date conversion workflow is introduced.

Store last successful ascent-save date/team in a small session-scoped React context shared between routes, not persistent localStorage or backend state. Today uses local date, not UTC slicing. Repeat team copies identities/roles/styles/attempts/order, not notes or overrides; grades derive afresh for the target route. Failed/cancelled writes do not update helpers.

**Alternative:** Loading a database-wide "last ascent" can pick unrelated historical or foreign entries and adds queries; storing derived grades as live global caches would change historical meaning.

### 7. Reuse accessible collection primitives and mutation patterns

React Aria documents Tree `useDragAndDrop`, `onReorder`, drag handle slots, and pointer/touch/keyboard/screen-reader support (https://react-spectrum.adobe.com/react-aria/Tree.html). Use the existing installed library and its same-parent `onReorder`, with additional domain scope validation for mixed-type branches. For native DataTable sites, add a narrow ordered table/list wrapper based on React Aria Table/ListBox rather than retrofit manual HTML drag events across every table. Keep unrelated DataTable callers untouched.

Keep TanStack Query as the data source; do not duplicate the fetched hierarchy into a second useTreeData store. Domain helpers translate event keys/anchors into typed requests. Restrict pointer dragging to handles so selection/chevrons/forms remain usable. Show drop indicators and accessible feedback, reject unsupported targets, and keep selected/expanded keys stable. Draft team reorder only changes form state. Persisted moves wait for server success and then invalidate affected caches; avoid optimistic rollback complexity unless necessary.

Build small shared error/dependency extraction, field conversion, confirmation, and mutation-invalidation helpers from the Personen pattern. Use explicit per-entity forms, not a large schema-driven form engine. Include all supported fields, with optional advanced sections for route/closure/guidebook metadata. Checkboxes map to T/F and numeric controls preserve null versus zero. Dirty-state navigation uses TanStack Router's blocking support and accessible confirmation, with before-unload protection where applicable.

Successful writes invalidate prefixes for affected `laender/regionen/gebiete/gipfelgruppen/gipfel/wege/begehungen/personen/stats` data and backup status where applicable; ascent/team changes also refresh owner-dependent views. Reorder invalidates live personal detail histories, not merely the visible rows. Select created IDs even when filtered out and explain exclusion. Re-parenting clears incompatible geographic scope while retaining unrelated filters. After deletion choose the surviving parent or day and clear stale selection.

**Alternative:** Adding dnd-kit or writing pointer handlers duplicates library support; replacing every app table would unnecessarily expand this issue.

### 8. Extend bottom-up dependency deletion, not generic arbitrary-FK cascading

Reuse route/ascent count and cascade helpers through explicit upper-hierarchy subtree selection. Count each descendant once and include routes, ascents, participants, attribute joins, MSL, and external VAR_ZU links. Country→region→area→group/summit→route→ascent→participant deletes run bottom-up in one transaction; group deletion deletes its member subtree, not merely detaches it. Persons and day notes remain untouched.

Keep the existing force protocol: UI confirms before initial DELETE, 409 reports dependencies, and a second explicit confirmation sends force=true. Re-evaluate current dependencies in the forced transaction. Unknown extra FK dependencies refuse/roll back rather than guess which arbitrary records to delete. Polymorphic VTAG/FKEY targets need explicit ZIELTYPEN-based handling only for the target subtree, with warning counts; never broad-delete a shared lookup/source table. Use parameterized subqueries or bounded batches rather than an unbounded IN list for country-scale cascades.

**Alternative:** Dynamically cascading every FK can erase unrelated records in richer migrated databases, and a broad ON DELETE CASCADE schema change violates project constraints.

## Risks / Trade-offs

- [Read parity is not yet edit parity: labels lack raw IDs] → Add and test raw references before forms; preserve existing labels and missing-ID behavior.
- [Null/tied legacy positions or hidden siblings] → Server orders and normalizes complete scopes inside serialized transactions; frontend submits relative anchors only.
- [Default order intentionally differs from current name/grade order] → Document it and test tree/detail/flat consistency, preserving hierarchy grouping and minimal-schema fallbacks.
- [Upper cascades can include thousands of records] → Set-based counts, bounded query parameters, one transaction, explicit descendant warnings, and rollback tests.
- [Strict dates exclude some historical records from editing] → Clearly explain read-only historical cases; keep uncertain-date display and deletion without introducing a fuzzy-date editor.
- [Many forms could become duplicated or generic-heavy] → Share conversion/error/actions only, retaining explicit domain forms and tests.
- [Drag-and-drop tests in jsdom do not prove real pointer behavior] → Cover request/keyboard/domain behavior in unit tests and verify pointer/touch/keyboard flows in a browser on an isolated database during apply.

## Migration Plan

No database or migration pipeline changes. Deliver API/lookup/edit-ready data first, then ordering, geographic forms, shared ascent editor, and drag-and-drop wiring. Update generated types through the existing offline OpenAPI/codegen workflow without committing them. Run backend tests and frontend typecheck/lint/tests/build, plus strict OpenSpec validation and browser smoke checks on fresh and populated isolated SQLite databases. Document delivered behavior in runtime docs, changelog, and journal only during implementation.

Before testing destructive writes against valuable data, create a backup through the existing #43 mechanism. Rolling application code back does not undo deliberate user edits; data rollback uses a validated database backup, not reverse migration code. This planning PR must not auto-close #23; closure follows implemented and verified acceptance criteria.
