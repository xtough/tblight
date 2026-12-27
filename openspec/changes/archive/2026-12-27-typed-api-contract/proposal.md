# Proposal

## Why

The FastAPI backend (`app.py`) currently returns untyped `dict`s without Pydantic response models, and the React + TypeScript 7 frontend maintains a 560-line hand-written copy of request/response interfaces (`frontend/src/api/types.ts`) and manual fetch wrappers (`frontend/src/api/client.ts`). As a result, contract drift between backend endpoints and the UI goes undetected at build time — a growing risk as upcoming CRUD capabilities (#23) expand the API surface.

With `openapi-typescript` in permanent maintenance mode (Sep 2026) and `@hey-api/openapi-ts` lacking a stable TypeScript 7 release, `openapi-typekit` 1.0.0 and `openapi-typekit-fetch` 1.0.0 now provide a lightweight, TypeScript-7-native drop-in toolchain that removes the original blocker tracked in issue #10.

## What Changes

- **Backend response models (`app.py` / `api_models.py`)**: Declare explicit Pydantic `response_model` definitions for all JSON API endpoints (`GET`, `POST`, `PUT`, `DELETE`), tighten tree `level` query parameters to `Literal[...]` enums with discriminated-union responses, and annotate OpenAPI metadata for the two binary backup routes (`GET /api/backup`, `POST /api/backup/restore`) while preserving existing runtime behavior (including HTTP 200 `{}` for missing detail records).
- **Offline OpenAPI export (`scripts/export_openapi.py`)**: Add a minimal, zero-DB, zero-server Python script that exports `app.app.openapi()` to a git-ignored JSON file (`frontend/src/api/openapi.generated.json`).
- **Frontend OpenAPI codegen + typed fetch client (`frontend/`)**:
  - Add `openapi-typekit` (devDependency) to generate git-ignored TypeScript types (`frontend/src/api/schema.generated.ts`) from the exported OpenAPI schema.
  - Add `openapi-typekit-fetch` (dependency) and replace the hand-written JSON request helpers in `frontend/src/api/client.ts` and `frontend/src/api/endpoints.ts` with a thin `ApiError`-throwing wrapper around `createClient<paths>()`, keeping binary backup download/upload behavior intact.
  - Replace hand-written interfaces in `frontend/src/api/types.ts` with type aliases derived from the generated `components['schemas']` / `paths`, keeping all existing view and domain imports stable.
  - Wire frontend scripts (`dev`, `build`, `typecheck`, `test`) and setup scripts (`scripts/setup_env.ps1`, `scripts/setup_env.sh`) so generated artifacts are produced automatically and excluded from git via `.gitignore`.
- **Minimalist CI pipeline (`.github/workflows/ci.yml`)**: Run `scripts/export_openapi.py` exactly once in the `test` job, publish `openapi.generated.json` as a workflow artifact, and have the `frontend` job (`needs: test`) download it and run `openapi-typekit` before `typecheck`, `lint`, `test`, and `build` — avoiding duplicate Python setup or redundant schema export.

## Capabilities

### New Capabilities
- `api-contract`: End-to-end OpenAPI API contract covering explicit backend response schemas, offline OpenAPI export, generated frontend types and typed client verification, git-ignored generated artifacts, and single-export CI contract drift detection.

### Modified Capabilities
<!-- No existing spec requirements change; all existing runtime API and UI behaviors are preserved. -->

## Impact

- **Backend**: `app.py` (response models, `Literal` tree levels, `JSONResponse({})` for missing detail records, backup route OpenAPI annotations), new `api_models.py` (or dedicated Pydantic response model module), `scripts/export_openapi.py`, `test_app_api.py`.
- **Frontend**: `frontend/package.json` & `frontend/package-lock.json` (`openapi-typekit` devDep, `openapi-typekit-fetch` dep, codegen scripts), `frontend/src/api/client.ts`, `frontend/src/api/endpoints.ts`, `frontend/src/api/types.ts`, `frontend/src/api/client.test.ts`, `frontend/src/api/queries.test.tsx`.
- **Setup, CI & Docs**: `.gitignore`, `scripts/setup_env.ps1`, `scripts/setup_env.sh`, `.github/workflows/ci.yml`, `DEVELOPMENT.md`, `.github/development-journal.md`, `CHANGELOG.md`.
- **Tracked issue**: Closes #10.
