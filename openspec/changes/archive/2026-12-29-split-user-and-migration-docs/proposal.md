# Proposal

## Why

`README.md` and `SETUP.md` currently present Firebird 2.1 migration (`fdb_restore.py`, `migrate_to_sqlite.py`) as primary setup steps and mix project overview, end-user usage, API details, and legacy Tourenbuch VI migration inside one long English-only `README.md`. Now that Firebird-free database bootstrap (#41), catalog packages (#44, #45), initial logbook owner setup (#79), and the prebuilt Windows 11 release package (#9) have shipped, most users start from scratch rather than migrating legacy Firebird backups; they need a clean, bilingual (EN/DE) web manual hosted on GitHub Pages, while developer and TB6 migration docs stay cleanly separated in the repository (issue #42).

## What Changes

- **Bilingual End-User Documentation & GitHub Pages (`docs/`)**:
  - Add an isolated VitePress documentation package (`docs/package.json`, `docs/.vitepress/config.mts`) hosting **end-user documentation only** on GitHub Pages (English at `/`, German at `/de/`, top-bar `DE | EN` switcher, built-in local search).
  - Author strictly separated English (`docs/en/`) and German (`docs/de/`) end-user guides with zero mixed bilingual terms: Start/Home (with `tourenbuch-light-social-preview-v2.jpg` banner), Windows 11 Installation & Safe Upgrades, Getting Started (initial owner setup, Elbsandstein starter catalog import, attribution to **Iven Eissner** for 25+ years of original Tourenbuch versions and **Jörg Brutscher** / `sandsteinklettern.de` for summit geolocations), User Guide (Routes & Hierarchy, Alpine/Multi-pitch, Ascents & Day Notes, Persons, Statistics), Backup/Restore & Catalog Packages, and optional Windows TB6 Migration (`tblight.cmd` + Firebird 2.1).
- **Consolidated Documentation Assets & Anonymized Screenshots (`docs/assets/`)**:
  - Relocate `screenshots/tourenbuch-light-social-preview-v2.jpg` and `screenshots/tblight-statistics.png` into `docs/assets/` and remove the redundant `screenshots/` directory.
  - Reuse the existing anonymized `tblight-statistics.png` for Statistics in both EN and DE manuals, and capture lightweight anonymized DE & EN screenshots of the other four core views (`wege`, `begehungen`, `personen`, `datenbank`) from a minimal synthetic database featuring fictional Elbsandstein pioneers **Oscar Schuster** and **Oliver Perry-Smith** via a small reusable capture script (`scripts/capture_doc_screenshots.py`).
- **Refactored Repo-Only Developer & Technical Migration Docs**:
  - Shorten `README.md` into a crisp project landing page linking to the EN/DE GitHub Pages user manual and repo-only developer/migration docs.
  - Refactor `SETUP.md` to focus strictly on contributor source setup (Python 3.11+ and Node.js 24 LTS+ only; no mandatory Firebird 2.1 prerequisite), documenting the three ways to obtain `TB6.sqlite`.
  - Create dedicated repo-root `MIGRATION.md` holding all technical/source-checkout Firebird 2.1 migration instructions (`fdb_restore.py`, `migrate_to_sqlite.py`, `validate_migration_fidelity.py`, Firebird env vars, promotion/rollback, cross-platform checks) cross-linked to `MIGRATION_FIDELITY.md` and `FIREBIRD_INTERNALS.md`.
- **Automated Markdown Linting, Dead-Link Checks & GitHub Pages Deployment**:
  - Add `markdownlint-cli2` configuration (`.markdownlint-cli2.jsonc`) covering `docs/**/*.md` plus refactored top-level docs (`README.md`, `SETUP.md`, `MIGRATION.md`, `DEVELOPMENT.md`), explicitly excluding `openspec/**`.
  - Add `.github/workflows/docs.yml` (and PR checks) running `markdownlint-cli2`, VitePress build (with built-in dead-link verification), and an offline internal link check across non-`openspec/` Markdown files on PRs, and deploying to GitHub Pages via `actions/deploy-pages` on pushes to `main`.
- **OpenSpec Alignment**:
  - Update `platform-independent-setup` so Firebird 2.1 is explicitly scoped to the optional TB6 migration workflow rather than a mandatory setup prerequisite.

## Capabilities

### New Capabilities
- `documentation`: Bilingual (EN/DE) end-user documentation published to GitHub Pages via VitePress, separated from repo-only developer/migration docs, with anonymized screenshots, explicit attributions, and automated Markdown linting and dead-link verification in CI.

### Modified Capabilities
- `platform-independent-setup`: Scope Firebird 2.1 prerequisites explicitly to the optional Tourenbuch VI migration workflow (`MIGRATION.md`) instead of mandatory application setup (`SETUP.md`).

## Impact

- **Docs & Assets**: `README.md`, `SETUP.md`, `MIGRATION.md` (new), `DEVELOPMENT.md`, `docs/` (new VitePress site + `docs/en/`, `docs/de/`, `docs/assets/`), removal of `screenshots/`, `CHANGELOG.md`, `.github/development-journal.md`.
- **Tooling & CI**: `.markdownlint-cli2.jsonc`, `.gitignore`, `.github/workflows/docs.yml`, `scripts/capture_doc_screenshots.py` (reusable synthetic screenshot helper).
- **Application / Backend / Frontend**: Zero runtime code changes; `frontend/` dependencies and build remain completely untouched.
