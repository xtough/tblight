# Tasks

## 1. VitePress Site Scaffolding, Assets & Linting Config

- [x] 1.1 Update `.gitignore` to ignore `docs/node_modules/`, `docs/.vitepress/cache/`, and `docs/.vitepress/dist/`, move `screenshots/tourenbuch-light-social-preview-v2.jpg` and `screenshots/tblight-statistics.png` into `docs/assets/`, and remove the empty `screenshots/` directory; verify assets exist under `docs/assets/` and `screenshots/` is gone.
- [x] 1.2 Create isolated `docs/package.json` (`vitepress` `1.6.4`, `markdownlint-cli2` `0.25.0`), `docs/.vitepress/config.mts` (English at `/` via `rewrites`, German at `/de/`, `base: '/tblight/'`, `ignoreDeadLinks: false`, local search, DE/EN sidebars and switcher), `.markdownlint-cli2.jsonc` (explicitly excluding `openspec/**`), and `docs/scripts/check-links.mjs` (offline relative file/image/anchor link verifier across non-`openspec/` Markdown files); run `npm install` in `docs/` to generate `docs/package-lock.json` and verify `git status` shows no ignored build artifacts.

## 2. Anonymized DE & EN Web UI Screenshots

- [x] 2.1 Add a small reusable synthetic-DB screenshot script (`scripts/capture_doc_screenshots.py`) seeding a temporary canonical database with fictional Elbsandstein pioneers **Oscar Schuster** (owner) and **Oliver Perry-Smith** (rope partner) and capture 8 lightweight PNGs (`wege.png`, `begehungen.png`, `personen.png`, `datenbank.png` in `docs/assets/en/` and `docs/assets/de/`); visually verify every generated screenshot contains zero real personal data and matches its target language.

## 3. Bilingual End-User Documentation (`docs/en/` & `docs/de/`)

- [x] 3.1 Author strictly English end-user documentation in `docs/en/` (`index.md` with start-screen banner + attributions to Iven Eissner and Jörg Brutscher/`sandsteinklettern.de`, `installation.md`, `getting-started.md`, `user-guide.md`, `backup-and-catalogs.md`, `migration.md`) referencing `../assets/` screenshots; verify `npm run lint` passes on `docs/en/`.
- [x] 3.2 Author strictly German end-user documentation in `docs/de/` (`index.md` with start-screen banner + attributions to Iven Eissner and Jörg Brutscher/`sandsteinklettern.de`, `installation.md`, `erste-schritte.md`, `benutzerhandbuch.md`, `sicherung-und-kataloge.md`, `migration.md`) with zero mixed English labels inline and matching `../assets/de/` screenshots (plus shared anonymized `tblight-statistics.png`); verify `npm run lint`, `npm run check-links`, and `npm run build` succeed in `docs/`.

## 4. Refactored Repo-Only Developer & Technical Migration Docs

- [x] 4.1 Refactor `README.md` into a concise project landing page linking to the EN/DE GitHub Pages manuals, Windows 11 quickstart, and developer/migration docs (including acknowledgements for Iven Eissner and Jörg Brutscher/`sandsteinklettern.de`), refactor `SETUP.md` to remove Firebird 2.1 from mandatory prerequisites and present the three ways to obtain `TB6.sqlite`, create dedicated `MIGRATION.md` holding all technical/source-checkout Firebird 2.1 migration instructions cross-linked to `MIGRATION_FIDELITY.md` and `FIREBIRD_INTERNALS.md`, and update `DEVELOPMENT.md` with local docs lint/preview commands; verify `npm run lint` and `npm run check-links` pass across all linted docs.

## 5. GitHub Pages CI Workflow, Changelog & Full Verification

- [x] 5.1 Add `.github/workflows/docs.yml` running `markdownlint-cli2`, offline internal link checks, and `vitepress build` on PRs and pushes to `main`, plus `actions/deploy-pages` on `main` (and `workflow_dispatch`), and update `CHANGELOG.md` and `.github/development-journal.md`; verify workflow YAML syntax and `openspec validate split-user-and-migration-docs --strict`.
- [x] 5.2 Run full verification (`cd docs && npm run lint && npm run check-links && npm run build`, inspect built HTML/assets in `docs/.vitepress/dist/`, verify `git status` has no untracked build output, and verify backend `pytest` smoke / `openspec validate split-user-and-migration-docs --strict`).

## Workflow follow-up

- Review PR, CI checks, and deployed GitHub Pages site, then archive `split-user-and-migration-docs` before merging.
