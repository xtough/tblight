# Design

## Context

See `proposal.md` for motivation. Across the repository, `Tourenbuch 6` and `Tourenbuch VI` currently refer to two different things:
1. **This web application** (its HTML `<title>`, header `<h1>`, FastAPI title / CLI description, and top-level README heading).
2. **The legacy 2012 Firebird desktop application** and its database/backup artefacts (`TB6DATENBANK.FDB`, `TB6.sqlite`, Firebird 2.1 migration & validation scripts, `FIREBIRD_INTERNALS.md`, and archived OpenSpec changes).

## Goals / Non-Goals

**Goals:**
- Establish a clean, unambiguous boundary between the modernized application name (**Tourenbuch light**) and historical references to the original *Tourenbuch VI* source format.
- Keep the rename strictly non-breaking for existing databases, environment variables, CLI commands, and migration scripts.

**Non-Goals:**
- Renaming `TB6.sqlite`, `TB6DATENBANK.FDB`, `TB_*` environment variables, or `frontend/package.json`'s internal package name.
- Rewriting historical archived OpenSpec changes (`openspec/changes/archive/*`).
- Translating the brand name across UI languages.

## Decisions

### 1. Brand name as an untranslated proper noun
- **Decision:** Keep `Tourenbuch light` literal in `frontend/index.html` and `frontend/src/components/Layout.tsx`, pairing it with the existing localized `app.subtitle` (`Klettertagebuch` / `Climbing logbook`).
- **Rationale:** Matches the existing pattern where the brand sits outside the i18n catalog and avoids duplicating an identical proper noun in `de.ts` and `en.ts`.
- **Alternative considered:** Moving the brand name into `de.ts`/`en.ts` under `app.title` — rejected as unnecessary indirection for an untranslated proper noun.

### 2. Preserve historical `Tourenbuch VI` / `Tourenbuch 6` references in migration & source-format docs
- **Decision:** Rename only places that name *this* application (`frontend/index.html`, `Layout.tsx`, `app.py`, `README.md`, `SETUP.md`, `MIGRATION_FIDELITY.md`, `CHANGELOG.md`, `openspec/config.yaml`). Leave `fdb_restore.py`, `migrate_to_sqlite.py`, `validate_migration_fidelity.py`, `FIREBIRD_INTERNALS.md`, and `openspec/changes/archive/*` referring to *Tourenbuch VI / 6* when describing the Firebird source database/backups.
- **Rationale:** `fdb_restore.py` and `migrate_to_sqlite.py` genuinely operate on Tourenbuch VI Firebird 2.1 archives; renaming those strings to "Tourenbuch light Firebird backup" would be factually wrong. Keeps the migration/app decoupling contract intact without touching migration logic.

### 3. Verify both UI and backend metadata in automated tests
- **Decision:** Update `frontend/src/components/Layout.test.tsx` (checking both German and English header text plus `index.html` title via static/DOM check if appropriate) and add a focused assertion in `test_app_api.py` checking `GET /openapi.json` `info.title == "Tourenbuch light"`.
- **Rationale:** Prevents accidental regression of either the UI header or the FastAPI title.

## Risks / Trade-offs

- **Risk:** A stale `Tourenbuch 6` string could remain in a doc or test. → **Mitigation:** Run a case-insensitive repo-wide grep for `Tourenbuch` as the final verification step and confirm every remaining `Tourenbuch VI` / `Tourenbuch 6` occurrence is an intentional historical/migration reference.
