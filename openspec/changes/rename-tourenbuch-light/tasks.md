# Tasks

## 1. Frontend Branding

- [ ] 1.1 Update `<title>` in `frontend/index.html` and the header brand heading in `frontend/src/components/Layout.tsx` from `Tourenbuch 6` to `Tourenbuch light`, and update `frontend/src/components/Layout.test.tsx` to verify the header displays `Tourenbuch light Klettertagebuch` in German and `Tourenbuch light Climbing logbook` in English; verify with `cd frontend && npm run typecheck && npm run lint && npm run test && npm run build`.

## 2. Backend Metadata

- [ ] 2.1 Update the module docstring, `FastAPI(title="Tourenbuch light", ...)`, and `argparse` description in `app.py`, and add a test in `test_app_api.py` asserting `GET /openapi.json` returns `info.title == "Tourenbuch light"`; verify with `py -m pytest -v`.

## 3. Documentation & Project Context

- [ ] 3.1 Update `README.md` (`#` title and opening description) and review `SETUP.md`, `MIGRATION_FIDELITY.md`, and `openspec/config.yaml` so this application is consistently named **Tourenbuch light** while preserving historical *Tourenbuch VI* attribution for the 2012 Firebird source application and migration scripts; update `CHANGELOG.md` under `[Unreleased]` with a user-facing note for #32.

## 4. End-to-End Verification

- [ ] 4.1 Run a case-insensitive repository search for `Tourenbuch` and confirm every remaining `Tourenbuch 6` / `Tourenbuch VI` match is an intentional historical/migration reference (`fdb_restore.py`, `migrate_to_sqlite.py`, `validate_migration_fidelity.py`, `FIREBIRD_INTERNALS.md`, `openspec/changes/archive/*`, or source attribution), and confirm both `py -m pytest -v` and `cd frontend && npm run typecheck && npm run lint && npm run test && npm run build` pass cleanly.

## Workflow follow-up

- Archive `rename-tourenbuch-light` via `/opsx:archive` after implementation and review pass.
- Rebase working branch onto latest `main` and open a PR closing #32.
