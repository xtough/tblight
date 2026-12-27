# Tasks

## 1. Geographic and Ascent Read Metadata

- [x] 1.1 Extend `RegionDetail`, `GebietDetail`, and `GruppeDetail` and their queries with optional ratings/flags, `KINDFGR_HINT`, and area `GESTEIN_ID`/`SKALA_ID` without changing existing resolved strings; add backend tests for populated fields, valid zero ratings, absent optional columns/lookups, and preserved children/ancestors; verify `py -m pytest test_app_api.py -k hierarchy` passes.
- [x] 1.2 Extend `GipfelDetail` and `_fetch_gipfel_detail()` with `KINDF`, `KINDF_HINT`, raw closure fields and resolved `STATUS_TEXT`, retaining already-exposed name/type/coordinates/flags; add populated, zero-status, unknown-status, missing-lookup, and minimal-schema regression tests; verify `py -m pytest test_app_api.py -k gipfel` passes, including existing create/update responses.
- [x] 1.3 Extend `BegehungDetail` and `_fetch_begehung_detail()` with nullable `GEZ` and `DU_TEXT`, and flat/day queries and models with `GRDO`; add tests covering zero/missing numbering, uncertain text, original grades, missing optional columns, preserved participant notes, filters, counts, and day/list orders; verify `py -m pytest test_app_api.py -k begehung` passes, including existing write-response and missing-ID tests.
- [x] 1.4 Export the updated OpenAPI schema with `py scripts/export_openapi.py` and document the additive raw/resolved read-model decisions in `.github/development-journal.md`; verify the exporter exits successfully and `git diff --check` passes without changing canonical schema or migration files.

## 2. Shared Live Owner Progress

- [x] 2.1 Implement shared set-based owner-success history derivation in `app.py` using existing owner/role semantics and date/day order; expose `OWNER_BEG_NR` and cumulative `OWNER_VORSTIEG_NR` on ascent detail; add tests for leads/follows, zero lead count, attempts, foreign/ownerless records, duplicate owner entries, tied/null/missing `POSNR`, invalid/undated records, and live history changes; verify `py -m pytest test_app_api.py -k 'owner or counter'` passes.
- [x] 2.2 Derive `OWNER_GIPFEL_NR` from first dated successes and `OWNER_N_BEGEHUNGEN` from all successful owner ascents; add summit tests covering repeats, same-day discovery order, attempt-only/foreign history, undated successes, and ownerless nulls; verify `py -m pytest test_app_api.py -k 'gipfel or counter'` passes and progress remains independent of browsing filters.
- [x] 2.3 Document counter ordering/null semantics and the rejection of legacy caches in `.github/development-journal.md`; inspect query plans and representative read-only detail timings with a bounded number of set-based queries (no per-history-row query loop), and verify no reads/writes of legacy counter tables or new indexes/schema changes were introduced.

## 3. Typed Client and Pure Presentation Helpers

- [x] 3.1 Regenerate ignored API types through the existing export/codegen pipeline, adjust aliases only where needed, and update `frontend/src/test/fixtures.ts` for enriched models; verify `npm --prefix frontend run codegen` and `npm --prefix frontend run typecheck` pass and no generated files become tracked.
- [x] 3.2 Add pure recurring-date/interval helpers using fixed non-leap-year UTC conversion and `Intl.DateTimeFormat`; add tests for day numbers 1, 59, 60, 365, zero, 366, fractional/missing values, one-sided intervals, `46..150`, and wrap-around `46..45` in German and English; verify `npm --prefix frontend run test -- src/domain/` passes.
- [x] 3.3 Add a pure uncertain-ascent-date display helper and any small shared metadata presentation needed; test `DU = 'T'` with/without nonblank `DU_TEXT`, exact dates ignoring stale uncertain text, missing dates, and zero-valued ratings/coordinates; verify domain/component tests pass. Reuse existing `RouteGrade` duplicate/standalone-original behavior rather than duplicating it.
- [x] 3.4 Add typed German/English labels for child-friendliness, coordinates, closure intervals/fallback, uncertainty, historical numbering, and personal progress; verify `npm --prefix frontend run typecheck` and `npm --prefix frontend run test -- src/i18n/` pass, and document the fixed recurring-date convention in `.github/development-journal.md`.

## 4. Detail Panes and Ascent Rows

- [x] 4.1 Surface region/area/group ratings and notable flags in `HierarchyDetailPane.tsx` using existing overview/badge components; extend `HierarchyDetailPane.test.tsx` for populated/empty fields, valid zero ratings, stored hints, child navigation, and both languages; verify `npm --prefix frontend run test -- src/views/HierarchyDetailPane.test.tsx` passes.
- [x] 4.2 Update `GipfelDetailPanel.tsx` with alternate name/type, quality/child-friendliness, closure status/recurring bounds, available coordinates, flags, and subtle positive personal progress; add UI tests for full metadata, unknown positive status, partial/wrap-around/invalid bounds, empty/ownerless states, zero values, and preserved route navigation; verify hierarchy/summit panel tests pass in existing inline/responsive modes.
- [x] 4.3 Update `BegehungDetailPanel.tsx` with uncertain-date title, positive historical `GEZ`, conditional participant-note column, and personal counters (including valid zero cumulative leads); add tests for correct member attribution, absent notes/counters, distinction between historical numbering and personal counts, exact-date compatibility, and both languages; verify ascent panel/view tests pass from flat-list, temporal-day, and route-detail entry points.
- [x] 4.4 Use `RouteGrade` with `GRDO` in `BegehungenView.tsx` and `TemporalDetailPane.tsx`; extend `BegehungenView.test.tsx` with different/matching/empty/standalone original grades and unchanged filters, ordering, and Back navigation; verify `npm --prefix frontend run test -- src/views/BegehungenView.test.tsx` passes.
- [x] 4.5 Update `CHANGELOG.md` for delivered #38/#53 metadata parity and `.github/development-journal.md` core features/sequencing toward #23; verify entries match implemented behavior and `git diff --check` passes, without claiming #23 CRUD or reordering is implemented.

## 5. Integration Verification

- [x] 5.1 Run full backend checks (`py -m pytest` and OpenAPI export) and frontend `codegen`, `typecheck`, `lint`, `test`, and `build`; verify zero failures, ignored generated output, no schema/migration changes, and a clean working tree after logical commits.
- [x] 5.2 Verify the combined change against every delta scenario, run `openspec validate hierarchy-ascent-detail-metadata --strict`, and review representative populated/empty details with local `TB6.sqlite` opened read-only when available; verify all tracked tasks can be marked complete, current navigation/ownerless behavior is intact, and CI passes on the feature branch PR before archive.

## Workflow follow-up

- Commit each logical implementation step and rebase `feat/hierarchy-ascent-detail-metadata` onto the latest `main` before finishing.
- After review and passing checks, sync the `web-ui` delta and archive this combined change.
- Reference both #38 and #53 in the implementation PR; only close them after their full scope is delivered.
- Propose #23 separately after this change lands, with complete write payloads, round-trip tests, safe deletion, and an explicit ordering decision before reordering.
