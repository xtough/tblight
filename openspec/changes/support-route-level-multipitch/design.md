# Design

## Context

See `proposal.md` for motivation and scope. `app.py` already saves route scalars and seven attribute collections through `write_db()` and presence-aware payloads. Existing dependency/cascade helpers include MSL for route and hierarchy deletion. `api_models.py` has typed route/ascent models, but no MSL response. The frontend already has shared query invalidation, draft guards, confirmation controls, and native collapsible sections.

Canonical `MSL` has an ID primary key and restricted WEG_ID foreign key, but only a non-unique WEG_ID index; UIAA references have no foreign keys. Read-only inspection found 87 MSL rows (77 on route type 0, 10 on type 10), no duplicate WEG_ID values, decimal-comma TEXT times, and empty legacy pitch tables. These observations inform compatibility, not hard-coded production assumptions.

## Goals / Non-Goals

**Goals:** Extend existing route transactions and editors; distinguish unknown schema, no record, one empty/populated record, and duplicates; keep query count bounded by view requests rather than displayed rows; preserve unchanged legacy data and safe deletion boundaries.

**Non-Goals:** No runtime/migration coupling, schema constraint/index changes, automatic type changes, bulk normalization, per-pitch model, new ascent model, statistics rules, new dependencies, or workflow/codegen configuration changes.

## Decisions

### 1. Independent classification and section visibility

Keep `WEGE.TYP` as the explicit route-type choice and MSL as an independent metadata extension. Detail eligibility is MSL presence OR TYP=10. Summit type 2 only suggests editor availability; opt-in remains possible everywhere. A type-10 route without MSL has no inferred pitches, and an MSL sport route is not relabeled alpine.

Rationale: a sport multi-pitch route can be on an alpine summit and an alpine route in a quarry. Automatic type synchronization or classification by summit contradicts both that domain rule and the observed data.

### 2. Explicit detail state with all records

Add `TYP_TEXT` to route detail and a typed `msl` envelope:

```text
msl:
  status: unavailable | absent | single | conflict
  records: [raw/resolved MSL records in ID order]
```

`unavailable` means MSL cannot be associated with routes (missing table/WEG_ID); `absent` means a usable association has no rows; `single` includes an all-null metadata row; `conflict` exposes every associated row. Partial optional columns become null, including an unavailable ID on partial read-only schema. Mutation controls require a usable row ID and compatible writable schema. Records include ID, WEG_ID, NSL, L, TZ/TK/TA, EINSTUFUNG, GRDXUIAA/GRDXAUIAA/GRDAUIAA, four notes, APUNKT for lossless read context, and `GRAD_UIAA_TEXT` / `GRAD_OBL_UIAA_TEXT`. APUNKT is never editable.

Extend `_fetch_weg_detail` through schema-aware optional projections, preserving all existing fields and `{}` missing-detail behavior. Resolve UIAA grades only from GRADEUIAA. Add `GET /api/gradeuiaa` ordered by GRDXUIAA with an empty response for missing optional lookup.

Rationale: a nullable singular object alone cannot distinguish absent schema, empty rows, and duplicate conflict. An ordered record array avoids silently selecting a row and directly supports manual resolution without another detail endpoint. Existing independent routes keep the additive contract.

### 3. One compact summary per route, not a multiplying join

Extend route list/tree/summit and ascent flat/day/detail models with `TYP`, `TYP_TEXT`, `MSL_COUNT`, `MSL_NSL`, and `MSL_L`. A missing association yields null count; known absence yields zero; single-row summaries expose stored pitches/length; duplicates expose their count but null pitch/length summaries.

Build a schema-aware grouped MSL summary relation by WEG_ID and join it once into each view query. Count rows per route and expose pitch/length only when count=1. Reuse the existing optional inline metadata path where appropriate; no per-displayed-row detail calls. Grade/owner semantics, ordering, filters, and pagination stay unchanged. A shared frontend formatter/badge renders pitch/meter fragments, metadata presence, alpine type, and conflicts without hiding valid zero-valued aid grades in detail.

Rationale: joining raw MSL into list/ascent queries can duplicate routes and counts. Per-row HTTP requests increase latency; picking MIN/MAX among conflicts invents a trustworthy summary. The grouped relation preserves one row per route even in malformed legacy data.

### 4. Nested presence-aware writes share the route transaction

Extend `WegPayload` with an optional nested MSL input, separate from the response envelope. Extract it before route scalar persistence and use field presence to distinguish:

| Input | Existing rows | Effect |
| --- | --- | --- |
| omitted | any | preserve every row; no MSL write guard |
| object, including `{}` | zero | create one row linked to saved route ID |
| object | one | update supplied subfields only, preserving ID/APUNKT |
| null | zero | no-op when absence can be established |
| null | one | delete that row |
| object or null | multiple | HTTP 409; roll back entire route save |

All cardinality checks and MSL persistence run inside the existing serialized write transaction. This prevents simultaneous supported writers from both creating a row when absent, without adding a uniqueness migration. Supplied unsupported columns or incompatible affected PK/FK schema return 503; normal edits omitting MSL avoid optional-table guards. A missing MSL association cannot establish absence for a requested mutation and returns 503, including explicit removal.

Rationale: a separate normal-save sub-resource requires coordinating two requests and allows partial route/attribute/MSL saves. Existing atomic route POST/PUT is the simpler extension. New rows use generated IDs; updates never delete/reinsert MSL or overwrite source fields.

### 5. Validate edited values without normalizing untouched data

Validate NSL/L as positive whole numbers, bounded only by SQLite integer storage capacity, not an invented climbing limit. Reject booleans, fractions, overflow, and truncation. Validate nullable aid integer 0..5 with explicit null checks so A0 survives. Check supplied UIAA references against GRADEUIAA.GRDXUIAA, not GRADE.GRDX; missing/incompatible required lookup is 503 and an unknown changed reference is 422.

For times, accept trimmed nonnegative decimal strings with one comma or dot separator (and integer strings); use decimal arithmetic rather than binary floating point. Reject exponent notation, clock strings, negatives, NaN, and infinity. Normalize edited values to dot-separated decimal text without unnecessary leading/trailing zeroes; zero remains `0`. Blank strings clear nullable time fields. No time ceiling or bulk conversion is introduced.

Frontend payloads send only changed fields. Within updates, raw equality with the existing value can preserve an unchanged unknown/out-of-domain legacy value; new or changed values receive full validation before persistence/normalization. Untouched metadata never passes through a normalizer. Empty optional notes clear to null; otherwise preserve plain-text note content and line breaks.

Rationale: canonical columns are already INTEGER/TEXT and seeded UIAA has no declared FK. Pydantic structural typing plus affected-write domain/reference checks supports invalid-value rejection without unnecessarily rewriting historical rows. Hours match existing decimal-comma data; storing edited text with a dot creates one consistent new-write representation.

### 6. Manual duplicate deletion is a narrowly scoped exception

Add `DELETE /api/wege/{weg_id}/msl/{msl_id}` using the standard typed deleted-count response. In one write transaction, verify the route and selected MSL row association, re-read current cardinality, require more than one row, check affected schema, and delete only the selected row. Missing route/row or mismatched ownership returns 404; a no-longer-conflicting route returns 409. Unsupported FK dependents refuse or roll back with 409. No `force` option or legacy cascade is provided.

The read section displays all conflicting records and provides a selected-row confirmation using existing accessible confirmation controls. Ordinary route edits remain available, but normal MSL changes/removal are blocked until one row remains. Resolution is an explicit immediate mutation, not silently embedded in a route draft; the existing guard protects a dirty draft before switching to resolution. Successful deletion refreshes detail and inline summaries; failed/stale deletion retains context for refetch/retry.

Rationale: users explicitly requested manual duplicate deletion. Route-scoped ID verification prevents deleting another route's data; cardinality recheck prevents stale controls from deleting the last valid row. Automatic merge/cleanup would invent conflict resolution policy and discard data.

### 7. Reuse the existing UI and mutation infrastructure

Share MSL field rendering and changed-field payload conversion between route editing and parent-context route creation. The generic hierarchy creator currently offers only a name for routes, so route creation needs an explicit route-specific form path using these shared fields; other hierarchy creators remain unchanged. Fetch selected summit detail/type through existing cached queries when needed for suggestions, not by guessing from labels. Keep type selection visible independently of MSL controls.

Use a single native `details`/`summary` section or existing equivalent accessible primitive, not TB6's nested tabs or a new accordion library. Section open/closed state is presentation only. Opt-in creates a draft metadata record; explicit removal is a separate draft action and does not change type. A remove action on an existing sole row requires clear confirmation before setting the removal intent; actual route/MSL mutation still waits for Save. Time labels explicitly say hours. Unknown grade options retain raw IDs, and notes render as plain text.

Extend existing mutation invalidation across geographic/route/ascent prefixes and reuse selected-detail cache seeding, filter exclusion feedback, re-parenting recovery, dirty guards, and DE/EN catalogs. Keep generated API types authoritative and ignored; add no hand-maintained API interfaces.

Rationale: React Aria confirmations, native collapse controls, and TanStack Query already cover the interaction needs. Reusing these avoids an additional state system, duplicate editor logic, or extra dependencies.

### 8. Preserve canonical deletion and unsupported-legacy refusal

Retain `_count_weg_dependents` / `_delete_wege_cascade` behavior for all MSL rows regardless of TYP, including duplicates. Extend regression coverage rather than rebuild the cascade. Do not implement SL/SLBEGEHUNGEN traversal. Existing unknown-FK protection/IntegrityError rollback must reject nonempty unsupported dependents in route and hierarchy deletion, even on force=true, with actionable errors.

Rationale: canonical databases intentionally omit those pitch tables and current legacy tables are empty. Arbitrary legacy cascades expand scope and can destroy unsupported data; safe refusal is the agreed boundary.

## Risks / Trade-offs

- **Application-level cardinality is not a database constraint** --> Supported writers serialize checks and writes; external writers can still create duplicates, which reads surface and manual controls resolve.
- **Historical times/grades can remain irregular** --> Preserve them on reads/unrelated edits; normalize/validate only genuinely changed fields, and expose raw values when labels are unknown.
- **Partial schema may provide read-only metadata** --> Nullable projections preserve reads; affected writes return 503 and must not disable supported ordinary route edits.
- **Duplicate deletion is irreversible** --> Show exact row ID/content, require confirmation, and document the existing backup workflow; no automatic backup or arbitrary cascade is implied.
- **Inline changes affect several query paths** --> Use one grouped summary strategy and test cardinality, bounded query/request count, owner counts, ordering, and page boundaries with duplicate fixtures.
- **Create/editor expansion can regress draft behavior** --> Share narrowly scoped MSL fields/helpers and cover cancellation, failed save, navigation, type independence, and mutation refresh in DE/EN.

## Migration Plan

No schema migration, backfill, or legacy normalization is needed. Deploy additive backend models/endpoints with the regenerated matching frontend build, then verify against isolated canonical, minimal, and legacy fixtures. Runtime MSL writes remain opt-in; do not write the repository logbook during testing. Use the existing backup/restore workflow before destructive manual resolution if recovery is needed. Rolling back the application build leaves schema/data readable by the previous backend, which ignores the additional metadata; normal backup/restore handles deliberate data recovery.
