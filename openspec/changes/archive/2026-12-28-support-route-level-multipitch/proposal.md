# Proposal

## Why

Issue #31's existing route-level multi-pitch data is not available through the application, despite route/ascent CRUD and the canonical MSL/UIAA schema already being present. Users need to inspect and maintain this metadata without losing legacy values or conflating route type with summit location or pitch count.

## What Changes

- Expose route-level MSL metadata, resolved route type, and a typed UIAA lookup; retain raw identifiers and stored time text.
- Add one compact Alpine / Multi-pitch detail/editor section and inline indicators in geographic route and ascent views.
- Extend route creation/update with atomic MSL creation, partial updates, and explicit removal, preserving omitted data and independent route type selection.
- Detect unexpected duplicate MSL rows, display every conflicting record, and allow confirmed deletion of an individually selected duplicate without automatic cleanup.
- Validate edited pitches, length, times, UIAA references, and aid grades while preserving unchanged unknown legacy values and source metadata.
- Retain existing MSL route/subtree deletion support and safe refusal for unsupported legacy dependencies.
- Exclude statistics, per-pitch models/UI, grade conversion, schema changes, migration/backfill, and new dependencies.

## Capabilities

### New Capabilities

- `multipitch-routes`: Route-level multi-pitch metadata, independent classification, time semantics, and safe duplicate resolution.

### Modified Capabilities

- `web-ui`: Alpine / Multi-pitch detail and create/edit controls, compact indicators, and manual duplicate resolution within existing navigation and draft protection.
- `write-api`: Atomic route-level MSL writes, omission/clearing semantics, field validation, and individually scoped duplicate deletion.
- `api-contract`: Explicit generated types for MSL detail/conflict/summary data, UIAA lookup, write payloads, and duplicate deletion responses.

## Impact

- Backend: `app.py`, `api_models.py`, and isolated API tests in `test_app_api.py`.
- Frontend: existing route editor/creator/detail, geographic route rows, ascent list/day/detail, typed query/mutation adapters, formatting helpers, and DE/EN catalogs/tests.
- APIs: additive route detail/list/tree/summit and ascent metadata; `GET /api/gradeuiaa`; nested MSL input in `POST /api/wege` and `PUT /api/wege/{id}`; route-scoped deletion of a selected duplicate MSL record.
- Reuse offline OpenAPI code generation, existing write transactions/schema guards, React Aria controls, TanStack Query invalidation, and canonical deletion helpers.
- Runtime schema, migration tooling, source databases, workflow configuration, and generated tracked files remain unchanged. Runtime documentation/changelog updates belong to implementation, not this planning-only change.
