# Tasks

## 1. Package Format, Allowlist Validation & Archive I/O (`catalog_pkg.py`)

- [ ] 1.1 Create `catalog_pkg.py` with the v1 hierarchical JSON schema definitions, per-entity field allowlists for `public` and `share` profiles, GPS coordinate range validation, and `.tblight.json` / `.tblight.zip` reader/writer (reusing `backup_db.py` ZIP path-traversal and size-limit helpers and SHA-256 `manifest.json` verification); verify with unit tests in `test_catalog_pkg.py` covering valid packages, checksum mismatches, unsupported versions, unexpected/personal fields, invalid coordinates, and unsafe/oversized ZIP archives.

## 2. Sanitized Catalog Export CLI (`catalog_pkg.py export` & `validate`)

- [ ] 2.1 Implement `export_catalog()` in `catalog_pkg.py` supporting `--region`, `--area`, and `--summit` slice selection, `public` (default) and `share` profiles, recursive `PRIVAT = 'T'` subtree exclusion, dangling `WEGE.VAR_ZU` cleanup, duplicate-`MSL` warning/omission, readable open/fixed lookup serialization, and deterministic UTF-8 JSON/ZIP output (with `--force` overwrite protection); verify with tests in `test_catalog_pkg.py` confirming zero personal/private/GUID/guidebook field leaks in `public` mode and preserved non-private notes in `share` mode.
- [ ] 2.2 Implement `catalog_pkg.py` CLI (`export`, `validate`, `import`, `--help` / `-h` on root and every subcommand, `TB_DB_PATH` default) and verify every `--help` invocation exits 0 without touching disk and `validate` reports pass/fail accurately in `test_catalog_pkg.py`.

## 3. Additive Import & Merge Engine (`catalog_pkg.py import`)

- [ ] 3.1 Implement read-only dry-run preview (`preview_catalog_import()`) and single-transaction apply (`import_catalog()`) in `catalog_pkg.py` with exact matching (`KEY_BDB`, `KEY_TT`, normalized parent-scoped name), deterministic ambiguity handling + warnings, auto-insertion of unrecognized `LAND`/`SKALEN`/`GESTEINE` rows without strict `LAND.NKZ` validation, canonical fixed-vocabulary validation, and three conflict modes (`add-only`, `fill-missing` default, `update-metadata`); verify all three modes, idempotency, open-lookup creation, and personal-data/`NOTIZ` preservation in `test_catalog_pkg.py`.
- [ ] 3.2 Implement `POSNR` preservation and append-last sibling ordering, two-pass `WEGE.VAR_ZU` resolution, `MSL` merge with duplicate-conflict protection, `VA..VS` attribute merging, pre-import `<db>.previous` online snapshot (skipped with `--no-backup`), `--yes` non-interactive confirmation guard, `PRAGMA foreign_key_check`, and `ANALYZE`; verify fresh `init_db.py` round-trip import, populated-parent append order, rollback on failure, and missing/unconstrained DB rejection in `test_catalog_pkg.py`.

## 4. Backend HTTP API & Typed OpenAPI Contract (`api_models.py`, `app.py`)

- [ ] 4.1 Add Pydantic models (`CatalogImportMode`, `CatalogPackageMetadata`, `CatalogEntityCounts`, `CatalogImportPreview`, `CatalogImportResult`, etc.) in `api_models.py` and expose `POST /api/catalog/import/preview` and `POST /api/catalog/import` in `app.py` with chunked upload size bounds (`TB_MAX_BACKUP_BYTES`), shared `_MAINTENANCE_LOCK` serialization with `/api/backup/restore` (HTTP 409 on contention), `ensure_writable_schema`, automatic `<db>.previous` snapshot, and `invalidate_integrity_cache`; verify with API and OpenAPI tests in `test_app_api.py` covering preview non-mutation, apply + `.previous`, all 3 modes, 400/409/413/422/503 error paths, and offline `scripts/export_openapi.py` schema output.

## 5. Database View Catalog Import UI (`DatenbankView.tsx`)

- [ ] 5.1 Add typed catalog import client wrappers (`previewCatalogImport`, `applyCatalogImport`) in `frontend/src/api/endpoints.ts` and `frontend/src/api/types.ts` derived from the generated OpenAPI schema (no hand-maintained response interfaces), and add localized German and English strings in `frontend/src/i18n/de.ts` and `frontend/src/i18n/en.ts`; verify `npm run generate:api && npm run typecheck` passes cleanly.
- [ ] 5.2 Add the dedicated **Catalog Import** card to `frontend/src/views/DatenbankView.tsx` and `DatenbankView.module.css` (visually separated from full-database SQLite Restore), implementing file selection, conflict mode selection (`fill-missing` default), mandatory Preview before Apply, automatic preview invalidation when file or mode changes, applied summary + `.previous` notice, error display preserving backend detail, and `queryClient.invalidateQueries()` after success; verify with unit/UI tests in `frontend/src/views/DatenbankView.test.tsx` in both German and English.

## 6. Integration Verification & Documentation

- [ ] 6.1 Run the full verification suite (`pytest`, `py scripts/export_openapi.py`, and frontend `npm run generate:api`, `npm run typecheck`, `npm run lint`, `npm test`, `npm run build`) and confirm zero failures and a clean working tree for git-ignored generated contract files.
- [ ] 6.2 Update `CHANGELOG.md` and `.github/development-journal.md` (and `README.md` CLI overview if appropriate) to document `catalog_pkg.py` and Database-tab catalog package import, and verify documented CLI commands match `catalog_pkg.py --help`.

## Workflow follow-up

- Archive the completed `catalog-package-import-export` change after implementation and review are complete.
- Rebase `feat/catalog-package-import-export` onto the latest `main` before opening/merging the PR.
