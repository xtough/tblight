# Proposal

## Why

As users maintain their climbing logbook directly in `TB6.sqlite`—and before introducing additive catalog imports (#44) or starter area packages (#45)—they need a reliable, corruption-safe way to back up and restore the entire database. Raw file copies risk corrupting an active SQLite database (open connections, journals, or WAL files), and replacing `TB6.sqlite` without integrity validation and an automatic rollback snapshot risks permanent loss of personal ascent history.

## What Changes

- **Shared SQLite backup & restore engine + standalone CLI (`backup_db.py`)**:
  - Atomic online backup using SQLite's online backup API (`sqlite3.Connection.backup()`), exporting either a standalone `.sqlite` snapshot or a `.sqlite.zip` archive containing the `.sqlite` snapshot plus a lightweight JSON manifest (`manifest.json`: UTC timestamp, schema/app metadata, table count, and SHA-256 checksum).
  - Safe validated full-database restore following the `stage -> validate -> .previous -> promote` discipline: stages a `.sqlite` or `.sqlite.zip` input (verifying the manifest SHA-256 checksum when present and rejecting unsafe zip paths), validates `PRAGMA integrity_check`, `PRAGMA foreign_key_check`, and core schema integrity (`inspect_schema_integrity()`), snapshots any existing active database atomically to rolling `<db>.previous` via SQLite's online backup API, and atomically promotes the validated candidate into place.
  - Exposes `backup` and `restore` subcommands with `--help`, respecting `--db` and `TB_DB_PATH`, and provides reusable Python functions so future features (such as pre-import automatic backups in #44) can invoke the same safe snapshot routine directly.
- **Backend REST API endpoints in `app.py`**:
  - `GET /api/backup/status` returning lightweight metadata about the active database (availability, file size, last modified timestamp, rolling `.previous` rollback availability, and basic summary counts when readable).
  - `GET /api/backup` streaming a fresh atomic online backup download (`?format=zip` default `.sqlite.zip` with manifest, or `?format=sqlite` raw `.sqlite`) with timestamped `Content-Disposition` filename and proper temporary file cleanup.
  - `POST /api/backup/restore` accepting a streamed `.sqlite` or `.sqlite.zip` upload, running the full `stage -> validate -> .previous -> promote` pipeline under a restore lock, resetting `app.py`'s cached `_integrity_cache` state so subsequent requests immediately evaluate the new database, and returning a structured restore summary (or HTTP 400/422 with clear validation errors while leaving the active database untouched).
- **Web UI Database view (`/datenbank`)**:
  - Adds a 4th top-level navigation tab (*Datenbank* / *Database*) and URL route (`/datenbank`), giving full-database Backup & Restore a dedicated home that can later also host additive catalog import (#44) and user settings (#34).
  - Provides one-click backup download (`.sqlite.zip` or `.sqlite`) and a full-database restore workflow with an explicit confirmation step clearly warning that restore **replaces the entire database** (catalog and all personal ascents, rope teams, persons, and notes), invalidating all cached TanStack Query data upon success.
  - Fully localized in German and English (`de.ts` / `en.ts`).

## Capabilities

### New Capabilities
- `sqlite-backup-restore`: Atomic online SQLite backup (`.sqlite` and `.sqlite.zip` with manifest and SHA-256 checksum) and safe validated full-database replace/restore (`stage -> validate -> .previous -> promote`), exposed via a reusable Python module, standalone CLI (`backup_db.py`), and FastAPI endpoints (`/api/backup/status`, `/api/backup`, `/api/backup/restore`) with schema-integrity cache invalidation.

### Modified Capabilities
- `web-ui`: Add a dedicated `/datenbank` route and navigation tab providing full-database backup download and confirmed full-database restore in both German and English.

## Impact

- **New backend module & CLI**: `backup_db.py` (stdlib only: `sqlite3`, `zipfile`, `hashlib`, `json`, `tempfile`, `argparse`) and `test_backup_db.py`.
- **Backend API**: `app.py` (new `/api/backup/status`, `/api/backup`, `/api/backup/restore` endpoints, shared schema-integrity cache invalidation helper, and restore concurrency guard); `test_app_api.py` extended with backup/restore API tests. No new Python runtime dependencies required (restore upload uses streamed request body rather than `python-multipart`).
- **Frontend SPA**: New `/datenbank` route in `frontend/src/router.tsx`, 4th nav tab in `frontend/src/components/Layout.tsx`, new `frontend/src/views/DatenbankView.tsx` (+ CSS module & Vitest tests), new API client/endpoint helpers in `frontend/src/api/`, and German/English messages in `frontend/src/i18n/de.ts` and `frontend/src/i18n/en.ts`. Existing `Layout.test.tsx` updated for the 4th tab.
- **No Firebird or migration coupling**: Operates strictly on SQLite (`TB6.sqlite`), preserving decoupling from `migrate_to_sqlite.py` and `validate_migration_fidelity.py`.
