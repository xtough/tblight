# Proposal

## Why

Users starting from an empty database (`init_db.py`) or maintaining an existing `TB6.sqlite` need a way to **add** climbing areas (such as curated Elbsandstein / Sächsische Schweiz region packages or crags shared by friends) without replacing their entire database or colliding with local integer primary keys. Establishing a versioned, PK-independent JSON catalog format and additive merge engine unlocks standalone curated area packages (#45, #65), keeps prebuilt app releases (#9) reproducible from Git alone with an empty starter database, and provides the shared interchange layer for future UI sharing (#70) and online database connectors (#46, #47).

## What Changes

- Define a **versioned, human-readable hierarchical JSON catalog package format** (`.tblight.json` and `.tblight.zip` with `manifest.json` and SHA-256 checksum) covering catalog entities (`LAND` -> `REGIONEN` -> `GEBIETE` -> `GIPFELGRUPPEN` -> `GIPFEL` -> `WEGE`, route-level `MSL`, and route attribute join tables `VA`, `VC`, `VE`, `VI`, `VL`, `VN`, `VS`) plus external route keys (`KEY_BDB`, `KEY_TT`), while omitting internal GUIDs (`WEG_GUID`, `GIP_GUID`) and all personal/ascent tables.
- Encode open/extensible lookups (`LAND`, `SKALEN`, `GESTEINE`) by readable name/code with automatic local row creation on import (no strict `LAND.NKZ` validation), and map built-in fixed vocabularies (`GRADE`, `GRADEUIAA`, `GIPFELTYPEN`, `WEGETYPEN`, `STATUS`, `SI`, `Q`, `AUSRICHTUNG`, `GRDSPRUNG`, `A/C/E/INFO/LAGE/N/S`) cleanly to the canonical `seed_reference.sql` lookups.
- Add a standalone **CLI (`catalog_pkg.py`)** supporting:
  - `export`: sanitized, allowlist-enforced catalog export by `Region`, `Gebiet`, or `Gipfel` slice in two profiles (`public` default stripping notes and copyrighted guidebook fields; `share` permitting non-private notes/descriptions), excluding `PRIVAT = 'T'` rows and all descendant records beneath excluded private entities.
  - `validate`: strict schema/allowlist/privacy validation of `.tblight.json` and `.tblight.zip` packages.
  - `import`: additive dry-run preview (`--dry-run`) and transactional merge with three conflict modes (`add-only`, `fill-missing` default, `update-metadata`), exact matching (`KEY_BDB`/`KEY_TT` then normalized name within parent), `POSNR` preservation/append-last ordering, automatic `<db>.previous` pre-import snapshot (with `--no-backup` / `--yes` for scripted runs), and `PRAGMA foreign_key_check` + `ANALYZE`.
- Add **HTTP API endpoints** (`POST /api/catalog/import/preview` and `POST /api/catalog/import`) with streaming upload/ZIP safety checks, shared maintenance serialization alongside database restore, automatic `<db>.previous` snapshot, schema-integrity cache invalidation, and typed OpenAPI response schemas.
- Add a **Catalog Import** card on the **Database** (`/datenbank`) web UI tab — clearly separated from full-database SQLite Backup/Restore — supporting `.tblight.json`/`.tblight.zip` upload, conflict mode selection, mandatory dry-run preview before applying, localized DE/EN messaging, and React Query cache refresh after import.
- Keep in-app UI export from the geographical tree, optional `BEGEHUNGEN` sharing, temporal export, and fuzzy/similarity-based duplicate matching explicitly out of scope for MVP (tracked in #70 and complemented by #68).

## Capabilities

### New Capabilities
- `catalog-packages`: Versioned hierarchical JSON catalog package format (`.tblight.json` / `.tblight.zip`), strict allowlist sanitization and CLI export/validation, and transactional additive import/merge engine across CLI and HTTP API.

### Modified Capabilities
- `web-ui`: Add an additive Catalog Import workflow to the `/datenbank` Database view with conflict mode selection, dry-run preview, and clear separation from full-database SQLite restore.
- `api-contract`: Declare explicit typed OpenAPI schemas for the catalog import preview and apply endpoints and verify frontend contract alignment offline.

## Impact

- **Backend & CLI**: New standalone module/CLI `catalog_pkg.py` (reusing `backup_db.py` online snapshot and ZIP/size-limit safety helpers), new endpoints in `app.py`, new Pydantic models in `api_models.py`, and shared maintenance lock with `/api/backup/restore`.
- **Frontend**: Updated `frontend/src/views/DatenbankView.tsx` (and CSS), new API wrappers in `frontend/src/api/endpoints.ts` / `types.ts`, and localized DE/EN strings in `frontend/src/i18n/de.ts` and `frontend/src/i18n/en.ts`.
- **Tests**: New Python unit/CLI test suite (`test_catalog_pkg.py`), API tests in `test_app_api.py`, and UI tests in `frontend/src/views/DatenbankView.test.tsx`.
- **Database**: Zero schema changes (`TB6.sqlite` canonical 47-table contract unchanged); no Firebird dependencies; no catalog data committed to Git.
