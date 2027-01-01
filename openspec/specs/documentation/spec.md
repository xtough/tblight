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

### Requirement: Migration guides document default and custom credentials
Both end-user migration guides and the technical migration guide SHALL document `SYSDBA/masterkey` for unchanged installations, explicit overrides for changed passwords in restore and migration/validation, and credential guidance for readers prompted by older releases.

#### Scenario: Unchanged installation or older release
- **WHEN** a reader follows a migration guide on an unchanged Firebird installation
- **THEN** the guide states that restoration and migration use `SYSDBA/masterkey` by default and that a password prompt in an older release expects `masterkey` unless the installation password was changed

#### Scenario: Nondefault password
- **WHEN** a reader has changed the Firebird SYSDBA password
- **THEN** the guide explains restore's `ISC_PASSWORD` then `ISQL_PASSWORD` overrides and migration/validation's `TB_FIREBIRD_PASS` override with shell-appropriate examples using placeholders rather than real secrets

### Requirement: Migration guides provide platform-specific walkthroughs
Both end-user migration guides SHALL provide step-by-step packaged Windows and POSIX (macOS/Linux) workflows covering prerequisites, Firebird executable discovery, restoration, gated migration, optional cleanup, and resolved database locations. The technical guide SHALL provide usable Windows and POSIX source-checkout commands.

#### Scenario: Packaged POSIX migration
- **WHEN** a macOS or Linux reader opens either end-user migration guide
- **THEN** it supplies terminal commands using `tblight` or `./tblight`, explains a running Firebird 2.1 server plus `gbak` and Firebird `isql`, and warns about server filesystem permissions and explicit tool paths where required

#### Scenario: Packaged database output
- **WHEN** a reader follows packaged migration commands
- **THEN** the guide explains that migration writes to the resolved active database location, lists Windows/macOS/Linux default paths and portable/explicit overrides, and does not require copying a database from the release directory when migration already targeted the active location

#### Scenario: POSIX source checkout
- **WHEN** a contributor follows the technical guide on macOS or Linux
- **THEN** its source-checkout examples use `python` in the activated virtual environment or `python3` as appropriate rather than requiring the Windows `py` launcher

### Requirement: Migration compatibility claims distinguish history from tested support
Migration guides SHALL identify Firebird 2.1.7 on Windows as the tested path, label Firebird migration on macOS/Linux untested with confirmations/contributions welcome, cite Tourenbuch VI's original Firebird Embedded 1.5 backend, and explain current full-migration limitations without recommending unsupported Firebird versions.

#### Scenario: Reader considers Firebird 1.5
- **WHEN** a reader consults migration compatibility guidance
- **THEN** the guide links the original Tourenbuch VI technical-foundations page, states that original-backup restoration with Firebird 1.5 might be possible but is untested, and explains that the current full migration uses SQL unavailable in 1.5 and that 1.5 cannot open a restored ODS 11.1 database

#### Scenario: Reader considers POSIX Firebird
- **WHEN** a reader considers running Firebird migration on macOS or Linux
- **THEN** the guide describes it as potentially workable but untested, invites migration confirmations/contributions, and distinguishes normal packaged-app support from Firebird migration validation

#### Scenario: Reader selects migration tooling
- **WHEN** a reader follows the recommended migration workflow
- **THEN** the guide recommends Firebird 2.1.7 full server tooling and retains the current incompatibility warning for Firebird 3, 4, and 5 with ODS 11.x inputs

### Requirement: User manuals explain compact sidebar editing
The English and German user manuals SHALL explain selective editor disclosures, preservation of entered values when sections collapse, validation revealing invalid fields, and desktop page versus narrow modal scrolling. Instructions SHALL use the labels of the respective UI language and cover ascent, route, and summit editing.

#### Scenario: Follow editor guidance in either language
- **WHEN** a reader follows the English or German user guide while editing an ascent, route, or summit
- **THEN** the guide explains how to reach secondary fields, that collapsing does not save or discard edits, and how scrolling and validation behave in that layout

### Requirement: Editor illustrations match the compact editing workflow
Documentation SHALL include language-matched synthetic illustrations of the compact editor workflow where needed to explain the changed controls. Existing screenshots affected by the layout change SHALL be refreshed. Images that remain accurate SHALL NOT require replacement. Screenshot content SHALL comply with the existing privacy and attribution requirements.

#### Scenario: Review updated editor screenshots
- **WHEN** a reader consults the compact editing guidance in either user manual
- **THEN** referenced editor illustrations show the implemented grouping and controls in that language, without real logbook data or private notes

#### Scenario: Existing view image remains accurate
- **WHEN** a documented view is unaffected by the compact editor changes
- **THEN** its existing accurate screenshot can remain unchanged while affected images and their descriptions are updated
