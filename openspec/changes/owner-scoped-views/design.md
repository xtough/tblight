# Design

## Context

See proposal.md (Why). Relevant facts from the current `TB6.sqlite`:

- `NUTZER` has one row (ID 1, PERSON 83). TB6 refers to it from `TAGESNOTIZ`, `VTAG` and
  `ZETTELWEGE`. Iven Eissner planned multi-user support (a family sharing one database), but it
  never shipped.
- Rope team membership lives in `SEILSCHAFT(BEGEHUNG_ID, PERSON_ID, ART, STIL, ...)`. 2987
  ascents include person 83, 108 list only other persons, and 184 have no rope team.
- `BEGEHUNGEN.INNUTZER` is set on 11 rows only, so it can't mark ownership.
- `IMPORT_TB5_NUTZER` (`CU='T'`, nickname "xtough") is TB5 import staging and is not used.
- The API test fixture (`test_app_api.py`) has no `NUTZER` table.
- `SEILSCHAFT.VERSUCH` marks an attempt per rope-team member. The owner has 218 attempts and
  2769 successful ascents. TB6's `COUNT_GIPFELBEST` (lead `C_V` / follow `C_N` per summit and
  person) leaves out attempts and matches the live data for all 1030 of the owner's summits.
  `SEILSCHAFT.BEGNR` (running ascent number) is also only set on non-attempts. Both are copies
  maintained by Firebird triggers. The SQLite database has no triggers, so they go stale with
  the first write through the app.

## Goals / Non-Goals

**Goals:**
- One place that defines both "owner" and "owner's ascent". Every ascent-derived query uses it.
- Requests stay fast: no extra round trips and no heuristics at request time.

**Non-Goals:**
- Multi-user selection, login, or a UI switch between owner-only and all ascents.
- Auto-adding the owner to the rope team of new ascents created through the write API. That
  belongs to a future ascent-entry UI.
- Lead/follow split of statistics. It's tracked separately as a GitHub issue.

## Decisions

### Owner = `NUTZER` row with the lowest ID, joined to `PERSONEN`
This is the database's own definition of its user. Alternative: the person with the most
`SEILSCHAFT` rows. That heuristic agrees today, but it can pick a partner in a database kept for
someone who rarely logs their own name. It's also implicit and costs a full scan. Lowest ID is
deterministic in the multi-row case TB6 never produced.

### Resolve per request, not cached at startup
The query is a single-row primary-key lookup, so its cost is negligible. Resolving per request
picks up a restored or replaced `TB6.sqlite` without restarting the backend. A missing table,
missing row, or dangling person gives `None`.

### One SQL predicate helper
A helper returns the condition `b.ID IN (SELECT BEGEHUNG_ID FROM SEILSCHAFT WHERE PERSON_ID = ?)`
and its parameter, or an always-true condition when the owner is `None`. A `successful_only`
option adds `AND VERSUCH = 'F'` to the subquery, so only the owner's own attempt mark counts.
Every ascent count and statistic builds on it, so the fallback behaves the same everywhere.
Alternative: a SQL view. That would add a schema object to `TB6.sqlite`, which is the migration
contract, so it's rejected.

### Attempts follow TB6's counting rule, computed live
Counts and statistics use successful owner ascents only. That matches how TB6 counts in
`COUNT_GIPFELBEST`. Alternative: read `COUNT_GIPFELBEST` or `SEILSCHAFT.BEGNR` directly. They
are trigger-maintained copies that go stale once the app writes, and reading them would bring
back the normalization problem described for `EIGENE` below, so they're rejected. Without an
owner there's no owner entry to check, so the fallback counts attempts too, as before. The
ascent list keeps attempts so they stay visible and editable, and gets a computed `VERSUCH`
flag (the owner's mark) per row.

### Scope of each endpoint
| Endpoint | Change |
|---|---|
| `GET /api/owner` | new; `{ "owner": {ID, VORNAME, NAME, SPITZNAME} \| null }` |
| `/api/stats` | every sub-query limited to successful owner ascents; top partners: other persons' `SEILSCHAFT` rows on those ascents |
| `/api/begehungen` | owner scope always applied (attempts included); `person_id` filter combined with AND; adds boolean `VERSUCH` (owner's mark) per row |
| `/api/personen` | `N_BEGEHUNGEN` = successful ascents shared with the owner (owner: own count) |
| `/api/gipfel`, `/api/gipfel/{id}`, `/api/wege` | `N_BEGEHUNGEN` = successful owner ascents |
| `/api/wege/{id}` | lists all ascents; adds boolean `EIGENE` per ascent |
| `/api/begehungen/{id}` | unchanged, so any ascent stays openable |

Area-level counts (`N_GIPFEL`, `N_WEGE`) don't depend on ascents and stay unchanged.

### `EIGENE` is a computed response field, not a column
`EIGENE` is computed in the route-detail query from the owner's `SEILSCHAFT` membership, like
`N_BEGEHUNGEN`. It is never stored in `TB6.sqlite`. Alternative: a persistent column on
`BEGEHUNGEN`. The migration would then have to compute and write the value for every existing
ascent. That makes the column a derived copy of the owner's `SEILSCHAFT` membership, which
breaks normalization. It would also make the migration contract depend on the app and go stale
whenever a rope team is edited. "Own" is also relative to the current owner. If multi-user
support is added later, a stored flag would have to be rewritten for every ascent whenever the
active user changes, while a computed field just takes the user as a query parameter. For these
reasons it's rejected.

### Frontend
`WegDetailPanel` renders non-owner ascents in a muted style with a short label ("fremd").
`BegehungenView` tags the owner's attempts with "Versuch". No new view and no toggle.

## Risks / Trade-offs

- [Filtering the ascent list by a person can list more rows than that person's count in the
  filter, because the list includes attempts] → Intended: counts follow TB6's rule, while the
  list shows everything, with attempts marked.
- [An ascent created via the write API without the owner in its rope team disappears from the
  ascent list] → Expected by definition. It stays visible in route detail. A future entry UI
  should prefill the owner.
- [Ascents with no rope team that really are the owner's would be hidden] → The data review found
  only historical records (confirmed by the user). Route detail keeps them reachable.
- [Stale doc] → Fix the `NUTZER_*` note in `FIREBIRD_INTERNALS.md` in the same change.
