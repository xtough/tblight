# prebuilt-release-package Specification

## Purpose

Defines the prebuilt end-user distribution package for Tourenbuch light (Windows 11 MVP, structured for future Linux and macOS releases), including the thin subcommand launcher, upgrade-safe database lifecycle, and reproducible GitHub Release pipeline.

## Requirements

### Requirement: Self-contained Windows release archive
The release pipeline SHALL produce a portable Windows 11 `.zip` archive paired with a `.sha256` checksum file that runs offline without pre-installed Python or Node.js, containing an isolated prebuilt Python runtime, pinned runtime dependencies, prebuilt static web UI assets, canonical schema and reference seed files, application and migration CLIs, and a double-click launcher.

#### Scenario: Release archive omits Node.js runtime and pre-created database files
- **WHEN** a Windows release archive is assembled from a clean Git checkout
- **THEN** the archive SHALL include the prebuilt static web UI assets and canonical SQL schema/seed files, SHALL NOT include a Node.js runtime, SHALL NOT contain a pre-created `TB6.sqlite` file, and SHALL NOT contain personal logbook records or non-source region catalog data

#### Scenario: Bundled Python runtime is isolated from host environment
- **WHEN** the packaged launcher runs on a Windows machine that has a different system Python installation or conflicting `PYTHONPATH` environment variable
- **THEN** the launcher SHALL resolve dependencies strictly from its bundled isolated runtime without failing or importing host site-packages

### Requirement: Self-contained Linux and macOS release archives
The release pipeline SHALL produce portable `.tar.gz` archives paired with `.sha256` checksum files for `linux-x64` and `macos-arm64` (and optionally `macos-x64`) that run offline without pre-installed Python or Node.js, containing an isolated prebuilt Python runtime, pinned runtime dependencies, prebuilt static web UI assets, canonical schema and reference seed files, application and migration CLIs, and an executable POSIX `tblight` launcher.

#### Scenario: POSIX release archive omits Node.js runtime and pre-created database files and preserves permissions
- **WHEN** a Linux or macOS release archive (`tblight-<tag>-<target>.tar.gz`) is assembled from a clean Git checkout
- **THEN** the archive SHALL include the prebuilt static web UI assets, canonical SQL schema/seed files, and an executable `tblight` launcher (`0755`), SHALL preserve runtime symlinks and executable permissions, SHALL NOT include a Node.js runtime, SHALL NOT contain a pre-created `TB6.sqlite` file, and SHALL NOT contain personal logbook records or non-source region catalog data

#### Scenario: Bundled POSIX Python runtime is isolated from host environment across server and subcommands
- **WHEN** the packaged `./tblight` launcher or a dispatched subcommand (`./tblight init`, `./tblight backup`, `./tblight migrate`) runs on a Linux or macOS machine that has a different system Python installation, user site-packages, or a conflicting `PYTHONPATH` environment variable
- **THEN** both the launcher process and its dispatched subprocesses SHALL resolve dependencies strictly from the bundled isolated runtime without failing or importing host or user site-packages

### Requirement: One-line POSIX installer without macOS browser quarantine
The release pipeline SHALL provide a POSIX `install.sh` script (published alongside release archives) that detects macOS (`arm64`/`x64`) and Linux (`x64`), downloads and SHA-256-verifies the matching `.tar.gz` archive without setting macOS browser quarantine attributes, installs or upgrades the application atomically without modifying user logbook databases, exposes a `tblight` command symlink, and creates a clickable macOS launcher in `~/Applications`.

#### Scenario: Installer downloads, verifies SHA-256, and installs cleanly on macOS and Linux
- **WHEN** a user runs `install.sh` on supported macOS (`arm64` or `x86_64`) or Linux (`x86_64`)
- **THEN** the installer SHALL resolve the target archive, verify its `.sha256` digest before extracting, install the extracted application into the user's install directory, link `tblight` into the user binary directory, and on macOS create an executable `~/Applications/Tourenbuch light.command` launcher that starts the app cleanly

#### Scenario: Checksum mismatch or upgrade preserves existing installation and user data
- **WHEN** `install.sh` encounters a SHA-256 mismatch or upgrades an existing installation
- **THEN** a SHA-256 mismatch SHALL abort non-zero without replacing an existing installation, and a valid upgrade SHALL replace the application directory while leaving the user's OS user-data `TB6.sqlite` and any portable `TB6.sqlite` intact

### Requirement: Continuous cross-platform launcher and wheel verification in CI
Pull-request CI SHALL continuously verify native launcher scripts, CLI platform behavior, archive assembly logic, and PyPI binary wheel availability across supported Windows, Linux, and macOS targets without assembling release archives or downloading standalone Python runtimes.

#### Scenario: PR CI verifies native launcher behavior on Linux, macOS, and Windows without release assembly
- **WHEN** a pull request or push to `main` runs CI
- **THEN** CI SHALL execute the CLI and packaging test suites natively on Linux, macOS, and Windows (exercising real POSIX `sh` and Windows `cmd` launchers) while deferring standalone runtime downloads and `package-*` release archive assembly to tag-triggered release promotion

#### Scenario: PR CI detects missing prebuilt binary wheels for any release target
- **WHEN** a pull request modifies `requirements.txt` so that a pinned dependency lacks a prebuilt binary wheel for `win64`, `linux-x64`, `macos-arm64`, or `macos-x64`
- **THEN** CI SHALL fail before merge with an error identifying the failing release target

### Requirement: Default server launch and automatic browser opening
Invoking the packaged launcher with no arguments or with the `serve` subcommand SHALL start the web backend on `127.0.0.1:8000` by default with auto-reload disabled, print the active database path and web UI URL, and open the default browser to the running URL once the server is accepting connections.

#### Scenario: Double-click launch opens the web UI on localhost
- **WHEN** a user invokes the Windows launcher (`tblight.cmd`) with no arguments on a machine where port `8000` is free
- **THEN** the backend SHALL bind to `127.0.0.1:8000` with auto-reload disabled, print the resolved database path and `http://127.0.0.1:8000`, serve the prebuilt SPA and `/api/*` endpoints, and open `http://127.0.0.1:8000` in the default web browser

#### Scenario: POSIX CLI launch opens the web UI on localhost
- **WHEN** a user invokes the Linux or macOS launcher (`./tblight`) with no arguments on a machine where port `8000` is free
- **THEN** the backend SHALL bind to `127.0.0.1:8000` with auto-reload disabled, print the resolved database path and `http://127.0.0.1:8000`, serve the prebuilt SPA and `/api/*` endpoints, and open `http://127.0.0.1:8000` in the default web browser

#### Scenario: Browser auto-open can be suppressed and port overridden
- **WHEN** a user invokes `tblight serve --port 8123 --no-browser`
- **THEN** the backend SHALL bind to `127.0.0.1:8123` and SHALL NOT open a browser window

### Requirement: Running-instance detection and port conflict handling
When the target localhost port is already occupied during `serve` startup, the launcher SHALL distinguish an already-running Tourenbuch light instance from an unrelated process and respond cleanly without crashing silently.

#### Scenario: Re-launching while Tourenbuch light is already running
- **WHEN** Tourenbuch light is already serving on `127.0.0.1:8000` and the user launches `tblight.cmd`, `./tblight`, or `tblight serve` again
- **THEN** the launcher SHALL detect the running Tourenbuch light instance, open `http://127.0.0.1:8000` in the default browser (unless `--no-browser` is passed), print an informational message, and exit with status 0

#### Scenario: Unrelated process occupies the target port
- **WHEN** an unrelated local process is already listening on `127.0.0.1:8000` and the user runs `tblight serve`
- **THEN** the launcher SHALL exit non-zero with a clear error message naming the occupied port and recommending `tblight.cmd serve --port <port>` on Windows or `./tblight serve --port <port>` on Linux and macOS, and the Windows double-click launcher SHALL pause so the error remains readable before closing

### Requirement: Upgrade-safe database path resolution
The launcher SHALL resolve the runtime SQLite database path using a deterministic precedence order that preserves user logbook data across version-folder upgrades while supporting explicit overrides and portable folder installs.

#### Scenario: Explicit override takes highest precedence
- **WHEN** `--db <path>` or `TB_DB_PATH` is set
- **THEN** the launcher SHALL use that exact database path regardless of whether `TB6.sqlite` exists next to the launcher or in the OS user-data directory

#### Scenario: Portable database next to launcher overrides OS user-data default
- **WHEN** neither `--db` nor `TB_DB_PATH` is set and a `TB6.sqlite` file exists next to the launcher (or in the repository root for a source checkout)
- **THEN** the launcher SHALL use that local `TB6.sqlite` file

#### Scenario: Packaged default uses OS user-data directory
- **WHEN** running from a packaged release without `--db`, without `TB_DB_PATH`, and without a `TB6.sqlite` next to the launcher
- **THEN** the launcher SHALL resolve the database path to `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` on Windows, `~/Library/Application Support/TourenbuchLight/TB6.sqlite` on macOS, and `$XDG_DATA_HOME/tourenbuch-light/TB6.sqlite` (defaulting to `~/.local/share/tourenbuch-light/TB6.sqlite`) on Linux so extracting a newer release into a new folder automatically reuses the user's existing logbook

### Requirement: Safe first-run canonical database bootstrap
When `serve` runs in packaged mode against the resolved default database path and that file does not yet exist, the launcher SHALL atomically initialize a fresh canonical empty database before starting the server, while refusing to create missing databases at explicit override paths or overwrite existing files.

#### Scenario: First packaged launch creates canonical empty database automatically
- **WHEN** a user runs `tblight.cmd` for the first time with no existing database at the resolved default location
- **THEN** the launcher SHALL atomically create a schema-valid 47-table canonical SQLite database with pre-seeded reference lookups at the default path, log its location, and start the web server normally

#### Scenario: Explicit missing database path fails fast without creating a file
- **WHEN** a user runs `tblight serve --db <nonexistent-path>` or sets `TB_DB_PATH=<nonexistent-path>` to a file that does not exist
- **THEN** the launcher SHALL exit non-zero with an actionable error message and SHALL NOT create any file at `<nonexistent-path>`

#### Scenario: Extracting a new release over an existing folder never overwrites data
- **WHEN** a user extracts a newer release archive over an existing folder containing a portable `TB6.sqlite` and starts `tblight.cmd`
- **THEN** the existing `TB6.sqlite` SHALL remain intact with all user records preserved

### Requirement: Thin subcommand CLI for maintenance and Firebird 2.1 migration
The launcher SHALL expose self-describing `--help` documentation and subcommands (`serve`, `init`, `backup`, `catalog`, `bdb`, `clean`, `restore-fdb`, `migrate`, `validate`) that run the corresponding maintenance or Firebird 2.1 migration tools using the bundled Python runtime without coupling the web backend to migration code.

#### Scenario: Top-level and subcommand help output
- **WHEN** a user runs `tblight --help` or `tblight <subcommand> --help`
- **THEN** the CLI SHALL print usage and option descriptions, exit with status 0, and modify no files

#### Scenario: Maintenance subcommands inherit resolved database path
- **WHEN** a user runs `tblight init`, `tblight backup`, `tblight catalog`, `tblight bdb`, or `tblight clean` without specifying `--db` or `TB_DB_PATH`
- **THEN** the dispatched tool SHALL receive the launcher's resolved database path and return the tool's exact exit code

#### Scenario: Firebird 2.1 migration subcommands work with bundled Python only
- **WHEN** a user with Firebird 2.1 installed runs `tblight restore-fdb`, `tblight migrate`, or `tblight validate` from a packaged release without any separate system Python installed
- **THEN** the CLI SHALL execute the corresponding migration tool using the bundled Python runtime in an isolated subprocess, forwarding arguments and exit status while `app.py` remains strictly decoupled from migration modules

### Requirement: Reproducible tag-triggered GitHub Release pipeline with smoke verification
The repository SHALL provide an automated release workflow triggered on `v*` version tags (and manual dry-run dispatch, never on pull requests) that gates publication on full backend/frontend checks, checksum-verifies every downloaded Python runtime, smoke-tests each assembled OS package natively end-to-end, and publishes the archives and checksums with release notes extracted from `CHANGELOG.md`.

#### Scenario: Tag push publishes verified Windows release assets
- **WHEN** a `v*` version tag is pushed and all backend tests, frontend checks, embeddable Python SHA-256 verification, and packaged Windows smoke tests (`GET /` and `GET /api/stats` returning HTTP 200 against a fresh temp database) pass
- **THEN** the workflow SHALL publish `tblight-<tag>-win64.zip` and `tblight-<tag>-win64.zip.sha256` to the GitHub Release for `<tag>` with release notes extracted from `CHANGELOG.md`

#### Scenario: Tag push publishes verified Linux and macOS release assets
- **WHEN** a `v*` version tag is pushed and all backend tests, frontend checks, runtime SHA-256 verifications, and native Linux and macOS packaged smoke tests (`GET /` and `GET /api/stats` returning HTTP 200 against a fresh temp database, plus running-instance detection) pass
- **THEN** the workflow SHALL publish `tblight-<tag>-linux-x64.tar.gz`, `tblight-<tag>-macos-arm64.tar.gz`, (when enabled) `tblight-<tag>-macos-x64.tar.gz`, their matching `.sha256` files, and `install.sh` to the GitHub Release for `<tag>` with release notes extracted from `CHANGELOG.md`

#### Scenario: Failed verification blocks release publication
- **WHEN** any test, runtime checksum check, or packaged OS smoke test fails on an enabled target
- **THEN** the workflow SHALL fail without publishing a GitHub Release

#### Scenario: Manual dry-run builds and verifies without publishing
- **WHEN** a maintainer triggers the release workflow manually via `workflow_dispatch`
- **THEN** the workflow SHALL build and smoke-test `win64`, `linux-x64`, and `macos-arm64` (plus `macos-x64` only when `include_macos_x64` is enabled) and upload them as workflow artifacts without creating or modifying a GitHub Release

### Requirement: Source-checkout backward compatibility
Adding prebuilt release packaging SHALL NOT alter existing contributor source-checkout workflows or direct `app.py` startup behavior.

#### Scenario: Direct app.py invocation preserves missing-database refusal
- **WHEN** a contributor runs `py app.py` or `py app.py --api-only` from a source checkout where `TB6.sqlite` does not exist
- **THEN** `app.py` SHALL continue to exit non-zero with remediation instructions without creating a database file

#### Scenario: Repository working tree stays free of generated build artifacts
- **WHEN** local release assembly or frontend builds are executed
- **THEN** generated release staging directories and frontend build outputs SHALL remain excluded from Git version control

### Requirement: Bundled Brutscher DB connector across release targets
Every prebuilt Windows, Linux, and macOS release SHALL include the Brutscher DB connector and expose it through the existing launcher without requiring a separate system Python installation.

#### Scenario: Connector help works in an isolated release runtime
- **WHEN** the native release smoke checks run `tblight bdb --help` using the bundled runtime
- **THEN** the launcher prints connector usage, exits with status 0, and modifies no database or cache files
