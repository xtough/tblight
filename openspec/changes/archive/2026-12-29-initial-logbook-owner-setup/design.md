# Design

## Context

See `proposal.md` for motivation and user impact (#79).

Today, `app.py` resolves the active logbook owner through `resolve_owner()` (lowest `NUTZER.ID` joined to `PERSONEN`) and exposes read-only `GET /api/owner`. On a fresh database initialized via `tblight.cmd` or `init_db.py` without `--owner-*` flags, `PERSONEN` and `NUTZER` have `0` rows. `schema/schema.sql` defines `NUTZER` with `ID INTEGER PRIMARY KEY`, `PERSON INTEGER NOT NULL`, `AVATAR TEXT NOT NULL` (without a SQLite default), and `FOREIGN KEY ("PERSON") REFERENCES "PERSONEN" ("ID") ON DELETE RESTRICT`.

The frontend already fetches `GET /api/owner` via `useOwner()` (cached as `STATIC_LOOKUP`), uses `invalidateLogbook(qc)` for full logbook cache invalidation across views, and already renders `IS_OWNER`/`IS_NUTZER` badges and deletion protection on `/personen`.

## Goals / Non-Goals

**Goals:**
- Provide a minimal, schema-safe backend endpoint (`POST /api/nutzer`) that establishes the initial `NUTZER` record linked to an existing `PERSONEN` row.
- Keep `GET /api/owner` unchanged and read-only while introducing `/api/nutzer` in a shape that extends cleanly to multi-user support (#34).
- Enable non-technical users on a fresh database to discover and complete owner setup in the web UI (`/personen`, `Layout` banner, `/datenbank` status card) without CLI intervention.
- Refresh all owner-scoped frontend queries immediately upon owner creation.

**Non-Goals:**
- Multi-user `NUTZER` creation, listing (`GET /api/nutzer`), switching, deletion, or reassignment (deferred to #34).
- Authentication or password/IdP integration (#34 Stage 3).
- Any SQLite schema migration or coupling between backend and Firebird migration modules.

## Decisions

### 1. Endpoint Path & Contract: `POST /api/nutzer` (keeping `GET /api/owner` read-only)
- **Decision**: Add `POST /api/nutzer` accepting `NutzerCreatePayload(PERSON: int = Field(gt=0))` and returning HTTP `201` with `Nutzer(ID, PERSON, NAME, VORNAME, SPITZNAME, IS_OWNER)`. Keep `GET /api/owner` strictly read-only.
- **Rationale**: Uses TB6's exact uppercase column naming (`PERSON`, consistent with `PersonPayload`, `TagesnotizCreatePayload`, and `api_models.py`) and introduces the durable `/api/nutzer` resource planned for #34. In #34 Stage 2, relaxing the single-row `409` guard and adding `GET /api/nutzer` (e.g., `?owner=true`) evolves the same resource without deprecating a write-capable `/api/owner`.
- **Alternative considered**: `POST /api/owner` returning `OwnerResponse`. Rejected because it would create overlapping write paths once `/api/nutzer` is introduced in #34.

### 2. Single-Owner Guard & Schema Integrity Checks
- **Decision**: Inside `write_db()`, `POST /api/nutzer` runs `_ensure_personen_writable(con)` and `_ensure_table_writable(con, "NUTZER", ("PERSON",), (("PERSON", "PERSONEN", "ID"),))` (returning `503` on missing constraints), then checks `SELECT COUNT(*) FROM NUTZER` (returning `409` if `> 0`), then verifies `SELECT ID, NAME, VORNAME, SPITZNAME FROM PERSONEN WHERE ID = ?` (returning `404` if absent). On insert, it populates `"AVATAR" = 'F'` whenever `_has_column(con, "NUTZER", "AVATAR")` is true (matching `init_db.py`), otherwise inserts `("PERSON",)` only.
- **Rationale**: Matches the codebase's existing per-table integrity guard pattern (`_ensure_table_writable`) without broadening `CORE_WRITABLE_TABLES` or breaking read-only support on minimal/legacy databases. Checking `COUNT(*) > 0` before inserting prevents silent multi-user creation or owner replacement before user switching exists, and gracefully handles the `AVATAR TEXT NOT NULL` constraint in `schema/schema.sql`.

### 3. Frontend One-Step Create + Promote via Chained Requests
- **Decision**: When no owner exists, `PersonCreatePanel` shows a *"Set as logbook owner"* checkbox (default checked only when the `PERSONEN` list is currently empty; unchecked when persons already exist). Submitting with the checkbox enabled calls `POST /api/personen`, then immediately calls `POST /api/nutzer` with `{ PERSON: created.ID }`.
- **Rationale**: Keeps the backend API strictly minimal (single write path for `NUTZER`, no duplicate flags or union request models in OpenAPI). If `POST /api/personen` succeeds and `POST /api/nutzer` fails (e.g., concurrent `409` or `503`), the person is already persisted; the UI selects the created person (or displays the promotion error clearly) so the user loses no work and can retry or diagnose cleanly.
- **Alternative considered**: Atomic `make_owner` flag on `POST /api/personen` or union body on `POST /api/nutzer`. Rejected as unnecessary API surface area for a one-time setup flow.

### 4. Cache Invalidation Scope
- **Decision**: `useCreateNutzer()` invalidates via `invalidateLogbook(qc)` (covering `owner`, `personen`, `begehungen`, `stats`, `laender`, `regionen`, `gebiete`, `gipfelgruppen`, `gipfel`, `wege`, `backup`), rather than `invalidatePersonRelated(qc)`.
- **Rationale**: Establishing a logbook owner affects owner-scoped ascent counts (`N_BEGEHUNGEN`), personal summit progress (`OWNER_GIPFEL_NR`, `OWNER_N_BEGEHUNGEN`), and *"Only my ascents"* filtering across all geographic views, not just `/personen`, `/begehungen`, and `/stats`.

### 5. First-Run Discoverability Without Permanent Chrome
- **Decision**:
  - `Layout` calls `useOwner()` and reads the current router pathname (`useRouterState`). It renders a compact, non-blocking, session-dismissible notice banner only when `ownerQuery.isSuccess && ownerQuery.data.owner === null && !dismissed && pathname !== '/personen'`.
  - `/personen` renders its own inline ownerless notice (when `ownerQuery.isSuccess && !hasOwner`) so there are never duplicate notices on `/personen`.
  - `/datenbank` `StatusCard` calls `useOwner()` (zero backend changes to `/api/backup/status`) and renders an owner row showing the formatted owner name or an unset indicator linking to `/personen`.
- **Rationale**: Fresh packaged launches land on `/wege`, so a subtle dismissible cue guides new users without modal popups or persistent chrome once an owner exists. Guarding on `ownerQuery.isSuccess` prevents flashing during initial fetch or when the DB is missing (`503`).

## Risks / Trade-offs

- **Chained create + promote partial failure**: If `POST /api/personen` succeeds and `POST /api/nutzer` fails, the person exists without being promoted. → Mitigation: select the created person (or keep the error visible) so the user can immediately see the saved person and either inspect the error or click *"Set as logbook owner"* in the detail pane.
- **Database with dangling `NUTZER` row**: If a corrupted legacy DB has a `NUTZER` row pointing to a deleted `PERSONEN` ID, `GET /api/owner` returns `null`, while `POST /api/nutzer` returns `409` because `COUNT(*) > 0`. → Mitigation: `409` returns an explicit message explaining a `NUTZER` record already exists, avoiding silent corruption; canonical FK constraints prevent this state in normal use.
- **No architectural deviations**: `TB6.sqlite` remains the sole contract; backend stays strictly decoupled from migration modules; no schema or fidelity-gate changes are required.
