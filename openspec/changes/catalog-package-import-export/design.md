# Design

## Context

See `proposal.md` for motivation and scope. `TB6.sqlite` (47 canonical runtime tables with PK/FK constraints and 27 seeded reference lookup tables from `schema/seed_reference.sql`) is the sole contract between legacy migration and the runtime application. Full-database backup/restore (`backup_db.py`, `/api/backup/*`, `/datenbank`) already establishes the online snapshot (`.previous`), upload size-limit (`TB_MAX_BACKUP_BYTES`), ZIP safety validation, and `_RESTORE_LOCK` patterns.

Curated region packages (#45, #65) are kept out of Git and uploaded manually/on-demand as standalone GitHub Release assets so prebuilt app releases (#9) remain 100% reproducible from Git alone with an empty canonical database.

## Goals / Non-Goals

**Goals:**
- Provide a single, self-contained SQLite-only module and CLI (`catalog_pkg.py`) with zero Firebird imports and zero schema changes to `TB6.sqlite`.
- Guarantee strict privacy/allowlist enforcement on export and validation so personal tables, `PRIVAT = 'T'` subtrees, internal GUIDs, and (in `public` mode) notes and copyrighted guidebook fields cannot leak.
- Guarantee safe, idempotent, transactional additive imports with mandatory dry-run preview in the UI and automatic `<db>.previous` rollback snapshots.
- Keep the JSON format readable, editable, deterministic, and reusable by future UI sharing (#70) and online connectors (#46, #47).

**Non-Goals:**
- In-app geographical-tree Export UI or `BEGEHUNGEN` sharing (tracked in #70).
- Fuzzy/similarity-based entity deduplication on import (deferred to #70; duplicates caught by #68).
- Committing large catalog datasets to Git or coupling `#9` app builds to external data assets.

## Decisions

### 1. Hierarchical Versioned JSON Format (`.tblight.json` & `.tblight.zip`)
- **Decision**: Use a nested hierarchy (`countries -> regions -> areas -> summit_groups / summits -> routes -> attributes / msl`) with `format_version: 1`, deterministic UTF-8 formatting (`indent=2`, `ensure_ascii=False`), no SQLite row IDs, and no `WEG_GUID` / `GIP_GUID`.
  - `.tblight.json` holds the full document directly (`format_version`, `app`, `profile`, optional `created_at`, `source`, `attribution`, `scope`, `countries`).
  - `.tblight.zip` holds `manifest.json` (header metadata + `payload_file` + `sha256`) and `catalog.tblight.json` (with support for an ordered `payload_files` list if a multi-file archive is ever supplied).
- **Rationale**: Nested JSON is immediately readable and editable by climbers, preserves natural sibling ordering without extra join keys, and compresses tightly in `.tblight.zip`.
- **Alternatives considered**: Normalized table-by-table arrays with synthetic local IDs — rejected because human editing easily breaks cross-table foreign references and diffs are harder to read.

### 2. Strict Per-Entity Allowlist & Export Profiles (`public` vs. `share`)
- **Decision**: Validate every JSON object against an explicit field allowlist per entity and reject any unknown key or disallowed table/field.
  - **`public` profile (default)**: factual catalog fields only:
    - Country: `nkz`, `name`
    - Region: `name`, `name2`
    - Area (`GEBIETE`): `name`, `name2`, `scale`, `rock_type`, `quality`
    - Summit group (`GIPFELGRUPPEN`): `name`, `quality`, `child_friendly`
    - Summit (`GIPFEL`): `name`, `name2`, `group`, `type`, `status`, `quality`, `child_friendly`, `height`, `closure_from`, `closure_to`, `gps_lat`, `gps_lon`
    - Route (`WEGE`): `name`, `name2`, `number`, `type`, `status`, `grade`, `grade_ou`, `grade_rp`, `grade_jump`, `grade_original`, `grade_text`, `quality`, `protection`, `aspect`, `variant_of`, `key_bdb`, `key_tt`, `first_ascent_year`, `attributes`, `msl`
    - Route attributes (`VA..VS`): `requirements`, `character`, `suitability`, `info`, `exposure`, `inclination`, `protection_types`
    - Multi-pitch (`MSL`): `pitches`, `length_m`, `approach_time`, `climbing_time`, `descent_time`, `rating`, `grade_uiaa`, `grade_uiaa_obligatory`, `aid_grade`
  - **`share` profile**: extends `public` with non-private prose fields (`notes` on region/area/group/summit/route; `first_ascent_text`, `description`, `crux`, `tip` on route; `protection_notes`, `descent_notes`, `approach_notes`, `start_notes` on `msl`).
  - **Always excluded**: all personal tables (`BEGEHUNGEN`, `SEILSCHAFT`, `PERSONEN`, `NUTZER`, `TAGESNOTIZ`, `VTAG`, `TAGS`, `V_TAGTYP`), `PRIVAT = 'T'` rows and all children beneath them, `B`, `X`, `PRIVAT`, `WEG_GUID`, `GIP_GUID`, `*_HEINI`, `*_KKF`, `W_HEINI`, `W_KKF`, `A_HEINI`, `A_KKF`, `KEY_TB5`, `MID_*`, `*_MID`, `INDATE`, `LASTUPDATE`, `LASTUPLOAD`.
- **Rationale**: Allowlist validation is fail-closed and satisfies `#65` privacy/copyright gates automatically.
- **Alternatives considered**: Denylist-only stripping — rejected because newly added or overlooked legacy columns could leak silently.

### 3. Open vs. Fixed Lookup Encoding
- **Decision**:
  - **Open lookups (`LAND`, `SKALEN`, `GESTEINE`)**: encoded by name/code (`land: { nkz, name }`, `scale: "<SKALA or AKZ>"`, `rock_type: "<GESTEIN>"`). Import matches case-insensitively on trimmed text (`NKZ` then `LAND` for `LAND`; `SKALA` then `AKZ` for `SKALEN`; `GESTEIN` for `GESTEINE`) and auto-inserts a new local row when missing, with no strict `LAND.NKZ` validation.
  - **Fixed built-in vocabularies**: encoded using readable canonical labels (`GIPFELTYPEN.TYP`, `WEGETYPEN.WEGTYP`, `STATUS.STATUS`, `AUSRICHTUNG.HR`, and `A/C/E/INFO/LAGE/N/S` text labels) or canonical numeric indices (`GRADE.GRDX`, `GRADEUIAA.GRDXUIAA`, `GRDSPRUNG.GRDSP`, `Q.ID` `-2..3`, `SI.ID` `-2..3`), validated against the target database's reference tables.
- **Rationale**: Open lookups must carry text so unknown values can be auto-inserted across independent databases, whereas fixed vocabularies map 1:1 to `seed_reference.sql` without ambiguous text/null-`AKZ` edge cases (such as `SKALEN` IDs 10–13 having `AKZ = NULL`).
- **Alternatives considered**: Raw integer IDs for all lookups — rejected because custom local `GESTEINE`/`SKALEN`/`LAND` IDs collide across databases.

### 4. Exact Matching, Conflict Modes, Ordering, `VAR_ZU`, and `MSL`
- **Decision**:
  - **Normalization**: `value.strip().casefold()`.
  - **Parent-scoped exact matching**:
    - `LAND` -> `NKZ` then `LAND`; `REGIONEN` -> `(LAND_ID, norm(REGION))`; `GEBIETE` -> `(REGION_ID, norm(GEBIET))`; `GIPFELGRUPPEN` -> `(GEBIET_ID, norm(GRUPPE))`; `GIPFEL` -> `(GEBIET_ID, norm(GIPFEL))`; `WEGE` -> `(GIPFEL_ID, KEY_BDB)` if present, else `(GIPFEL_ID, KEY_TT)` if present, else `(GIPFEL_ID, norm(WEG))`.
    - Ambiguous matches (`>1` local rows): select the deterministic first row ordered by `(POSNR IS NULL, POSNR, ID)` and append a warning entry rather than aborting.
  - **Conflict modes**:
    - `add-only`: insert missing records only; leave matched records (including their `MSL` and `VA..VS`) untouched.
    - `fill-missing` *(default)*: insert missing records; on matched records, update only fields whose local value is `NULL` (or empty string where applicable), add missing `VA..VS` links without deleting existing ones, and insert/fill-null `MSL` when target has 0 or 1 `MSL` row.
    - `update-metadata`: insert missing records; on matched records, overwrite allowlisted catalog fields that are present in the package (never clearing existing local prose fields that are omitted by a `public` package, and **never** overwriting `NOTIZ`, `PRIVAT`, `B`, `X`, or any personal/ascent data).
  - **`POSNR` ordering**: Query existing siblings in the destination scope (`entity-ordering` scopes); assign `1..N` for empty scopes and append after `max(MAX(POSNR), sibling_count)` for populated scopes so existing local order is preserved.
  - **`WEGE.VAR_ZU`**: Exported as the target route's `name` within the same summit (nulled if the target route is excluded/private/cross-summit). Imported in a second pass per summit once all routes on that summit have local IDs.
  - **Duplicate legacy `MSL` rows**: Export warns and omits `msl` when a route has `>1` `MSL` rows; import skips `MSL` updates with a warning if the matched local route has `>1` `MSL` rows (preserving `multipitch-routes` conflict safety).

### 5. Side-Effect-Free Preview vs. Single-Transaction Apply & Shared Maintenance Lock
- **Decision**:
  - Run dry-run preview (`--dry-run` and `POST /api/catalog/import/preview`) against a **read-only** SQLite connection (`mode=ro`, `PRAGMA query_only = ON`) with in-memory virtual tracking of entities that would be inserted.
  - Run apply inside a single `BEGIN IMMEDIATE ... COMMIT` transaction with `PRAGMA foreign_keys = ON`, verifying `PRAGMA foreign_key_check` is empty before committing, then running `ANALYZE`.
  - Reuse `backup_db.atomic_sqlite_snapshot(target, previous_backup_path(target))` before opening the write transaction (skipped only when CLI `--no-backup` is set).
  - Share one process-wide maintenance lock (`_MAINTENANCE_LOCK`, aliased to `_RESTORE_LOCK` for backward compatibility) in `app.py` across `POST /api/backup/restore` and `POST /api/catalog/import`, returning HTTP 409 on contention, and call `invalidate_integrity_cache(target)` after commit.
- **Rationale**: Read-only preview never acquires a write lock or mutates disk state, while apply guarantees atomicity and clean rollback via `<db>.previous`.
- **Alternatives considered**: Running preview via `BEGIN ... ROLLBACK` on a writable connection — rejected because it acquires write locks and risks WAL side effects on read-only previews.

### 6. Database View UX (`/datenbank`)
- **Decision**: Add a dedicated **Catalog Import** card in `DatenbankView.tsx` positioned between Backup and Full-Database Restore, visually neutral (primary/secondary buttons) in contrast to the danger-styled Restore card. Enforce a two-step **Preview -> Confirm & Apply** flow: changing the file or conflict mode immediately invalidates any prior preview, and successful apply calls `queryClient.invalidateQueries()`.
- **Rationale**: Prevents users from confusing additive catalog merge with destructive full-database replacement and gives full visibility into counts and warnings before modifying `TB6.sqlite`.

## Risks / Trade-offs

- **[Risk] Large package memory usage (~14k routes in Elbsandstein is ~5–10 MB JSON)** → **Mitigation**: Enforce `TB_MAX_BACKUP_BYTES` (default 256 MiB) on both compressed upload and decompressed ZIP payloads; ~10 MB JSON parses cleanly in <200 ms in Python with modest RAM.
- **[Risk] Ambiguous exact-name matches on summits with duplicate route names** → **Mitigation**: Deterministic tie-break (`POSNR`, `ID`) + explicit warning surfaced in dry-run preview and result summary; near-duplicates are handled later by consistency checks (#68).
- **[Risk] Region with `LAND_ID = NULL` in legacy migrated TB6 databases** → **Mitigation**: On export, fail fast with an actionable message if a selected region has no `LAND_ID` (or allow `--default-country` fallback if needed — default to clear validation error so exported packages always have valid country metadata).
- **[Risk] Concurrent edits during UI preview -> apply gap** → **Mitigation**: Apply re-evaluates matching inside `BEGIN IMMEDIATE` under `_MAINTENANCE_LOCK` and creates a `<db>.previous` snapshot right before committing, so no stale IDs can corrupt the database.

## Migration Plan

No database schema migration or data migration is required (`TB6.sqlite` retains the existing 47 canonical tables). Rollback of any applied catalog import is immediately available via `<db>.previous` created before the transaction.
