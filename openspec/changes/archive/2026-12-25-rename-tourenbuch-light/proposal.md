# Proposal

## Why

The application currently presents itself in the browser tab, header title bar, OpenAPI metadata, and `README.md` as **Tourenbuch 6** / **Tourenbuch VI**, which is the name of Iven Eissner's original 2012 Firebird desktop application. Giving this modernized SQLite-backed web app its own clear name — **Tourenbuch light** (matching the `tblight` repository, issue #32) — avoids confusion with the legacy desktop software while preserving accurate attribution to the Tourenbuch VI source format.

## What Changes

- Rename the browser document title (`frontend/index.html`) and main header brand (`frontend/src/components/Layout.tsx`) from `Tourenbuch 6` to `Tourenbuch light` (keeping the localized subtitle `Klettertagebuch` / `Climbing logbook` unchanged).
- Update FastAPI application title and CLI description in `app.py` (`FastAPI(title="Tourenbuch light", ...)`, module docstring, and `argparse` description).
- Update Markdown documentation (`README.md`, `SETUP.md`, `MIGRATION_FIDELITY.md`, `CHANGELOG.md`) so the application itself is consistently introduced and named **Tourenbuch light**, while keeping historical references to the original *Tourenbuch VI (2012)* desktop app, Firebird backup/migration scripts (`fdb_restore.py`, `migrate_to_sqlite.py`, `validate_migration_fidelity.py`, `FIREBIRD_INTERNALS.md`), archived OpenSpec changes, and `TB6.*` database filenames accurate and unchanged.
- Update `openspec/config.yaml` project context to name the application **Tourenbuch light** while preserving the Tourenbuch VI migration background.
- Update frontend and backend unit tests (`frontend/src/components/Layout.test.tsx`, `test_app_api.py`) to verify the new branding.

## Capabilities

### New Capabilities
<!-- None — this change refines branding within the existing web-ui capability. -->

### Modified Capabilities
- `web-ui`: Add an observable branding requirement specifying that the browser document title, main header brand, and backend OpenAPI title identify the application as `Tourenbuch light` in all UI languages.

## Impact

- **Frontend**: `frontend/index.html`, `frontend/src/components/Layout.tsx`, `frontend/src/components/Layout.test.tsx`
- **Backend**: `app.py`, `test_app_api.py`
- **Documentation & metadata**: `README.md`, `SETUP.md`, `MIGRATION_FIDELITY.md`, `CHANGELOG.md`, `openspec/config.yaml`
- **Unchanged (intentionally)**: `TB6.sqlite`, `TB6DATENBANK.FDB`, `TB_*` environment variables, migration scripts (`fdb_restore.py`, `migrate_to_sqlite.py`, `validate_migration_fidelity.py`), `FIREBIRD_INTERNALS.md`, `openspec/changes/archive/*`.
