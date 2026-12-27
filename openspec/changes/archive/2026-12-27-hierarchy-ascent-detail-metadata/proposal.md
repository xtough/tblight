# Proposal

## Why

After route metadata parity (#30), upper hierarchy, summit, and ascent detail views still hide populated TB6 metadata. Completing #38 and #53 together supplies the remaining complete read models needed before #23 introduces inline editing, avoiding repeated panel changes and accidental field loss.

## What Changes

- Expose region notable flags; area quality and notable flags; summit-group quality, child-friendliness, and notable flags in their existing detail APIs and panes.
- Complete summit detail display with alternate name, type, quality, child-friendliness, closure status and recurring seasonal dates, notable/marked/private flags, and available GPS coordinates.
- Expose ascent numbering (`GEZ`) and uncertain-date text (`DU_TEXT`), display per-participant notes, and show original route grades alongside Saxon grades in flat ascent and temporal day rows.
- Add live personal ascent/lead ordinals and summit discovery ordinal/successful ascent count, based on the resolved logbook owner's successful rope-team entries. Keep these subtle and omit them when no owner or qualifying record exists.
- Preserve raw IDs and stored values alongside resolved labels, support absent optional columns/lookups, hide empty metadata, and retain existing navigation, filters, ordering, and missing-detail responses.
- Translate new UI labels into German and English without translating database text. Add backend, pure formatting, and UI regression coverage.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `web-ui`: Extend geographic and ascent read-detail contracts and displays with TB6 metadata, original grades, recurring closure dates, and live owner counters.

## Impact

- Backend: `api_models.py`, geographic detail queries, `_fetch_gipfel_detail()`, `_fetch_begehung_detail()`, flat/day ascent queries, and shared owner-derived read helpers in `app.py`; regression tests in `test_app_api.py`.
- Frontend: `HierarchyDetailPane.tsx`, `GipfelDetailPanel.tsx`, `BegehungDetailPanel.tsx`, `BegehungenView.tsx`, `TemporalDetailPane.tsx`, reusable formatting/badges, generated API aliases/fixtures, typed German/English catalogs, and nearby tests.
- OpenAPI: additive nullable response fields using the existing export/codegen pipeline; generated files remain ignored.
- No new dependencies, database/schema changes, migration changes, or write-payload changes. Existing write endpoints may return enriched detail models without changing accepted inputs.
- Covers #38 and #53; together with merged #30, #2, and #33, completes the read-parity prerequisites for #23. Editing/reordering (#23), entity icons/tree capitalization (#29), map UI (#6), partner ranking (#3), and multi-pitch editing (#31) remain out of scope. Fuzzy dates remain read-only; no TB5 relic UI or extra ascent tree levels.
