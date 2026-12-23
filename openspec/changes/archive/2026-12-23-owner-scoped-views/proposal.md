# Proposal

## Why

A Tourenbuch database contains ascents that don't belong to its owner. Most of them are historical
first ascents (Erstbegehungen) dating back to the 1880s, recorded with other people or with no
rope team at all. In the current database, 292 of 3279 ascents are like this. The statistics and
ascent views count them as the owner's own climbing, which produces wrong figures:
- the first ascent shows as 1886;
- the owner ranks as their own top rope partner;
- the grade distribution includes other people's climbs.

The views also count attempts (Versuche) as ascents. TB6 itself doesn't: its own per-summit
counts (`COUNT_GIPFELBEST`) leave out attempts. The owner has 218 attempts among 2987 rope-team
entries.

## What Changes

- The application determines the logbook owner from the database's `NUTZER` record, which TB6
  uses for its database user. TB6 never shipped multi-user support, so one owner is assumed.
- The backend exposes the resolved owner (person id and display name).
- All statistics only count the owner's successful ascents: the owner is part of the rope team
  and the owner's entry is not marked as an attempt. Top rope partners leave out the owner.
- The ascent list only shows the owner's ascents, including attempts, which are marked as such.
  The person filter narrows it to ascents shared with that person.
- Ascent counts on summits, routes, and persons only count the owner's successful ascents.
- Route detail still lists every ascent of the route, including first ascents by other people,
  so those records stay reachable. Each ascent is marked as the owner's own or not.
- If the database has no usable owner record, every view keeps its current unscoped behavior.

## Capabilities

### New Capabilities
- `logbook-owner`: resolving the logbook owner from the database, telling the owner's ascents and
  attempts apart, and exposing the owner to clients.

### Modified Capabilities
- `web-ui`: the ascent browsing, statistics, and area/summit/route views scope their ascent data
  to the logbook owner and leave attempts out of counts.

## Impact

- `app.py`: owner resolution, a new `GET /api/owner` endpoint, owner-scoped SQL in
  `/api/stats`, `/api/begehungen`, `/api/personen`, `/api/gipfel`, `/api/gipfel/{id}`,
  `/api/wege`, and `/api/wege/{id}`.
- Frontend: `StatistikView`, `BegehungenView`, `WegDetailPanel`, API types and fixtures.
- Tests: `test_app_api.py` fixture gains a `NUTZER` table and an owner attempt; frontend tests
  cover the own/other and attempt markers.
- `FIREBIRD_INTERNALS.md`: correct the stale note claiming the SQLite app has no `NUTZER`.
- No schema or migration changes. `TB6.sqlite` stays the only contract.
