# documentation Specification

## Purpose

Defines the structure, language separation, attribution, publishing, and automated quality gates for Tourenbuch light's end-user and technical documentation so non-technical climbers and contributors each get focused, accurate, maintainable guides.

## Requirements

### Requirement: End-user documentation is separated from developer and technical migration docs
The repository SHALL keep `README.md` concise as a project overview linking to dedicated guides, host end-user documentation under `docs/`, keep contributor source setup and developer guides (`SETUP.md`, `DEVELOPMENT.md`, `CONTRIBUTING.md`) repo-only, and provide a dedicated technical migration guide (`MIGRATION.md`) covering Firebird 2.1 source-checkout migration and linking to `MIGRATION_FIDELITY.md` and `FIREBIRD_INTERNALS.md`.

#### Scenario: New user lands on README.md
- **WHEN** a reader opens `README.md`
- **THEN** they see a short project overview with direct links to the English and German end-user manuals, the Windows 11 prebuilt release quick start, and separate links to contributor setup (`SETUP.md`), developer docs (`DEVELOPMENT.md`), and optional Tourenbuch VI migration (`MIGRATION.md`)

#### Scenario: Contributor follows source setup without Firebird
- **WHEN** a contributor opens `SETUP.md`
- **THEN** Firebird 2.1 is not listed as a mandatory application prerequisite, the three paths to obtain `TB6.sqlite` (fresh bootstrap, backup restore, optional TB6 migration) are clearly distinguished, and all Firebird 2.1 migration details live in `MIGRATION.md`

### Requirement: End-user documentation is published to GitHub Pages in strictly separated English and German
End-user documentation under `docs/` SHALL be published to GitHub Pages with English served at the site root and German served under `/de/`, providing top-level language switching and local search. Each language version SHALL remain strictly monolingual with idiomatic terminology and SHALL NOT mix German and English labels inline.

#### Scenario: Switch between English and German end-user manuals
- **WHEN** a reader visits the published documentation site root or `/de/`
- **THEN** they can browse complete, self-contained installation, getting-started, user-guide, backup/catalog, and Windows TB6 migration pages in their chosen language and switch between English and German without encountering mixed bilingual labels

#### Scenario: Documentation start screen displays the project banner
- **WHEN** a reader opens the English or German documentation home page
- **THEN** the start screen displays the project banner asset from `docs/assets/` alongside clear entry links into installation and getting started

### Requirement: End-user documentation includes anonymized screenshots and required attributions
End-user documentation SHALL illustrate core application views with screenshots containing only synthetic or properly anonymized data matching the active documentation language (reusing the anonymized statistics screenshot across languages). Both English and German user documentation SHALL credit Iven Eissner for the original Tourenbuch versions and Jörg Brutscher / `sandsteinklettern.de` for Elbsandstein summit geolocations.

#### Scenario: Verify screenshot privacy and language alignment
- **WHEN** the documentation assets under `docs/assets/` are reviewed
- **THEN** no real personal names, private notes, or identifiable third-party logbook entries appear, fictional pioneer names are used for synthetic views, and view screenshots match the English or German language of their referencing page

#### Scenario: Verify attributions in both languages
- **WHEN** a reader inspects the English and German user documentation
- **THEN** both versions credit Iven Eissner (`gipfelbuch.de/tourenbuch/`) for over 25 years of original Tourenbuch versions and Jörg Brutscher / `sandsteinklettern.de` (`db-sandsteinklettern.gipfelbuch.de/`) for Elbsandstein summit geolocations

### Requirement: Documentation passes automated Markdown linting and dead-link checks in CI
The repository SHALL enforce Markdown linting (`markdownlint`) across `docs/**/*.md` and core top-level documentation (`README.md`, `SETUP.md`, `MIGRATION.md`, `DEVELOPMENT.md`) while excluding `openspec/**`, and SHALL enforce dead-link verification across documentation and repository Markdown files on pull requests before deploying GitHub Pages on pushes to `main`.

#### Scenario: Pull request with Markdown lint error or broken internal link
- **WHEN** a pull request introduces a Markdown style violation in linted documentation or a broken internal file/page link outside `openspec/`
- **THEN** the documentation CI workflow fails and blocks merge without deploying to GitHub Pages

#### Scenario: Push to main builds and deploys GitHub Pages
- **WHEN** validated documentation changes are pushed to `main`
- **THEN** the documentation workflow builds the end-user site cleanly with zero dead links and deploys it to GitHub Pages while leaving generated build output excluded from version control
