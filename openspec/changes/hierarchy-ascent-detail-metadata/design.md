# Design

## Context

See `proposal.md` for motivation and `specs/web-ui/spec.md` for the behavior contract. The existing API uses Pydantic detail models as its OpenAPI source; generated TypeScript is ignored and recreated through the existing single-export pipeline.

Observed implementation:
- `RegionDetail`, `GebietDetail`, and `GruppeDetail` use explicit projections that omit the requested ratings/flags. Area detail resolves `GESTEIN` and `SKALA` to strings without retaining their lookup IDs.
- `_fetch_gipfel_detail()` selects `gp.*`; its response model already retains `NAME2`, `QG`, `TYP`, coordinates, and flags, but omits `KINDF`, closure fields, and progress. `GipfelDetailPanel` currently displays height, routes, and notes.
- `_fetch_begehung_detail()` selects `b.*`; `BegehungDetail` retains `DU` but omits `GEZ` and `DU_TEXT`. Rope-team notes are already returned but not rendered.
- Flat/day ascent queries omit `GRDO`. Shared `RouteGrade` and `originalGradeSuffix()` already implement bracketed original grades, including duplicate suppression.
- `owner_role_cte()` aggregates rope-team entries to one row per ascent, deriving attempts from `VERSUCH` and leads from `BEGART.V`. Day order is `POSNR` ascending, nulls last, then ID; flat list order differs and must remain unchanged.
- Canonical schema already contains all requested stored fields. Isolated tests intentionally lack some of them and optional lookup tables.
- Read-only inspection of local `TB6.sqlite` confirms `Q` spans `-2..3` with valid zero, `STATUS = 0` means `keine`, and seasonal bounds include `0`, one-sided intervals, and `46..45` intervals crossing year-end. Issue #38's `46..150` example establishes 15 February through 30 May.

## Goals / Non-Goals

**Goals:** Add complete, backward-compatible read metadata to existing panes without extra per-label HTTP calls; centralize testable recurring-date formatting and owner history derivation; preserve stored values for future edit forms.

**Non-Goals:** No write-input changes, schema changes, stored counters, migrations, extra tree levels, external services, map UI, entity icon/capitalization overhaul, or fuzzy-date editor. Do not change existing list orders, owner resolution, or role classification. These boundaries keep #23 separate.

## Decisions

### 1. Extend response models and existing detail queries additively

Add nullable metadata with defaults to existing models, preserving all current names/types and empty-detail `JSONResponse({})` behavior. Upper hierarchy models gain `B`, `Q`/`QGR`, `KINDFGR`, and `KINDFGR_HINT` as appropriate. Area detail also gains `GESTEIN_ID` and `SKALA_ID` while keeping its existing resolved strings. Summit detail gains `KINDF`, `KINDF_HINT`, `STATUS`, `STATUS_TEXT`, raw seasonal bounds, `OWNER_GIPFEL_NR`, and `OWNER_N_BEGEHUNGEN`. Ascent detail gains `GEZ`, `DU_TEXT`, and personal counters; flat/day items gain nullable `GRDO`.

Reuse `_existing_tables()` and `_table_columns()` to guard each new optional projection/join, including the relevant lookup columns, with `NULL AS ...` fallbacks. Do not require the full canonical database for otherwise-supported reads. Preserve raw status and seasonal values; only status text is suppressed for zero. Quality/child-friendliness zero remains valid. Unknown positive status still yields a generic localized closure warning rather than disappearing. Unknown ratings retain their raw numeric fallback.

Alternative: new metadata endpoints or replacing established field types. Rejected: extra requests and compatibility cost, with no benefit to current panels or later forms. Existing POST/PUT detail responses share these enrichments automatically, without changing payloads or write behavior.

### 2. Reuse quality and grade presentation; keep localization boundaries

Use the existing `qualitySymbol()` / `qualityLabel()` for quality. Child-friendliness uses the same monotonic symbol scale but its own label and stored `Q.K_HINT`, not route-quality wording. Reuse `RouteGrade` for flat/day ascent grades, passing existing Saxon grade fields and `GRDO`; do not change effective grade semantics or add jump-grade API scope here.

Render notes/flags/metadata with existing `DetailSection`, `KeyValue`, `Tag`, and `DataTable`. Include the participant-note column only if at least one note is nonblank. Preserve existing text, routes, children, and navigation handlers. Show available finite coordinates independently with explicit latitude/longitude labels, using null checks rather than truthiness. No map/link provider is added.

New labels live in typed `de.ts` / `en.ts`; stored lookup text and notes are unchanged. `Intl.DateTimeFormat` and `formatCount()` provide built-in localized formatting, so no date or localization dependency is needed.

Alternative: introduce a metadata renderer framework or date library. Rejected as unnecessary abstraction/dependencies for a small fixed set of panes.

### 3. Format recurring closures as fixed day/month values

Add pure helpers under `frontend/src/domain/` for one-based day-of-year decoding and recurring interval display. Anchor conversion to a fixed non-leap year (2001) and format UTC day/month only, avoiding current-year leap drift and timezone shifts. This convention matches #38's explicit example; it is a documented planning assumption rather than a claim about reverse-engineered TB6 source code.

Accept integers `1..365`; return no formatted bound for zero, missing, fractional, or out-of-range values. Preserve raw API values for later editing. Render one valid bound using localized from/to wording, two valid bounds as the stored interval, and wrap-around intervals without swapping endpoints. A positive status remains a warning with or without dates; do not compute whether it is active today or suggest the season is a current legal access guarantee.

Alternative: anchor to today's year or reject start > end. Rejected because yearless seasonal metadata must not shift on leap years and the local data contains legitimate wrap-around intervals.

### 4. Compute personal counters from one shared owner-success history

Build a small shared read helper/CTE in `app.py` using the resolved owner and existing `owner_role_cte()` semantics. Successful history has `is_attempt = 0`, one row per ascent, with lead classification from `BEGART.V` rather than stale `SEILSCHAFT.V`. Do not consume `SEILSCHAFT.BEGNR`, `TB_BEGNR`, or `COUNT_GIPFELBEST`; do not persist or cache derived counters across requests.

For usable ISO calendar dates, canonical history order is `DATUM ASC`, non-null `POSNR` first, `POSNR ASC`, `ID ASC`; a missing `POSNR` column uses ID. Calculate `ROW_NUMBER()` for `OWNER_BEG_NR` and cumulative `SUM(is_lead)` for `OWNER_VORSTIEG_NR` over the full dated successful owner history before selecting the requested ascent. Follow ascents retain the cumulative lead count (including zero); the UI label must describe a lead count through this ascent, not imply the follow itself was led. Attempts, foreign ascents, and undated/invalid-date ascents have null counters. A nonempty uncertain date can use its stored valid `DATUM` for ordering; do not parse `DU_TEXT` into an invented date.

For summit progress, count all successful owner ascents per summit (including undated successes). Determine each summit's first dated success in the same total order, then number distinct summits by those first successes. No dated success means no ordinal, even if count is positive. No owner means both fields null; a resolved owner with no successes on the selected summit means null ordinal and zero count. View filters never restrict either history.

Prefer set-based SQLite windows/aggregation over one query per ascent or loading full history into frontend memory. Keep expensive derivation on detail requests, not tree rows or every list item, and inspect query plans/timings on representative data without adding indexes/schema changes.

Alternative: cached legacy ordinals, ranks in the currently filtered view, or new global-progress endpoints. Rejected because they would become stale, vary with filters, duplicate state, or add HTTP overhead. This extends owner-derived display without changing existing ownerless unscoped browsing.

### 5. Keep uncertain dates and historical numbering separate from personal progress

Add a pure ascent-date display helper: nonblank `DU_TEXT` wins only when `DU = 'T'`; otherwise retain the existing exact `DATUM` display or missing fallback. If uncertain text is absent, add a localized uncertainty marker. `GEZ > 0` appears as historical route ascent numbering; it is not the owner's counter and never depends on owner presence. Participant notes stay attached to their existing rows.

Alternative: fuzzy-date editing or replacing `DATUM` in API/list filters. Rejected: #53 explicitly limits fuzzy dates to read-only detail presentation and current temporal routing relies on stored exact dates.

## Risks / Trade-offs

- [Optional fields or lookup tables missing] → Guard only the new optional dependencies, use nullable defaults, and test canonical plus minimal fixtures without weakening existing schema/write guards.
- [Off-by-one or timezone-dependent seasonal dates] → Fixed non-leap UTC conversion; test 1, 59, 60, 365, 0, 366, partial and wrap-around intervals in both languages.
- [Counter double-counting or changed owner roles] → Aggregate per ascent, reuse existing role classification, test duplicate entries and live re-fetch after earlier history changes.
- [Counter query latency] → Shared set-based derivation on details only, bounded query count, inspect SQLite query plans and representative timings; no persistent caches or per-row requests.
- [Dense panes] → Hide absent metadata, retain small badges/overview rows, and test existing inline/responsive/modal layout contracts rather than redesigning panels.
- [Partial future edits losing fields] → Keep raw read values and existing response fields; complete write payloads and lossless edit tests remain explicit #23 work, not solved merely by this read change.

## Migration Plan

No database migration or Firebird work is needed. Implement models/queries and regression tests first, regenerate ignored OpenAPI/TypeScript locally through the existing pipeline, then update presentation and localization. Run full backend/frontend checks and CI, update the changelog and development journal after implementation, and archive only after verification. Rollback restores the prior application version without touching `TB6.sqlite`; the database remains read-only throughout this feature's reads.
