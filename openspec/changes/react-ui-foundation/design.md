# Design

## Context

See `proposal.md` (Why). Current state relevant to the approach:

- `app.py` (FastAPI) serves the legacy UI by mounting `static/` at `/static` and returning
  `static/index.html` for `/`. All data flows through `/api/*` JSON endpoints.
- Request payloads for write endpoints are Pydantic models. **`GET` endpoints return plain
  dicts without response models**, so FastAPI's OpenAPI schema describes paths and parameters
  precisely but response bodies only as untyped JSON.
- `py app.py` runs uvicorn on port 8000 with `reload=True`. `app.state.db_path` is already used
  to inject configuration in tests.
- CI (`.github/workflows/ci.yml`) has a single Python `pytest` job.
- The setup scripts (`scripts/setup_env.ps1` / `.sh`) create the `tb` venv and install
  `requirements.txt`.
- Project rule: **no generated files in git** (this rules out committing build output, and
  also generated source such as API types or route trees).

## Goals / Non-Goals

**Goals:**

- Keep the framework layer thin. Domain logic (formatting, grade/quality display, tag
  parsing, pagination math, and later ranking/aggregation) lives in plain TypeScript modules
  that do not depend on React and are unit-tested with Vitest.
- Keep the single-process runtime: `py app.py` serves API and UI on one origin, with no Node.js
  process at runtime.
- Get type safety from the backend contract without committing generated code.

**Non-Goals:**

- Server-side rendering, React Server Components, or any meta-framework (Next.js, Remix,
  TanStack Start).
- Visual redesign. The port keeps the current dark theme and layout. Small layout
  improvements are allowed where React Aria components require them.
- Changes to `/api/*` behavior, the migration pipeline, or `TB6.sqlite`.

## Decisions

### 1. React 19 + Vite + TypeScript SPA (instead of Svelte 5 / SvelteKit)

**Decision:** React 19, built with Vite, **TypeScript 7** (native compiler) in strict mode,
and the React Compiler enabled through `babel-plugin-react-compiler` with
`@rolldown/plugin-babel` (the stable Babel route; the Rust port in `@vitejs/plugin-react` is
still marked experimental).

**Rationale (future-proofing):**

- React's core API has been stable since hooks (2019).
- Governance has moved to the independent React Foundation.
- The ecosystem is the largest available (npm, Dec 2026: `react` ~1.23B downloads/month vs.
  `svelte` ~48M).
- AI coding agents produce the most reliable code for it.

**Alternatives considered:**

- **Svelte 5 + SvelteKit:** smaller runtime and the least form boilerplate. Rejected because:
  - Its API keeps changing: Svelte 5.62 deprecated legacy mode, `use:` actions, `class:`
    directives and `on:` events, which points to a breaking Svelte 6, and SvelteKit 3.0
    shipped with 20+ breaking changes.
  - AI agents generate Svelte 5 code less reliably.
- **Zero-build options** (modular vanilla JS, Preact + HTM, HTMX): rejected because better
  UX/DX was explicitly preferred over avoiding a build step.

### 2. Plain SPA served by FastAPI (no Node server)

**Decision:**

- Vite builds to `frontend/dist/`.
- An explicit `/api/{rest:path}` route (all methods), registered after the real API routes,
  returns the standard FastAPI JSON 404 (`{"detail": "Not Found"}`) for unknown API paths.
- A catch-all `GET` route, registered last, resolves the dist directory per request from
  `app.state.frontend_dist` (default `frontend/dist`; tests inject a temporary directory,
  using the same pattern as `app.state.db_path`) and:
  - returns an existing file inside `dist/`. Hashed files under `assets/` get
    `Cache-Control: immutable`, everything else `no-cache`.
  - returns 404 for missing files under `assets/` and for paths resolving outside `dist/`
  - otherwise returns `dist/index.html`
- Serving assets through the catch-all instead of a `StaticFiles` mount keeps the dist
  directory configurable per request (a mount fixes its directory at import time).

**Missing build:**

- *Request time:* if `index.html` is absent, the catch-all returns HTTP 503 with a short
  message naming `scripts/setup_env.*` / `npm run build`. `/api/*` is unaffected, so
  `pytest` runs without a frontend build.
- *Startup (`py app.py`):* a preflight check exits with status 1 and the same instructions
  before uvicorn starts. `py app.py --api-only` skips the check, for frontend development and
  API-only use.

**Alternative considered:** failing at import time. Rejected because it would break
`pytest` and any API-only use.

### 3. Development workflow

- `npm run dev` (in `frontend/`) starts the Vite dev server with hot module replacement. It
  proxies `/api` to `http://localhost:8000`.
- The backend runs in parallel with `py app.py --api-only`.
- Production-like checks use `npm run build` followed by `py app.py`.

### 4. Routing: TanStack Router with code-based route definitions

**Decision:** TanStack Router. Routes are defined in code, not file-based.

**Rationale:**

- Type-safe path params and **validated, typed search params**. This is where filter,
  pagination and detail-panel state live (see the `web-ui` spec, "Navigation state is
  addressable by URL"). It scales directly to the nested drill-downs in #2/#4 and the
  slice-and-dice filter state in #7.
- Code-based route definitions avoid the generated `routeTree.gen.ts` that file-based routing
  needs, which keeps the repo free of generated sources. With about five routes, the
  trade-off is negligible. Switching to file-based routing later is mechanical if the route
  count grows.

**Alternative considered:** React Router v7 (library mode). It is more widely used, but its
search params are untyped and it gives less structure for URL-encoded state.

**Route map (1:1 port):**

| Route | Search params | Legacy equivalent |
|---|---|---|
| `/` | — | redirects to `/gebiete` |
| `/gebiete` | `region`, `q` | area grid with filters |
| `/gebiete/$gebietId` | `gipfel` (open summit detail), `weg` (open route detail) | summit list of an area |
| `/wege` | `gebiet`, `grdmin`, `grdmax`, `q`, `page`, `weg` | route list |
| `/begehungen` | `person`, `jahr`, `page`, `beg` | ascent list |
| `/statistik` | — | statistics |

- A detail panel is open exactly when its search param is set.
- Closing the panel navigates back when the previous history entry is the same view, and
  removes the param otherwise. This gives the "Back closes the panel" behavior.

### 5. Data access: TanStack Query + a hand-written typed API client

**Decision:**

1. **Client:** `src/api/client.ts` is a small `fetch` wrapper (`getJson(path, params)`) that
   builds query strings from typed parameter objects, rejects non-2xx responses with an
   `ApiError` (status + detail), and parses JSON.
2. **Endpoints:** `src/api/endpoints.ts` has one typed function per `GET` endpoint the views
   use (e.g. `fetchWege(params: WegeParams): Promise<Page<WegListItem>>`). These functions are
   the only place where URL paths and parameter names appear.
3. **Types:** `src/api/types.ts` holds hand-written request-parameter and response interfaces,
   limited to the fields the views use.
4. **Query layer:** `src/api/queries.ts` wraps the endpoint functions in TanStack Query hooks,
   which handle caching, loading and error states, and retry. They will also handle
   invalidation after mutations in the later write-UI change.

**Why no OpenAPI code generation (yet):**

- The frontend uses **TypeScript 7** (native compiler). At implementation time (Dec 2026):
  - `openapi-typescript` 7.13 requires `typescript ^5.x` and the TypeScript JS compiler API,
    which TS 7 no longer ships.
  - `@hey-api/openapi-ts` 0.99 supports up to TS 6.
- `GET` endpoints have no response models (see Context), so generated types would cover paths
  and parameters, but not response bodies, anyway.
- Without code generation, the frontend build needs no Python, there is no schema export
  script, and no generated sources exist at all.

Full end-to-end typing (Pydantic response models in `app.py` + OpenAPI code generation once
the tooling supports TS 7) is tracked in **#10**.

**Alternatives considered:**

- *TS 6 + `@hey-api/openapi-ts`:* keeps contract-drift detection for paths and parameters,
  but stays one TypeScript major behind and relies on a pre-1.0 generator.
- *TS 6 + `openapi-typescript` via npm `overrides`:* hides a real peer incompatibility.
- *Committing generated types:* violates the project rule against generated files.

### 6. UI components: React Aria Components + CSS Modules + existing design tokens

**Decision:**

- `react-aria-components` provides accessible, unstyled primitives: `Select`, `SearchField`,
  `Button`, `Tabs`/links, `Dialog`/`Modal` for the slide-over, and `Table` where useful.
- `I18nProvider` is set to locale `de-DE`.
- Styling uses Vite's built-in CSS Modules (one `.module.css` per component) plus a global
  `tokens.css` that carries over the custom properties of `static/style.css` (`--bg`,
  `--surface`, `--accent`, ...).

**Rationale:**

- No styling dependency.
- It keeps the current look, which makes a 1:1 port practical.
- React Aria's virtualized `ComboBox` and its German-locale date/calendar components are the
  strongest available fit for the later write forms (route picker over ~16k routes, date
  entry) and the temporal drill-down (#4).

**Alternatives considered:**

- *shadcn/ui + Tailwind:* copies third-party component source into the repo and adds
  Tailwind.
- *Mantine/MUI:* heavy and opinionated, and expensive to move away from.

### 7. Charts: Chart.js, bundled, wrapped in one thin component

**Decision:**

- `chart.js` is installed from npm (removing the CDN dependency) and tree-shaken by
  registering only the bar-chart components used.
- A single `<BarChart>` component creates the chart in an effect, updates it when data
  changes, and destroys it on unmount. There is no `react-chartjs-2` wrapper dependency.
- Whether to switch to Observable Plot is decided in #5/#7. The chart code is isolated behind
  `<BarChart>` to keep that switch cheap.

### 8. Frontend structure (thin framework layer)

```
frontend/
  index.html
  package.json, package-lock.json, vite.config.ts, tsconfig.json, .oxlintrc.json
  src/
    main.tsx              router + query client + I18nProvider bootstrap
    router.tsx            code-based route tree, search-param validation
    api/                  client.ts, endpoints.ts, types.ts, queries.ts
    domain/               framework-free TS: format.ts (grade, quality, tags), pagination.ts (+ *.test.ts)
    components/           Layout, NavTabs, DetailPanel, DataTable, Paginator, FilterBar, BarChart, StateViews
    views/                GebieteView, GipfelListView, WegeView, BegehungenView, StatistikView, detail panels
    styles/               tokens.css, global.css
```

### 9. Setup scripts, Node version, and reproducibility

**Decision:**

- `setup_env.ps1` / `setup_env.sh` additionally:
  - check `node --version` against the documented minimum, failing with the detected and
    required versions
  - run `npm ci` in `frontend/` (strict lockfile install; it fails when the manifest and the
    lockfile disagree)
  - run `npm run build`
- Minimum Node version: **24 LTS**, declared in `package.json` `engines` and in `.nvmrc`. CI
  uses the current Active LTS.
- `.gitignore` adds `frontend/node_modules/` and `frontend/dist/`.

**Distribution options:**

- **A (chosen): local source build.** Node.js is required at setup time.
- **B (rejected permanently): committed build output.**
- **C (deferred, #9): prebuilt release artifact via GitHub Releases.**

### 10. Testing and CI

- **Vitest + Testing Library (jsdom):**
  - unit tests for `domain/*`
  - component/route tests for search-param round-tripping (URL to state to URL), the
    detail-panel open/close behavior, and loading/error/empty states, using a mocked fetch
- **`pytest` additions in `test_app_api.py`:**
  - SPA fallback returns `index.html` for client routes
  - unknown `/api/*` returns a JSON 404
  - missing assets return 404
  - missing build returns 503 while `/api/*` keeps working
  - all of these use a temporary `app.state.frontend_dist`
- **CI:** a new `frontend` job running on `pull_request`/`push` to `main`:
  1. setup-node (current LTS, npm cache)
  2. `npm ci`
  3. `npm run typecheck` (`tsc --noEmit` with TS 7)
  4. `npm run lint` (oxlint)
  5. `npm run test`
  6. `npm run build`
  7. assert `git status --porcelain` is empty, which enforces the rule against committing
     generated output
- The existing `test` job is unchanged apart from the new `pytest` cases.

## Risks / Trade-offs

- **[No automatic contract-drift detection between `app.py` and the frontend]** ? URL paths
  and parameter names live only in `src/api/endpoints.ts`. Component tests use fixtures shaped
  like real API responses. #10 restores generated types once the tooling supports TS 7.
- **[oxlint instead of ESLint]** ? oxlint covers the `react-hooks` rules
  (`rules-of-hooks`, `exhaustive-deps`) but not the React Compiler lint rules from
  `eslint-plugin-react-hooks`. The compiler itself still bails out safely on code it can't
  optimize. Switching back to ESLint + `typescript-eslint` is re-evaluated in #10 once
  `typescript-eslint` supports TS 7.
- **[Node.js becomes a setup prerequisite (BREAKING for existing contributors)]** →
  - The setup scripts give a clear version diagnostic.
  - `SETUP.md` gets a transition note (as required by the Backward-Safe Transition
    requirement).
  - `py app.py --api-only` keeps API-only use working without Node.
  - #9 removes the prerequisite for end users later.
- **[Catch-all route could shadow future backend routes]** → It is registered last, and `/api/`
  is excluded explicitly. `pytest` covers the JSON 404 for unknown API paths.
- **[React Aria Components bundle size]** → Imports are tree-shaken per component. Bundle size
  is reported by `vite build` and reviewed in the PR.
- **[1:1 port drifts from legacy behavior]** → Each view's spec scenarios are taken from the
  legacy behavior. A manual side-by-side check against the legacy UI happens before `static/`
  is deleted.

## Migration Plan

1. Build `frontend/` and the backend serving changes on branch `feat/react-ui-foundation`.
   The legacy UI stays reachable at `/static/index.html` (the `/static` mount is kept and
   excluded from the catch-all) until the port is verified.
2. Verify all four views side by side against the legacy UI, using the same `TB6.sqlite`.
3. Delete `static/` and the old `/static` mount and root route in the same change.
4. Update the setup scripts, CI, and docs, and confirm a clean-clone setup on Windows and on
   one of Linux or macOS (via CI).
5. **Rollback:** revert the merge commit. The legacy UI and setup return unchanged, and there
   is no data or API impact.
