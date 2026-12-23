# Tasks

## 1. Owner resolution

- [x] 1.1 Add `NUTZER` to the `test_app_api.py` fixture schema, plus fixture data: an owner, a partner, an owner ascent, a partner-only first-ascent record, and an ascent with no rope team. Verify that the existing API tests still pass.
- [x] 1.2 Implement owner resolution in `app.py`: the lowest `NUTZER.ID` joined to `PERSONEN`, giving `None` when the table is missing, empty, or its person doesn't exist. Add the owner-ascent SQL predicate helper. Verify with unit tests for each fallback case.
- [x] 1.3 Add `GET /api/owner`. Verify with API tests for the owner and no-owner responses.
- [x] 1.4 Correct the `NUTZER_*` note in `FIREBIRD_INTERNALS.md` and verify that it describes `NUTZER` as the logbook owner record.

## 2. Owner-scoped API queries

- [x] 2.1 Scope `/api/stats`: summary, per year, grade distribution, areas, and top partners (excluding the owner). Verify with API tests that the first-ascent record is excluded and the owner is not among the partners.
- [x] 2.2 Scope `/api/begehungen` (list and total), combined with the `person_id` and `year` filters. Verify with API tests that partner-only and no-team ascents are excluded.
- [x] 2.3 Scope `N_BEGEHUNGEN` in `/api/personen`, `/api/gipfel`, `/api/gipfel/{id}`, and `/api/wege`. Verify with API tests on the counts.
- [x] 2.4 Add `EIGENE` per ascent in `/api/wege/{id}` while still listing all ascents. Compute it in the `SELECT` (for example `EXISTS (SELECT 1 FROM SEILSCHAFT ... PERSON_ID = ?)`); it must never be stored in or added to the database schema. Verify with an API test that both ascent kinds are returned and flagged correctly, and that the schema of `TB6.sqlite` is unchanged (no `EIGENE` column on any table).
- [x] 2.5 Verify that without a `NUTZER` table every endpoint returns the same results as before the change (fallback API test).

## 3. Attempts are not ascents

- [x] 3.1 Add an owner attempt to the mixed fixture: an owner ascent where the owner's entry has `VERSUCH='T'` and a partner's entry does not. Also add a successful owner ascent where only a partner's entry is an attempt. Verify that the existing API tests still pass (update expected counts where the new rows change them).
- [x] 3.2 Add a `successful_only` option to `owner_ascent_filter` that requires the owner's own `VERSUCH = 'F'`, and use it in `/api/stats`, `/api/personen`, `/api/gipfel`, `/api/gipfel/{id}`, and `/api/wege`. Verify with API tests that the owner attempt is excluded from every count and statistic, and that the partner-attempt ascent is counted.
- [ ] 3.3 Keep attempts in `/api/begehungen` and add a computed boolean `VERSUCH` (the owner's mark) per row, never stored. Verify with an API test that the attempt is listed and flagged, and that `VERSUCH` is false for every row in the no-owner fallback.

## 4. Frontend

- [x] 4.1 Extend `frontend/src/api/types.ts`, the endpoints, and the test fixtures with `EIGENE` and the owner endpoint. Verify with `npm run typecheck` (or the project's equivalent) and the existing frontend tests.
- [x] 4.2 Render non-owner ascents in `WegDetailPanel` muted and labelled "fremd". Verify with a component test.
- [ ] 4.3 Add `VERSUCH` to `BegehungListItem` and the fixtures, and tag owner attempts with "Versuch" in `BegehungenView`. Verify with a component test.
- [ ] 4.4 Show each person's shared successful ascent count in the `BegehungenView` person filter options (for example "Erika Berg (400)"). Verify with a component test.
- [ ] 4.5 Verify against a local `TB6.sqlite`: statistics show 2769 ascents and first year 1993, the owner is absent from top partners, and the ascent list total is 2987 with attempts tagged.

## 5. Documentation

- [ ] 5.1 Add a CHANGELOG.md entry and update `.github/development-journal.md` (owner and attempt decisions), and verify that both mention owner-scoped statistics, excluded attempts, and ascent lists.

## Workflow follow-up

- Archive the change after implementation and review.
