# Tasks

## 1. Frontend scaffolding and toolchain

- [x] 1.1 Create `frontend/` with Vite + React 19 + TypeScript 7 (strict), the React Compiler enabled in `vite.config.ts` (`babel-plugin-react-compiler` via `@rolldown/plugin-babel`), `engines.node >= 24`, and `.nvmrc`; pin all dependencies to their latest versions. Verify with `npm ci && npm run build` producing `frontend/dist/index.html`.
- [x] 1.2 Add oxlint (TypeScript, React, and react-hooks rules) and the `typecheck` (`tsc --noEmit`) / `lint` / `test` (Vitest + Testing Library, jsdom) scripts. Verify that each script exits 0 on the scaffold.
- [x] 1.3 Configure the Vite dev server proxy `/api` -> `http://localhost:8000`. Verify that `npm run dev` with a running backend loads `/api/regionen` through the proxy.
- [x] 1.4 Extend `.gitignore` with `frontend/node_modules/` and `frontend/dist/`. Verify that `git status --porcelain` is empty after a full build.

## 2. Typed API layer

- [x] 2.1 Implement `src/api/client.ts` (`getJson` with typed query-param serialization that skips empty values, and `ApiError` on non-2xx responses), `src/api/types.ts` (hand-written parameter and response interfaces for the fields the views use), and `src/api/endpoints.ts` (one typed function per `GET` endpoint used). Verify with Vitest tests against a mocked `fetch`: URL and query construction, empty-param omission, JSON parsing, and `ApiError` on 404/500.
- [x] 2.2 Implement `src/api/queries.ts` (TanStack Query hooks per endpoint, with stable query keys derived from the params). Verify with a Vitest test that the same params reuse cached data and different params trigger a new request.

## 3. Backend serving of the frontend (`app.py`)

- [x] 3.1 Replace the root route with a catch-all `GET` route serving `dist` files (hashed `assets/` with immutable caching) or `index.html`, explicitly excluding `/api/` and the legacy `/static/` mount (kept until 6.2). Resolve the dist dir from `app.state.frontend_dist`. Verify with `pytest` cases: a client route returns `index.html`, unknown `/api/x` returns a JSON 404, and a missing `/assets/x.js` returns 404.
- [x] 3.2 Return HTTP 503 with build instructions from the catch-all when `index.html` is missing. Verify with a `pytest` case: 503 on `/wege` while `/api/regionen` still returns 200.
- [x] 3.3 Add the `py app.py` preflight check (exit 1 with instructions when the build is missing) and the `--api-only` flag that skips it. Verify with a `pytest` test of the preflight function and a manual run of both modes.

## 4. App shell, routing, and shared components

- [x] 4.1 Add `src/styles/tokens.css` (custom properties carried over from `static/style.css`) and `global.css`, plus `main.tsx` bootstrap (QueryClient, `I18nProvider locale="de-DE"`, router). Verify that the shell renders with the legacy color scheme.
- [x] 4.2 Define the code-based TanStack Router route tree from design.md (routes, `/` -> `/gebiete` redirect, validated search params with defaults). Verify with Vitest tests that URL -> parsed search -> serialized URL round-trips, including invalid values falling back to defaults.
- [x] 4.3 Implement `Layout` and `NavTabs` (header with active-tab state derived from the route). Verify with a test that navigating between tabs creates history entries and back returns to the previous tab.
- [x] 4.4 Implement `DetailPanel` (React Aria modal slide-over, open state bound to a search param, close = history back when the previous entry is the same view, otherwise param removal). Verify with tests: opening the panel adds a history entry, back closes it, and a direct deep link opens it.
- [x] 4.5 Implement `DataTable`, `Paginator` (using `domain/pagination.ts`), `FilterBar` primitives (React Aria `Select`, `SearchField`, `Button`), and `StateViews` (loading, empty, error with retry). Verify with unit tests for the pagination math and component tests for the empty and error/retry states.
- [x] 4.6 Implement `domain/format.ts` (grade badge text, quality label, tag splitting, display fallbacks for `null`/empty values). Verify with unit tests covering null, empty, and unknown values.

## 5. Views (1:1 port)

- [x] 5.1 Port *Gebiete & Gipfel*: area grid with region filter and case-insensitive name search (`/gebiete?region=&q=`), the area summit list (`/gebiete/$gebietId`), summit detail (`?gipfel=`), and route detail opened from the summit detail. Verify with component tests for the spec scenarios "Filter areas by region and text", "Drill down from area to summit detail", "No matching areas", and "Back returns from a drill-down step".
- [x] 5.2 Port *Wege*: filters (area, min/max grade, search), applied via button or Enter, pagination, and route detail (`?weg=`). Verify with component tests for "Filter routes by grade range", "Route detail content", and "Reload restores filtered page".
- [x] 5.3 Port *Begehungen*: person and year filters, pagination (newest first), and ascent detail with rope team (`?beg=`). Verify with component tests for "Filter ascents by person and year" and "Ascent detail shows rope team".
- [x] 5.4 Port *Statistik*: summary cards and the four bar charts via a bundled, tree-shaken `chart.js` behind a single `<BarChart>` component (create/update/destroy lifecycle). Verify with a component test that four charts mount and unmount without leaked instances, plus a manual check against the legacy view.
- [x] 5.5 Verify the spec scenario "Offline use": with the network disconnected (or the browser offline mode), open every view and confirm in DevTools that no requests go to external hosts.

## 6. Legacy removal

- [x] 6.1 Compare all four views side by side with the legacy UI on the same `TB6.sqlite` (filters, counts, detail contents, charts), and record any intentional deviations in `.github/development-journal.md`. Verify that the comparison checklist is complete with no unexplained differences.
- [x] 6.2 Delete `static/index.html`, `static/app.js`, `static/style.css`, the `/static` mount and its catch-all exclusion, and any remaining references. Verify with `pytest` and `rg "static/"` showing no stale references in code or docs.

## 7. Setup scripts and CI

- [x] 7.1 Extend `scripts/setup_env.ps1` and `scripts/setup_env.sh`: check the Node.js version (clear failure naming the detected and minimum versions), `npm ci` in `frontend/`, then `npm run build`. Verify on Windows with a fresh clone (UI served by `py app.py` with no extra steps) and with an intentionally missing Node.js (diagnostic message).
- [ ] 7.2 Add the `frontend` job to `.github/workflows/ci.yml` (setup-node LTS with npm cache, `npm ci`, typecheck, lint, test, build, `git status --porcelain` must be empty). Verify that the job passes on the PR and that the Linux run covers the non-Windows setup path.

## 8. Documentation

- [ ] 8.1 Update `README.md` and `SETUP.md`:
  - Node.js prerequisite and minimum version
  - setup flow
  - dev workflow (`py app.py --api-only` + `npm run dev`)
  - canonical commands
  - transition note for existing contributors
  - the A/B/C distribution note pointing to #9

  Verify by following `SETUP.md` verbatim in a fresh clone.
- [ ] 8.2 Create `.github/development-journal.md` (software stack, key decisions from design.md including React over Svelte and the no-generated-files rule, core features). Update the `openspec/config.yaml` context tech-stack line to "Python, FastAPI, sqlite3; React 19 + TypeScript + Vite SPA". Verify that `openspec validate react-ui-foundation --strict` still passes.
- [ ] 8.3 Add a `CHANGELOG.md` entry under `[Unreleased]` (new React UI with URL-addressable navigation, offline assets, Node.js setup prerequisite marked as breaking, legacy UI removed). Verify that the entry follows the Keep a Changelog format.

## Workflow follow-up

- Rebase onto latest `origin/main`, open the PR, and confirm both CI jobs pass.
- Archive the change with `/opsx:archive` after merge, then verify that the `web-ui` and `platform-independent-setup` main specs are updated.
