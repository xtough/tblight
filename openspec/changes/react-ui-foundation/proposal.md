# Proposal

## Why

The current UI (`static/index.html`, `static/app.js`, `static/style.css`) is a hand-written
vanilla JS page that builds HTML from strings. That was enough for read-only browsing.
The backlog builds on top of the existing `write-api`:

- nested drill-downs (#2, #4)
- a partner picker (#3)
- difficulty statistics (#5)
- a map (#6)
- slice-and-dice analytics (#7)
- tick lists (#8)
- write forms

These need componentized UI state, URL-addressable navigation, and type-safe access to the
API. Putting a maintainable foundation in place now, before any of these features, keeps
each later feature change small and stops the string-templating approach from spreading.

## What Changes

- **New frontend foundation:** a React + TypeScript single-page application in `frontend/`,
  built with Vite and served by the existing FastAPI backend (`app.py`). FastAPI stays the
  only backend, with no Node.js server at runtime.
- **1:1 functional port** of the four existing views (*Gebiete & Gipfel*, *Wege*,
  *Begehungen*, *Statistik*), including filters, pagination, the detail slide-over panels,
  and charts. No new features.
- **URL-addressable navigation:** views, filters, pagination, and open detail panels are
  reflected in the URL. Deep links, bookmarks, and browser back/forward then work, which the
  current UI cannot do.
- **Offline-capable assets:** the chart library is bundled with the app instead of being
  loaded from a CDN.
- **Typed API client:** a small hand-written client with typed request parameters and
  response interfaces. Generating it from FastAPI's OpenAPI schema is deferred to #10, because
  the generators do not support TypeScript 7 yet.
- **Backend serving changes (`app.py`):**
  - serve the built frontend
  - return the app shell for client-side routes outside `/api`
  - report a missing frontend build clearly instead of failing silently
- **BREAKING (setup):** Node.js (current LTS) becomes a required setup prerequisite.
  `scripts/setup_env.ps1` / `scripts/setup_env.sh` install the frontend dependencies
  reproducibly and build the frontend. Generated build output is never committed.
- **Removal:** the legacy `static/` vanilla UI is deleted once the port is complete. There is
  no parallel operation of two UIs.
- **CI:** an additional frontend job (dependency install, type check, lint, unit tests,
  production build) next to the existing `pytest` job.

Out of scope (tracked separately):

- backlog features #2–#8
- write/edit forms in the UI
- a prebuilt release package (#9)

## Capabilities

### New Capabilities

- `web-ui`: the browser user interface served by the backend. It covers how the UI is
  delivered (app shell, client-side route fallback, missing-build reporting) and
  URL-addressable navigation (deep links, history, view/filter/detail state in the URL). It
  also covers the browsing views ported from the legacy UI (areas and summits, routes,
  ascents, statistics) and offline asset delivery.

### Modified Capabilities

- `platform-independent-setup`:
  - Node.js is added as a required runtime dependency, with diagnostics when it is missing.
  - The dependency installation contract now covers the frontend dependencies and the
    frontend build.
  - Reproducible frontend installs from a committed lockfile are required.
  - Generated frontend build output must not be committed.

## Impact

- **New:** `frontend/`, containing `package.json`, `package-lock.json`, Vite/TypeScript/oxlint
  config, `src/`, and Vitest tests. `frontend/dist/` and `frontend/node_modules/` are
  git-ignored.
- **`app.py`:** static asset mount, SPA fallback route, and a preflight check for the frontend
  build in `py app.py`. The JSON API (`/api/*`) is unchanged.
- **Removed:** `static/index.html`, `static/app.js`, `static/style.css`. The design tokens from
  `style.css` carry over into the new frontend.
- **`scripts/setup_env.ps1`, `scripts/setup_env.sh`:** Node.js check, `npm ci`, and frontend
  build.
- **`.github/workflows/ci.yml`:** new frontend job. A `pytest` test covers the SPA fallback.
- **Docs:** `README.md`, `SETUP.md`, `CHANGELOG.md`, the new `.github/development-journal.md`,
  and the tech-stack line in the context of `openspec/config.yaml`.
- **New dependencies (frontend only):** React, React DOM, TypeScript 7, Vite, React Compiler,
  TanStack Router, TanStack Query, React Aria Components, Chart.js, Vitest, Testing Library,
  oxlint. All are pinned to their latest versions at implementation time.
- No changes to the migration pipeline, `TB6.sqlite`, the fidelity gate, or Firebird tooling.
