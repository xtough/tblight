# Design

## Context

See `proposal.md` for motivation and issue #42 scope.

Currently `README.md` (~340 lines) combines project intro, Windows 11 quickstart, CLI flags, full REST write API documentation, MSL/reorder details, and Firebird 2.1 migration in one English-only file, while `SETUP.md` lists Firebird 2.1 `isql` and `TB6DATENBANK.FDB` under Minimum Requirements. Assets live in `screenshots/` (`tblight-statistics.png` and `tourenbuch-light-social-preview-v2.jpg`). GitHub Pages is configured on `xtough/tblight` with source **GitHub Actions**.

## Goals / Non-Goals

**Goals:**
- Publish an attractive, strictly separated bilingual (EN at `/`, DE at `/de/`) end-user manual to GitHub Pages via VitePress without coupling docs tooling to `frontend/`.
- Consolidate all documentation images under `docs/assets/` (retiring `screenshots/`) and provide reproducible synthetic DE/EN screenshots featuring Elbsandstein pioneers **Oscar Schuster** and **Oliver Perry-Smith** while keeping the existing anonymized `tblight-statistics.png`.
- Keep repo-root `README.md`, `SETUP.md`, `MIGRATION.md`, and `DEVELOPMENT.md` concise, well-scoped, and developer/contributor-oriented.
- Enforce `markdownlint-cli2` (excluding `openspec/**`) and deterministic dead-link verification on every PR before Pages deployment on `main`.

**Non-Goals:**
- Publishing developer, API, or internal reverse-engineering docs (`SETUP.md`, `DEVELOPMENT.md`, `FIREBIRD_INTERNALS.md`, `MIGRATION_FIDELITY.md`, `openspec/`) to GitHub Pages.
- Checking external internet URLs in PR CI (which causes flaky failures when third-party sites throttle or momentarily go offline); dead-link CI focuses on deterministic internal/relative file, image, and page/anchor links.
- Any runtime Python/React application code or SQLite schema changes.

## Decisions

### 1. Isolated VitePress `1.6.4` Package under `docs/`
- **Decision**: Place `package.json` + `package-lock.json` inside `docs/` with `vitepress` (`1.6.4`, latest stable) and `markdownlint-cli2` (`0.25.0`, latest stable). Configure `docs/.vitepress/config.mts` with `base: '/tblight/'`, symmetric `docs/en/` and `docs/de/` source directories, and VitePress `rewrites: { 'en/:rest*': ':rest*' }` so English serves at `/` and German serves at `/de/` while Git browsing stays symmetric. Add `docs/node_modules/`, `docs/.vitepress/cache/`, and `docs/.vitepress/dist/` to `.gitignore`.
- **Rationale**: `frontend/` uses Vite 8 + TypeScript 7, whereas stable VitePress 1.x bundles Vite 5 internally. Isolating `docs/package.json` avoids dependency conflicts, keeps `setup_env.ps1`/`setup_env.sh` lean, and lets contributors work on the app without installing docs tooling.
- **Alternative considered**: Adding VitePress to `frontend/package.json` or using GitHub's default Jekyll. Rejected due to Vite version conflicts and Jekyll's poor bilingual UX / link quirks.

### 2. End-User vs. Technical Documentation Boundary
- **Decision**:
  - **GitHub Pages (`docs/en/`, `docs/de/`) — End-user only**:
    - `index.md`: Home page with `tourenbuch-light-social-preview-v2.jpg` banner, concise value proposition, feature highlights, quick-entry buttons, and acknowledgements (Iven Eissner for 25+ years of Tourenbuch, Jörg Brutscher / `sandsteinklettern.de`).
    - `installation.md`: Windows 11 prebuilt ZIP download, SmartScreen (*More info -> Run anyway*, PSF-signed `runtime\python.exe`), auto-initialization, `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` upgrade-safe storage, portable override, clean shutdown & re-launch.
    - `getting-started.md` / `erste-schritte.md`: First-run initial logbook owner setup on `/personen`, importing standalone `.tblight.zip` starter catalogs (e.g. *Sächsische Schweiz* with Jörg Brutscher / `sandsteinklettern.de` geolocation attribution), and logging a first climb.
    - `user-guide.md` / `benutzerhandbuch.md`: Navigating Areas & Routes (including Alpine/Multi-pitch), Ascents & Day Notes, Persons, and Statistics (with screenshots).
    - `backup-and-catalogs.md` / `sicherung-und-kataloge.md`: Online backups (`.sqlite.zip`/`.sqlite`), full restore with `.previous` rollback, additive catalog import modes (`add-only`, `fill-missing`, `update-metadata`), and `tblight.cmd` subcommands.
    - `migration.md`: Concise end-user walkthrough for migrating a legacy Tourenbuch VI `.fbk.zip` using Firebird 2.1 + `tblight.cmd restore-fdb` / `migrate` / `clean`.
  - **Repository root (English, repo-only)**:
    - `README.md`: Short landing page with badges, banner/hero screenshot, links to EN & DE GitHub Pages manuals, quick pointers to Windows release & contributor setup, acknowledgements, and license.
    - `SETUP.md`: Contributor source setup (Python 3.11+, Node.js 24 LTS+, `setup_env.*`), three ways to obtain `TB6.sqlite`, canonical runtime commands, frontend dev commands — zero Firebird 2.1 requirement.
    - `MIGRATION.md`: Technical / source-checkout Tourenbuch VI migration guide (`fdb_restore.py`, `migrate_to_sqlite.py`, `validate_migration_fidelity.py`, Firebird 2.1 prerequisites & env vars, promotion/rollback, cross-platform checks), cross-linked to `MIGRATION_FIDELITY.md` and `FIREBIRD_INTERNALS.md`.
    - `DEVELOPMENT.md`: Developer workflow, `TB_DB_PATH` testing, CLI `--help`, local release assembly, tests, and local docs preview/lint commands.

### 3. Asset Consolidation & Lightweight Reproducible Screenshots
- **Decision**: Move `screenshots/tourenbuch-light-social-preview-v2.jpg` and `screenshots/tblight-statistics.png` into `docs/assets/` and delete `screenshots/`. Store synthetic DE/EN view screenshots under `docs/assets/de/` and `docs/assets/en/` (`wege.png`, `begehungen.png`, `personen.png`, `datenbank.png`) referenced via relative paths (`../assets/...`) so both VitePress and GitHub's Markdown viewer render them identically. Provide a small standalone script `scripts/capture_doc_screenshots.py` that initializes a temporary canonical DB via `init_db.py`, seeds minimal synthetic Elbsandstein data for **Oscar Schuster** (owner) and **Oliver Perry-Smith** (rope partner), starts `app.py` on a temporary port, and captures the 4 views in `de` and `en` via Playwright.
- **Rationale**: Keeps screenshots 100% free of personal data, avoids over-engineering a synthetic history (the rich anonymized `tblight-statistics.png` covers Statistics in both languages), and makes regenerating screenshots trivial as the UI evolves.

### 4. Deterministic Docs Linting & Dead-Link Verification in CI
- **Decision**:
  - `.markdownlint-cli2.jsonc` at repo root configures pragmatic rules (e.g. disabling overly rigid line-length `MD013`, allowing VitePress frontmatter/HTML where needed, enforcing consistent headings, lists, fences, and blank lines) and ignores `openspec/**`, `**/node_modules/**`, `docs/.vitepress/**`.
  - `docs/package.json` exposes `npm run lint` (`markdownlint-cli2` over `../docs/**/*.md`, `../README.md`, `../SETUP.md`, `../MIGRATION.md`, `../DEVELOPMENT.md`), `npm run check-links` (a lightweight zero-dependency Node script verifying every relative file, image, and heading anchor link across all non-`openspec/` Markdown files in the repo), `npm run build` (`vitepress build`, which enforces `ignoreDeadLinks: false` across all VitePress pages), and `npm run dev`.
  - `.github/workflows/docs.yml` runs `lint`, `check-links`, and `vitepress build` on every PR and push to `main`, and runs `actions/deploy-pages` on `main` (and manual `workflow_dispatch`).
- **Rationale**: Zero external-network flakiness on PRs, zero heavy binary action downloads, instant local parity (`cd docs && npm run lint && npm run check-links && npm run build`), and complete coverage of both VitePress links and repo-root Markdown links.

## Risks / Trade-offs

- **VitePress `rewrites` with relative image paths**: When `docs/en/index.md` is rewritten to `/index.md`, VitePress resolves relative Markdown asset links (`../assets/...`) against the source file path at build time — we will verify the built `docs/.vitepress/dist/` HTML and assets explicitly during implementation.
- **Playwright availability for screenshot script**: `scripts/capture_doc_screenshots.py` is an on-demand maintainer helper (not run in CI); if Playwright/Chromium isn't installed in a contributor's venv, we can run it with `npx playwright` / Playwright MCP or document its one-line invocation clearly.
- **Decoupling & Firebird 2.1 constraints**: No backend/migration coupling introduced; all Firebird migration references strictly specify Firebird 2.1 (`gbak`, `isql`).
