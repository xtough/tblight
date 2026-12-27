# Tasks

## 1. Backend Pydantic Response Models & OpenAPI Schema Completeness

- [x] 1.1 Create `api_models.py` defining Pydantic response models for all `/api/` endpoints (lookups, owner, paginated lists via generic `PageResponse[T]`, geographic hierarchy details, `GipfelDetail`/`WegDetail`/`BegehungDetail` with all columns relied upon by UI and tests, discriminated-union tree responses for `/api/wege/tree` and `/api/begehungen/tree`, temporal year/month/day responses, `Tagesnotiz`, `Stats`, `DeleteResult`, `BackupStatus`, and `BackupRestoreResult`) and verify `python -c "import api_models"` succeeds cleanly.
- [x] 1.2 Wire `response_model=...` onto every JSON API route in `app.py`, tighten tree `level` query params to `Literal[...]`, return `JSONResponse({})` for missing records in the 7 detail `GET` endpoints, and annotate `GET /api/backup` (`FileResponse` + binary `application/zip` / `application/vnd.sqlite3` OpenAPI media types) and `POST /api/backup/restore` (`response_model=BackupRestoreResult`); verify all existing tests in `pytest -v` pass with zero regressions.
- [x] 1.3 Add OpenAPI contract tests in `test_app_api.py` verifying that every JSON `/api/` operation publishes a non-empty typed `200`/`201` schema, tree endpoints publish enumerated `level` params and discriminated unions, `GET /api/backup` publishes binary media types, and missing detail IDs still return HTTP 200 `{}`; verify `pytest test_app_api.py -v` passes.

## 2. Offline OpenAPI Export & Git-Ignore Plumbing

- [ ] 2.1 Add `scripts/export_openapi.py` (with `--help`, defaulting output to `frontend/src/api/openapi.generated.json`) to export `app.app.openapi()` without starting a server or requiring `TB6.sqlite`, and add a pytest test in `test_app_api.py` running the script against a nonexistent `TB_DB_PATH` and verifying valid OpenAPI 3.1 JSON output.
- [ ] 2.2 Add `frontend/src/api/openapi.generated.json` and `frontend/src/api/schema.generated.ts` to `.gitignore` and verify `git status --porcelain` stays clean after exporting the schema.

## 3. Frontend OpenAPI Codegen & Typed Fetch Client

- [ ] 3.1 Install pinned `openapi-typekit@1.0.0` (devDependency) and `openapi-typekit-fetch@1.0.0` (dependency) in `frontend/package.json` / `frontend/package-lock.json`, add `frontend/scripts/codegen.mjs` (local export + `openapi-typekit`, or `--from-file` / `CI` / `TB_SKIP_OPENAPI_EXPORT=1` for `openapi-typekit`-only), wire `codegen` into frontend scripts (`dev`, `build`, `typecheck`, `test`), and verify `npm run codegen` produces `frontend/src/api/schema.generated.ts` cleanly.
- [ ] 3.2 Refactor `frontend/src/api/client.ts` to wrap `createClient<paths>({ baseUrl: '' })` with `cleanQuery` (omitting `''`, `null`, `undefined`) and `ApiError`-throwing response unwrapping while retaining `getBlob` and `postBinaryJson`; update `frontend/src/api/endpoints.ts` to issue typed `client.GET`/`POST`/`PUT`/`DELETE` calls and `frontend/src/api/types.ts` to re-export domain aliases from generated `components['schemas']` and `paths`; verify `npm run typecheck` and `npm run lint` pass with zero errors.
- [ ] 3.3 Update and expand `frontend/src/api/client.test.ts` and `frontend/src/api/queries.test.tsx` to cover typed client query cleaning (`''`/`null`/`undefined`), `ApiError` status/detail extraction on 4xx/5xx responses, and binary backup helpers; verify `npm run test` and `npm run build` pass.

## 4. Setup Scripts, Single-Export CI Pipeline & Documentation

- [ ] 4.1 Update `scripts/setup_env.ps1` and `scripts/setup_env.sh` to run `scripts/export_openapi.py` once using the created venv before `npm run build` (with `TB_SKIP_OPENAPI_EXPORT=1` so export is not duplicated) and verify syntax and local execution path.
- [ ] 4.2 Update `.github/workflows/ci.yml` so the `test` job runs `python scripts/export_openapi.py frontend/src/api/openapi.generated.json` once and uploads it via `actions/upload-artifact`, and the `frontend` job (`needs: test`) downloads the artifact and runs `npm run codegen` before `typecheck`, `lint`, `test`, `build`, and the clean-`git-status` check without installing Python in `frontend`.
- [ ] 4.3 Update `DEVELOPMENT.md`, `.github/development-journal.md`, and `CHANGELOG.md` to document the OpenAPI contract workflow, `openapi-typekit` + `openapi-typekit-fetch` stack decision, and CI artifact handoff.

## 5. End-to-End Verification

- [ ] 5.1 Run full verification locally: `pytest -v`, `npm run typecheck`, `npm run lint`, `npm run test`, `npm run build`, a deliberate negative drift check (temporarily confirming a mismatched field fails `npm run typecheck`), and confirm `git status --porcelain` shows zero untracked generated files.

## Workflow follow-up

- Archive the change (`openspec archive typed-api-contract`) after implementation and PR review pass.
