# Proposal

## Why

Tourenbuch VI has been effectively abandonware since 2012. The long-term goal is to
sunset the Firebird dependency entirely and let users maintain their climbing logbook
exclusively through the SQLite-backed application. That requires consistent, database-enforced
write capabilities in `app.py` for Gipfel, Wege, and Begehungen (including rope-team
`SEILSCHAFT` entries), a migration-time conflict gate so users are warned before a new
Firebird migration overwrites locally-written records in `TB6.sqlite`, and automated API
unit tests runnable in GitHub Actions as a pull request barrier — while keeping the backend
and UI strictly decoupled from the Python migration pipeline.

The archived `migration-delta-gate` capability (`openspec/specs/migration-delta-gate/spec.md`)
is the foundation: its pure SQLite-to-SQLite comparison is extended here so both accepted-only
and modified rows across all core tables trigger explicit conflict resolution without adding
migration-specific tracking metadata to `TB6.sqlite` or coupling `app.py` to migration code.

## What Changes

- **BREAKING**: Remove the read-only architectural constraint from `openspec/config.yaml`
  and update the project description to reflect write support and the Firebird sunset roadmap.
- **Database-enforced SQLite consistency (`migrate_to_sqlite.py`)**:
  - Emit Firebird `PRIMARY KEY` (using `INTEGER PRIMARY KEY` on single-column integer `ID`
    keys), `FOREIGN KEY ... ON DELETE RESTRICT`, and `NOT NULL` constraints into the
    migrated SQLite DDL, verified post-load with `PRAGMA foreign_key_check`.
  - Keep `TB6.sqlite` as the sole contract between migration and backend/UI — no shared
    Python imports, no migration tracking tables, and no triggers.
- **Write API and safe deletes (`app.py`, API + migration only — no `static/` UI in this change)**:
  - `POST /api/begehungen` — log a new ascent with its `SEILSCHAFT` entries atomically
  - `PUT /api/begehungen/{beg_id}` — update an ascent and replace its `SEILSCHAFT` entries atomically
  - `DELETE /api/begehungen/{beg_id}` — remove an ascent (two-step FK dependency warning + confirmed cascade)
  - `POST /api/gipfel`, `PUT /api/gipfel/{gipfel_id}`, `DELETE /api/gipfel/{gipfel_id}` — create, edit, and safely delete a summit
  - `POST /api/wege`, `PUT /api/wege/{weg_id}`, `DELETE /api/wege/{weg_id}` — create, edit, and safely delete a route
  - Read-only lookup endpoints (`/api/begart`, `/api/begstil`, `/api/gipfeltypen`, `/api/wegetypen`) so clients can discover valid foreign key values.
  - Enable `PRAGMA foreign_keys = ON` and explicit transactions on all write operations.
  - Two-step delete safety: before deleting a `GIPFEL`, `WEG`, or `BEGEHUNG`, check dependent FK relations and return `409 Conflict` with affected child counts unless confirmed (`force=true`), in which case dependent records are deleted bottom-up inside one transaction.
  - Startup schema-integrity guard: inspect standard SQLite `PRAGMA` metadata once at startup/initialization and reject write requests with `503 Service Unavailable` (while keeping read endpoints operational) if pointed at an older un-constrained `TB6.sqlite`.
- **Migration local-write conflict detection (`migrate_to_sqlite.py`)**:
  - Replace the 500-row modified-record comparison cap with SQLite-native comparison so
    local `PUT` edits and concurrent Firebird+SQLite ID collisions on large core tables
    (`GIPFEL`, `WEGE`, `BEGEHUNGEN`, `SEILSCHAFT`) are always detected.
  - Keep `migration-delta-gate`'s four report categories (`new`, `deleted`, `modified`,
    `date_anomalies`).
  - Keep the existing `[y/N]` prompt for purely additive repeat migrations (no `deleted`
    and no `modified` rows).
  - Escalate to an explicit **Stop / Overwrite** conflict warning whenever any `deleted`
    (accepted-only) or `modified` rows exist in `TB6.sqlite`, requiring the user to type
    `overwrite` explicitly (default: stop; `TB6.sqlite.previous` still retained on overwrite).
- **CI-ready unit tests and PR barrier**:
  - Make the SQLite database path configurable in `app.py` so tests run against isolated
    temporary SQLite fixtures with zero Firebird or `TB6.sqlite` file dependency.
  - Add clean API unit tests (`test_app_api.py`) and migration delta/conflict unit tests
    (`test_migration_delta.py`), plus a GitHub Actions workflow (`.github/workflows/ci.yml`)
    enforcing `pytest` on pull requests.

## Capabilities

### New Capabilities

- `write-api`: Write endpoints (`POST`/`PUT`/`DELETE`) for Gipfel, Wege, and Begehungen
  (with atomic Seilschaft entries), FK-checked delete warnings with confirmed transactional
  cascade, lookup endpoints for write foreign keys, and startup schema-integrity guarding.
- `migration-write-conflict-detection`: SQLite PK/FK/NOT NULL schema-integrity generation
  during migration and escalated Stop/Overwrite conflict gating when accepted-only or
  modified rows exist in `TB6.sqlite`.

### Modified Capabilities

- `migration-delta-gate`: Remove the row-count blind spot on modified-record detection so
  large core tables are covered, and route promotion acknowledgment through the escalated
  Stop/Overwrite prompt whenever accepted-only or modified rows are present.

## Impact

- `app.py` — configurable DB path, startup `PRAGMA` constraint guard, write endpoints,
  FK-checked two-step deletes, lookup endpoints, and input validation.
- `migrate_to_sqlite.py` — PK/FK/NOT NULL DDL generation + post-load `PRAGMA foreign_key_check`,
  SQLite-native full-table delta comparison, and Stop/Overwrite conflict prompt.
- `test_app_api.py`, `test_migration_delta.py`, `requirements-dev.txt`, `.github/workflows/ci.yml` —
  isolated unit tests and GitHub Actions PR barrier.
- `openspec/config.yaml` — read-only architectural constraint removed; project description
  updated to reflect write capability and Firebird sunset roadmap.
- `MIGRATION_FIDELITY.md` — document SQLite constraint generation and Stop/Overwrite conflict
  detection behaviour.
- New specs: `openspec/specs/write-api/spec.md`,
  `openspec/specs/migration-write-conflict-detection/spec.md`.
- Updated spec: `openspec/specs/migration-delta-gate/spec.md`.
