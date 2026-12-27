# Design

## Context

See `proposal.md` for motivation and scope. Current technical constraints shaping this design:

- **Backend (`app.py`, FastAPI 0.139.0, Pydantic 2.13.4)**: 41 API routes across 31 paths emitting OpenAPI `3.1.0`. Six Pydantic request models exist (`GipfelPayload`, `WegPayload`, `SeilschaftEntry`, `BegehungPayload`, `TagesnotizCreatePayload`, `TagesnotizUpdatePayload`), and zero routes declare `response_model`. Three detail helpers (`_fetch_gipfel_detail`, `_fetch_weg_detail`, `_fetch_begehung_detail`) use `SELECT <alias>.*`, and seven detail `GET` endpoints return `{}` (HTTP 200) when an ID is missing (covered by `web-ui` spec and `test_app_api.py`).
- **Frontend (`frontend/`, React 19, TypeScript 7.1.2, Vite 8, TanStack Query 5)**: Uses native TS 7 (`tsc --noEmit`, `moduleResolution: "bundler"`, `strict`, `noUncheckedIndexedAccess`, `verbatimModuleSyntax`). Twenty-two view/domain/test files import named types from `frontend/src/api/types.ts`, and UI error boundaries (`StateViews.tsx`, `TagesnotizEditor.tsx`) expect non-2xx responses to throw `ApiError(status, detail)`.
- **Repository rules**: No generated files in git (enforced by CI's `git status --porcelain` check). `TB6.sqlite` remains the sole contract between migration and the application; this change touches only the web API and frontend layers (zero coupling with migration code).

## Goals / Non-Goals

**Goals:**
- Single source of truth for all `/api/` request parameters, request bodies, and response shapes in Python/Pydantic.
- End-to-end compile-time verification of paths, path/query params, JSON bodies, and JSON responses in TypeScript 7.1 without dual-TypeScript workarounds.
- Zero duplicate OpenAPI export in CI and zero Python setup in the CI `frontend` job.
- Stable named type exports in `frontend/src/api/types.ts` so the 22 view/domain/test importers require minimal or no churn.

**Non-Goals:**
- Changing runtime HTTP status codes (in particular, missing detail `GET` endpoints keep returning HTTP 200 `{}` to preserve `web-ui` spec and test compatibility).
- Runtime response validation in the browser (e.g., Zod); FastAPI/Pydantic already validates responses on the server.
- Replacing `oxlint` with `typescript-eslint` (separate open question; `typescript-eslint` still lacks TS 7 support).
- Introducing per-endpoint generated SDK functions or TanStack Query hook codegen.

## Decisions

### 1. Dedicated `api_models.py` module for Pydantic response models
- **Decision**: Place all Pydantic response models in a focused `api_models.py` module imported by `app.py` (keeping `app.py`, already ~2,600 lines, readable and avoiding further bloat).
- **Schema details**:
  - Use a generic `PageResponse[T]` (`total`, `page`, `page_size`, `items: list[T]`) for paginated endpoints (`/api/gipfel`, `/api/wege`, `/api/begehungen`).
  - Tighten `GET /api/wege/tree` and `GET /api/begehungen/tree` `level` query params to `Literal[...]` and type their responses as `Annotated[Union[...], Field(discriminator="level")]` so OpenAPI emits clean discriminated unions matching the existing frontend narrowing logic.
  - Explicitly declare every column required by the UI and `test_app_api.py` on `GipfelDetail`, `WegDetail`, and `BegehungDetail` (including `PRIVAT`, `INDATE`, `LASTUPDATE`, `TYP`, `QG`, `GPS_B`, `GPS_L`, `NAME2`, `VAR_ZU`, `BEG_GUID`, etc. from the `SELECT *` queries).
  - For the 7 detail `GET` endpoints that return `{}` on missing ID, return `JSONResponse({})` when the lookup returns `None`. In FastAPI, returning a `Response` subclass bypasses `response_model` validation while still publishing the exact model (e.g., `LandDetail`, `WegDetail`) in the OpenAPI schema — avoiding noisy `Detail | Record<string, never>` unions across all detail views while preserving HTTP 200 `{}` verbatim.
  - For `DELETE` endpoints, declare `DeleteResult` (`deleted: dict[str, int]`) or `TagesnotizDeleteResult` so every write endpoint also has an explicit response schema.
  - For `GET /api/backup`, set `response_class=FileResponse` and `responses={200: {"content": {"application/zip": {"schema": {"type": "string", "format": "binary"}}, "application/vnd.sqlite3": {"schema": {"type": "string", "format": "binary"}}}}}` so FastAPI does not emit a bogus `application/json: {}` schema.
  - For `POST /api/backup/restore`, declare `response_model=BackupRestoreResult` (and optional `openapi_extra` documenting `application/octet-stream` / `application/zip` binary upload).
- **Alternatives considered**:
  - *Changing missing detail `GET` endpoints to HTTP 404*: Cleaner REST semantics, but breaks the existing `web-ui` spec ("or `{}` when missing"), `test_app_api.py`, and 7 React detail panes (`!data.ID`). Out of scope for #10.
  - *Keeping models inline in `app.py`*: Adds ~300 lines to an already 2,600-line file.

### 2. Toolchain: `openapi-typekit` 1.0.0 + `openapi-typekit-fetch` 1.0.0 (Option B)
- **Decision**: Use `openapi-typekit` (`devDependency`, 1 runtime dep `js-yaml`, no `typescript` compiler dependency) to generate `frontend/src/api/schema.generated.ts`, and `openapi-typekit-fetch` (`dependency`, 0 deps, ~3.4 kB gzipped, CI-tested against `typescript@7.1.2` + `bundler`) as the underlying typed HTTP client.
- **Rationale**:
  - `openapi-typescript` is in permanent maintenance mode (Sep 2026) and requires TS 5's JS compiler API.
  - `@hey-api/openapi-ts` has no stable TS 7 release (`@next` prerelease only, inactive since Sep 2026, generates heavyweight per-operation SDKs, trips `<0.97.3` security advisory scanners).
  - `openapi-typesafe` is still in RC (`1.0.0-rc.16`), pulls `@redocly/openapi-core`, and ships a larger client (4.5 kB).
  - Both `openapi-typekit` and `openapi-typesafe` emit the standard `openapi-typescript` `paths` / `components` contract, so switching later if needed is localized to `frontend/package.json` and `frontend/src/api/client.ts`.

### 3. Thin `ApiError`-throwing adapter in `frontend/src/api/client.ts`
- **Decision**: Wrap `createClient<paths>({ baseUrl: '' })` inside `frontend/src/api/client.ts` with minimal helpers (`unwrap` / `cleanQuery`) that:
  1. Strip `''`, `null`, and `undefined` query values (matching current `buildUrl` behavior so empty search inputs do not send `?search=` to FastAPI).
  2. Convert any `{ error, response }` result into `throw new ApiError(response.status, extractDetail(error))` so TanStack Query, `StateViews.tsx`, and `TagesnotizEditor.tsx` continue working unchanged.
  3. Preserve `getBlob` (for `GET /api/backup` with `Content-Disposition` filename extraction) and `postBinaryJson` (for raw-stream `POST /api/backup/restore`, typed with generated `BackupRestoreResult`), keeping binary streaming simple and tested.
- **Type aliases in `frontend/src/api/types.ts`**: Re-export clean domain-friendly aliases from `components['schemas']` (and query parameter types from `paths['/api/...']['get']['parameters']['query']`) so all 22 existing importers (`views/`, `domain/`, `components/`, `test/fixtures.ts`) stay readable and don't couple directly to generated paths.

### 4. Offline OpenAPI export & single-export CI handoff
- **Decision**:
  - Add `scripts/export_openapi.py` accepting an output path (defaulting to `frontend/src/api/openapi.generated.json`), importing `app.app` and writing `json.dumps(app.app.openapi(), indent=2, sort_keys=True) + "\n"`. Requires no DB file and no running server.
  - Add `frontend/src/api/openapi.generated.json` and `frontend/src/api/schema.generated.ts` to `.gitignore`.
  - **Frontend codegen script (`frontend/scripts/codegen.mjs`) & npm scripts**:
    - `codegen`: runs `node scripts/codegen.mjs` — when `CI=true` or `--from-file` is passed, it requires `src/api/openapi.generated.json` to exist and runs only `openapi-typekit src/api/openapi.generated.json -o src/api/schema.generated.ts`; otherwise (local dev), it refreshes `src/api/openapi.generated.json` via `../scripts/export_openapi.py` (resolving `TB_PYTHON` / `../tb` / `../.venv` / `python`) and then runs `openapi-typekit`.
    - Wire `predev`, `prebuild`, `pretypecheck`, and `pretest` (or explicit `codegen` step) so generated types are always up to date before running Vite, `tsc`, or Vitest, while `CI` runs `npm run codegen -- --from-file` once after downloading the artifact (and `setup_env.*` exports once with its known `$pythonExe` before `npm run build` with `TB_SKIP_OPENAPI_EXPORT=1` so `export_openapi.py` never runs twice).
- **Why that local/CI split is ideal**:
  - **CI**: `export_openapi.py` runs **strictly once** in `test`, uploaded as an artifact; `frontend` (`needs: test`) downloads the artifact and runs `openapi-typekit` only. Zero redundant export, zero Python in the `frontend` job.
  - **Local dev**: `npm run typecheck`, `npm run build`, and `npm run dev` automatically reflect the latest `app.py` edits without remembering a separate sync command, while `setup_env.*` exports once using the freshly created venv.

```
CI pipeline (single export, no Python in frontend job):
  [test job]
    pip install -> pytest -> python scripts/export_openapi.py -> upload artifact
                                                                       |
  [frontend job, needs: test]                                          v
    download artifact -> npm ci -> npm run codegen -> typecheck -> lint -> test -> build

Local dev:
  app.py + api_models.py -> scripts/export_openapi.py -> openapi.generated.json (git-ignored)
                         -> openapi-typekit           -> schema.generated.ts    (git-ignored)
                         -> tsc / vitest / vite build
```

## Risks / Trade-offs

- **Risk: Solo-maintained 1.0.0 npm packages (`openapi-typekit` / `openapi-typekit-fetch`)** → **Mitigation**: Pin exact versions in `frontend/package.json` (already our convention) and `npm ci` strict lockfile; `openapi-typekit` is dev-only with 1 dep (`js-yaml`), `openapi-typekit-fetch` has 0 deps (~3.4 kB), both publish with signed npm provenance under MIT, and both are isolated behind `frontend/src/api/` using the standard `openapi-typescript` `paths` shape (trivial 1-package swap to `openapi-typesafe` or another generator later).
- **Risk: Pydantic `response_model` filtering out a column currently used by UI or tests** → **Mitigation**: Audit every query in `app.py` and every assertion in `test_app_api.py` and `frontend/src/` when authoring `api_models.py`; add a dedicated pytest contract test that inspects `app.app.openapi()` to assert zero untyped `{}` JSON success schemas and runs all endpoints against fixture DBs.
- **Risk: FastAPI OpenAPI 3.1 optional query params (`anyOf: [int, null]`) vs frontend `undefined`** → **Mitigation**: `openapi-typekit` emits `number | null | undefined` for optional nullable query params; our `cleanQuery` helper strips `null`, `undefined`, and `''` before passing to `openapi-typekit-fetch`, verified by unit tests in `frontend/src/api/client.test.ts`.
- **Risk: CI wall-clock time increases slightly because `frontend` waits for `test`** → **Mitigation**: Accepted per user preference for minimalism and single-export simplicity; `test` takes ~15–25s, so total pipeline time remains fast while eliminating duplicate Python setup.
