# Design

## Context

See `proposal.md` for motivation and scope.

Current state observed in the codebase:
- `GET /api/personen` in `app.py` returns `list[Person]` (`ID`, `NAME`, `VORNAME`, `SPITZNAME`, `N_BEGEHUNGEN`) ordered by `NAME, VORNAME`, where `N_BEGEHUNGEN` counts successful owner-scoped ascents containing that person.
- Existing tests (`test_app_api.py` lines 49, 257, 653) include minimal fixtures whose `PERSONEN` table has only `(ID, NAME, VORNAME, SPITZNAME)` (without `GEB`, `GEST`, `NOTIZ`, `PRIOR`, `X`) and assert exact `{ID: N_BEGEHUNGEN}` values on `GET /api/personen`.
- `CORE_WRITABLE_TABLES` in `backup_db.py` is `("GIPFEL", "WEGE", "BEGEHUNGEN", "SEILSCHAFT")`; `TAGESNOTIZ` follows a focused per-table integrity helper (`_ensure_tagesnotiz_writable(con)`) so minimal fixtures for other tables remain unaffected.
- Frontend `queries.personen()` currently uses `STATIC_LOOKUP` (`staleTime: Infinity`), and `Layout.tsx` renders 4 tabs (`/wege`, `/begehungen`, `/statistik`, `/datenbank`).
- `TB6.sqlite` has 93 `PERSONEN` rows (43 rope partners of `NUTZER` person `83`), ISO `YYYY-MM-DD` dates in `GEB`, and single-name / placeholder entries such as `NAME = '?'`, `VORNAME = 'Melanie'`.

## Goals / Non-Goals

**Goals:**
- Provide a clean, fast, minimalist `/personen` master-detail tab with full `PERSONEN` CRUD that unblocks `#23` and `#3`.
- Preserve 100% backward compatibility with existing `GET /api/personen` callers and minimal SQLite test fixtures.
- Keep `app.py` decoupled from migration scripts and respect the typed OpenAPI contract (`api_models.py` -> `export_openapi.py` -> `openapi-typekit`).

**Non-Goals:**
- Person merging / deduplication (future enhancement if needed).
- Promoting a `PERSONEN` entry into a `NUTZER` account (owned by `#34`).
- Cross-view global filter propagation (owned by `#28`).
- Photo/avatar upload (`BILDDATEI` / `SYMBOL` BLOBs) or `PERSONENGRUPPEN` (`0` rows in `TB6.sqlite`).

## Decisions

### 1. Backward-Compatible `GET /api/personen` Enrichment + Dedicated `GET /api/personen/{person_id}`
- **Decision**: Keep `GET /api/personen` returning `list[Person]` ordered by `NAME, VORNAME` with existing fields unchanged, and add 4 additive fields:
  - `LAST_DATUM: Optional[str]` — latest `BEGEHUNGEN.DATUM` among owner-scoped successful ascents with that person (or `NULL`).
  - `IS_OWNER: bool` — `ID == owner_id` when a logbook owner is resolved.
  - `IS_SEILPARTNER: bool` — `not IS_OWNER` and the person shares at least one owner ascent (including owner attempts, matching `#33`'s 43-partner definition, or any ascent in `SEILSCHAFT` when `owner_id` is resolved: `EXISTS (SELECT 1 FROM SEILSCHAFT s1 JOIN SEILSCHAFT s2 ON s2.BEGEHUNG_ID = s1.BEGEHUNG_ID WHERE s1.PERSON_ID = owner_id AND s2.PERSON_ID = PERSONEN.ID)`). When no owner is resolved, `IS_OWNER = False` and `IS_SEILPARTNER = False`.
  - `IS_NUTZER: bool` — `EXISTS (SELECT 1 FROM NUTZER WHERE PERSON = PERSONEN.ID)` (guarded by `_existing_tables(con)` when `NUTZER` is absent in minimal test fixtures).
- Add `GET /api/personen/{person_id}` returning `PersonDetail` (or `JSONResponse({})` with HTTP 200 when missing, matching `_missing_detail_response()` across all other detail endpoints).
  - Read optional columns (`GEB`, `GEST`, `NOTIZ`, `PRIOR`) defensively using `PRAGMA table_info("PERSONEN")` so minimal test fixtures with only 4 columns still return `None` cleanly instead of raising `no such column`.
  - Scope shared summary statistics and `begehungen` to ascents where the target person appears AND the active owner also appears (when an owner is resolved; unscoped to all ascents of the target person when no owner exists, per `logbook-owner` spec). When viewing the owner themself (`person_id == owner_id`), summary and ascents naturally represent the owner's own ascents.
  - Compute `N_BEGEHUNGEN` (successful), `N_LEAD` / `N_FOLLOW` (from the owner's `BEGART.V` when owner is resolved, or the person's own `BEGART.V` when unscoped), `N_ATTEMPTS` (owner attempts, or person's attempts when unscoped), `ERSTE`, `LETZTE`, `MAX_GRDX` / `MAX_GRAD_TEXT` (highest successful `COALESCE(s_ref.GRDXBEG, w.GRDX)`), and top 5 `top_areas` (`GEBIET_ID`, `GEBIET`, `N_BEGEHUNGEN`).
- **Alternatives considered**:
  - Server-side pagination/filtering on `GET /api/personen`: Rejected (KISS). With ~93 rows (and even hundreds in large logbooks), client-side search, Seilpartner toggle, and sort give zero-latency UX and reuse the single `['personen']` cache already shared with `/begehungen`.

### 2. Per-Table Schema Integrity Guard for `PERSONEN` Writes
- **Decision**: Follow the `_ensure_tagesnotiz_writable(con)` pattern by adding `_ensure_personen_writable(con)` invoked inside `write_db()` on `POST`/`PUT`/`DELETE /api/personen`. It verifies that `PERSONEN` exists and has an `ID` primary key (returning HTTP `503` if missing) without adding `PERSONEN` to `CORE_WRITABLE_TABLES` in `backup_db.py`, preserving compatibility with existing minimal write-API test fixtures.
- **Validation (`PersonPayload`)**:
  - Fields: `NAME: Optional[str] = None`, `VORNAME: Optional[str] = None`, `SPITZNAME: Optional[str] = None`, `GEB: Optional[str] = None`, `GEST: Optional[str] = None`, `NOTIZ: Optional[str] = None`, `PRIOR: Optional[int] = None`.
  - Trim optional text strings to `None` when empty (reusing `_normalize_optional_text`).
  - `@model_validator`: require `NAME` or `VORNAME` non-empty (raises HTTP `422` otherwise).
  - Validate non-null `GEB` and `GEST` via `_validate_iso_date` (`YYYY-MM-DD`).
  - On `INSERT INTO PERSONEN`, only include columns present in `PERSONEN` (always populating `X = 'F'` when `X` exists, or relying on the schema default `'F'`).
- **Alternatives considered**:
  - Adding `PERSONEN` to `CORE_WRITABLE_TABLES`: Rejected because it would force changes to existing unrelated test fixtures that only test `GIPFEL`/`WEGE`/`BEGEHUNGEN`.

### 3. Safe Two-Step Delete Semantics for `PERSONEN`
- **Decision**:
  1. Verify person exists (`404` if missing).
  2. Check `NUTZER` references (if `NUTZER` table exists): if `COUNT(*) > 0`, **always** reject with HTTP `409` (`{"message": "...", "dependents": {"NUTZER": n}}`) — even when `force=true` — because deleting a logbook user's person would orphan `NUTZER`, `TAGESNOTIZ`, and `VTAG`.
  3. Check `SEILSCHAFT` references: if `COUNT(*) > 0` and not `force`, return HTTP `409` with `{"message": "...", "dependents": {"SEILSCHAFT": n}}`.
  4. When `force=true` (and no `NUTZER` reference), atomically `DELETE FROM SEILSCHAFT WHERE PERSON_ID = ?` and `DELETE FROM PERSONEN WHERE ID = ?`, returning `{"deleted": {"SEILSCHAFT": n, "PERSONEN": 1}}`. `BEGEHUNGEN` rows are intentionally **not** deleted so remaining rope-team members keep their ascent records intact.
- **Alternatives considered**:
  - Cascading `DELETE` into `BEGEHUNGEN`: Rejected — removing a partner from the database must never destroy the logbook owner's own ascents.

### 4. Client-Side List State, URL Encoding, and Create-While-Filtered Ergonomics
- **Decision**:
  - Route `/personen` added to `router.tsx` and `NavTabs` in `Layout.tsx` (placed between `Begehungen` and `Statistik`, matching TB6's sidebar order: Geography -> Calendar -> Persons -> Statistics -> Database).
  - URL search params parsed by `parsePersonenSearch` in `frontend/src/domain/search.ts`:
    - `q?: string` — case-insensitive substring match across `VORNAME`, `NAME`, `SPITZNAME`, and combined full name.
    - `partners?: 1` — *"Nur meine Seilpartner"* toggle (default `undefined` = show all persons, preventing newly created zero-ascent persons from vanishing on fresh databases).
    - `sort?: 'count' | 'recent'` — default `undefined` = alphabetical `NAME, VORNAME` (matching TB6); `'count'` = descending `N_BEGEHUNGEN` then name; `'recent'` = descending `LAST_DATUM` (nulls last) then name.
    - `person?: number` — selected person ID in the right detail pane.
    - `beg?: number` — optional open `BegehungDetailPanel` modal/drawer triggered from a shared ascent row.
  - When a user creates a new person via `+ Person`, navigate to `?person=<newId>` and clear `partners` (and `q` if the new person wouldn't match) so the newly created person is guaranteed visible and selected in both panes.
  - In-place UI uses the same responsive split master-detail layout (`DetailPanel` `mode="responsive"`) as `WegeView` and `BegehungenView`, with inline edit form (following `TagesnotizEditor`'s clean CSS-module form pattern) and two-step delete confirmation reading the `ApiError` `409` dependent count.

### 5. React Query Cache Invalidation
- **Decision**: Keep `queries.personen()` cached in React Query (removing `staleTime: Infinity` or invalidating explicitly on every mutation) and add `queries.personDetail(id)`. On `POST`/`PUT`/`DELETE /api/personen`, invalidate `['personen']`, `['person-detail']`, `['owner']`, `['begehungen']`, `['begehungen-tree']`, `['begehungen-detail']`, and `['stats']` so `/begehungen` dropdowns and views immediately reflect new, renamed, or removed persons.

## Risks / Trade-offs

- **[Risk] Minimal test fixtures lack `GEB`/`GEST`/`NOTIZ`/`PRIOR` columns on `PERSONEN`** → **Mitigation**: Inspect `PRAGMA table_info("PERSONEN")` in the detail query and return `None` for absent columns; keep `test_app_api.py` minimal fixtures passing without altering them.
- **[Risk] Two-step `DELETE` `409` detail payload is a dict (`{"message", "dependents"}`) while `ApiError` parses `detail`** → **Mitigation**: Verify `frontend/src/api/client.ts`'s `ApiError` parsing handles structured `detail` objects (preserving `dependents.SEILSCHAFT` cleanly for the confirmation message, or exposing raw `detail` on `ApiError`).
- **[Risk] Selecting a person with many ascents (e.g. the owner with ~2,987 ascents) renders a long list** → **Mitigation**: Return all shared ascents (capped or virtualized? At ~3k rows, even the owner's list is <300 KB JSON; for partners the max is a few hundred rows, and showing the newest 200 with a *"Show all (N)"* button keeps DOM rendering instant without complicating the API).
- **[Risk] `GET /api/personen` `N_BEGEHUNGEN` semantics for non-partner persons** → **Mitigation**: Preserve the exact existing SQL for `N_BEGEHUNGEN` (owner-scoped successful ascents) so every existing test and `/begehungen` filter continues to behave identically.

## Migration Plan

- No database or schema migration is required (`PERSONEN`, `SEILSCHAFT`, `NUTZER` already exist in both migrated `TB6.sqlite` and canonical `schema/schema.sql`).
- Backend OpenAPI schema is re-exported (`py export_openapi.py`) and frontend types regenerated via the existing `npm run api:gen` / `typecheck` pipeline.
- Rollback is simply reverting the feature branch before merge.
