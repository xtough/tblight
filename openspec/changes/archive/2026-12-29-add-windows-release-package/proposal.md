# Proposal

## Why

Running Tourenbuch light currently requires every user to clone the repository, install Python 3.11+ and Node.js 24+, create a virtual environment, and build the React SPA locally. That barrier excludes non-technical Windows 11 users who simply want to download a release, start the application, and manage their climbing logbook in their browser (needing Firebird 2.1 only if migrating an existing Tourenbuch VI database). Issue #9 tracks delivering a reproducible, ready-to-run prebuilt release package via GitHub Releases without committing generated build output to Git.

## What Changes

- Add a thin top-level CLI entrypoint (`tblight.py`) and Windows launcher (`tblight.cmd`) that serve both double-click end users and CLI workflows:
  - Running `tblight.cmd` (or `tblight serve`) with no arguments starts the FastAPI + SQLite backend on `127.0.0.1:8000` (avoiding Windows Defender Firewall prompts) with auto-reload disabled and opens `http://127.0.0.1:8000` in the default browser once ready.
  - Re-launching `tblight.cmd` while Tourenbuch light is already listening on the target localhost port opens a browser tab instead of failing; port conflicts with unrelated processes produce clear remediation guidance (and support `--port` override / fallback).
  - Subcommands (`init`, `backup`, `catalog`, `clean`, `restore-fdb`, `migrate`, `validate`) dispatch to the existing pure-stdlib maintenance and Firebird 2.1 migration tools using the bundled Python runtime while keeping `app.py` strictly decoupled from migration modules (`TB6.sqlite` remains the sole contract).
- Add upgrade-safe database path resolution and first-run canonical bootstrap for packaged launches:
  - Precedence: (1) explicit `--db` or `TB_DB_PATH`, (2) portable override if `TB6.sqlite` already exists next to the launcher (or repo root in source checkouts), (3) OS user-data default (`%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` on Windows, avoiding OneDrive sync locking on `Documents\` and preserving logbook data across release-folder upgrades).
  - Never ship a pre-created `TB6.sqlite` inside the release archive (preventing accidental overwrite on unzip); instead bundle `schema/schema.sql` and `schema/seed_reference.sql` and auto-initialize an empty canonical 47-table database on first packaged launch only when the resolved default database does not yet exist (explicit nonexistent `--db`/`TB_DB_PATH` paths and direct `py app.py` invocations continue to fail fast).
- Add a reusable release assembly script (`scripts/build_windows_release.py`) and a GitHub Actions release workflow (`.github/workflows/release.yml`) triggered on `v*` version tags (and manual `workflow_dispatch` dry runs):
  - Runs the full backend + frontend test/typecheck/lint suite and builds static `frontend/dist/` assets (zero Node.js runtime shipped).
  - Downloads and SHA-256-verifies the official PSF-signed Python 3.12 Windows Embeddable package (`python-3.12.x-embed-amd64.zip`), installs the pinned `requirements.txt` runtime dependencies from prebuilt `win_amd64` wheels into an isolated `runtime/` directory configured via `python312._pth`, bundles `app/` (backend, thin CLI, pure-stdlib maintenance/migration scripts, `schema/`, and `frontend/dist/`) plus `tblight.cmd`, smoke-tests `/` and `/api/stats` on `windows-latest`, generates `.sha256`, extracts release notes from `CHANGELOG.md`, and publishes `tblight-<tag>-win64.zip` and `tblight-<tag>-win64.zip.sha256` to a GitHub Release.
- Extend `app.py` CLI options (`--host`, `--port`, `--no-reload`) cleanly while preserving all existing source-checkout workflows (`py app.py`, `py app.py --api-only`).
- Update runtime documentation (`README.md`, `SETUP.md`, `DEVELOPMENT.md`) to distinguish end-user release installation/upgrade from contributor source builds, and update `.gitignore` for local release-build staging output.

## Capabilities

### New Capabilities
- `prebuilt-release-package`: Self-contained prebuilt distribution package (Windows 11 MVP using PSF-signed embeddable Python, structured for future Linux/macOS parity), thin subcommand CLI launcher with double-click browser startup and running-instance detection, upgrade-safe database path resolution with safe first-run canonical bootstrap, and automated tag-triggered GitHub Release assembly and smoke verification.

### Modified Capabilities
<!-- No existing capability requirements are changed; contributor source setup (`platform-independent-setup`) and direct `app.py` missing-DB refusal (`sqlite-bootstrap`) remain unchanged. -->

## Impact

- **New files**:
  - `tblight.py` (thin top-level CLI dispatcher and packaged launcher)
  - `packaging/windows/tblight.cmd` (Windows double-click / terminal launcher template)
  - `scripts/build_windows_release.py` (reproducible Windows embeddable release assembler + SHA-256 verifier + smoke helper)
  - `scripts/extract_changelog.py` (release notes extractor from `CHANGELOG.md` for `v*` tags)
  - `.github/workflows/release.yml` (tag-triggered GitHub Release workflow)
  - `test_tblight_cli.py`, `test_release_packaging.py` (unit tests for DB path resolution, first-run bootstrap, running-instance detection, subcommand dispatch, packaging assembly, and changelog extraction)
- **Modified files**:
  - `app.py` (optional `--host`, `--port`, `--no-reload` flags and programmatic `run_server()` helper; zero migration imports)
  - `.gitignore` (ignore local `release_build/` staging output)
  - `pyproject.toml` (coverage config awareness if needed)
  - `README.md`, `SETUP.md`, `DEVELOPMENT.md`, `CHANGELOG.md`, `.github/development-journal.md`
- **Dependencies**: Zero new Python or npm runtime dependencies; CI uses official `python.org` embeddable zip (pinned version + SHA-256) and existing `requirements.txt` binary wheels.
- **Compatibility**: Existing source checkouts (`./scripts/setup_env.ps1`/`.sh`, `py app.py`, `py app.py --api-only`, `py init_db.py`, `py migrate_to_sqlite.py`) remain 100% backward-compatible.
