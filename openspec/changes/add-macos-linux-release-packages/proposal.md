# Proposal

## Why

Tourenbuch light currently ships a prebuilt, self-contained release archive only for Windows 11 (`tblight-<tag>-win64.zip`). Users on macOS and Linux still have to clone the repository and install both Python and Node.js to build the frontend and run the app, even though the thin launcher (`tblight.py`) already resolves platform user-data directories for all three operating systems.

## What Changes

- **Portable macOS and Linux release archives (`.tar.gz` + `.sha256`)**: Extend the prebuilt release pipeline to assemble self-contained, offline-ready archives for `linux-x64`, `macos-arm64` (Apple Silicon), and an optional `macos-x64` (Intel) target using pinned, SHA-256-verified `astral-sh/python-build-standalone` (`install_only_stripped`) Python 3.12 runtimes and prebuilt binary wheels from `requirements.txt` (zero local compilation, no Node.js runtime, no pre-created `TB6.sqlite`).
- **Unified POSIX CLI launcher (`tblight`) & one-line `curl | sh` installer (`install.sh`)**: Ship a minimal POSIX shell launcher (`packaging/posix/tblight`, installed executable at the archive root) shared by Linux and macOS that sets `TB_LAUNCHER_DIR` and `TB_PACKAGED=1` and invokes the bundled Python runtime in isolated mode (`python3 -I`). Pair it with a zero-quarantine POSIX installer script (`packaging/posix/install.sh`, also published as a GitHub Release asset `install.sh`) that auto-detects OS/architecture (`macos-arm64`, `macos-x64`, `linux-x64`), downloads and SHA-256-verifies the matching `.tar.gz` via `curl` (avoiding browser `com.apple.quarantine` on macOS), installs cleanly without touching user databases, links `~/.local/bin/tblight`, and on macOS creates a local clickable `~/Applications/Tourenbuch light.command` launcher with zero Gatekeeper prompts.
- **Subprocess isolation and POSIX UX polish in `tblight.py`**: Preserve Python `-I` isolation across dispatched maintenance/migration subcommands in packaged mode, use `./tblight` in POSIX port-conflict hints, and document Windows, macOS, and Linux default database paths in CLI `--help`.
- **Cross-platform release assembler and smoke tests**: Consolidate release assembly and end-to-end smoke testing into a shared cross-platform builder (`scripts/build_release.py`, preserving `scripts/build_windows_release.py` compatibility) that creates deterministic `.zip` (Windows) and symlink/permission-preserving `.tar.gz` (Linux/macOS) archives and verifies isolated first-run startup, 47-table DB bootstrap, `/`, `/api/stats`, and running-instance detection on each target OS.
- **Lightweight cross-platform PR CI verification (`.github/workflows/ci.yml`)**: Run a fast `pip --dry-run` binary-wheel check for all four target platform tags on `ubuntu-latest` (catching Dependabot wheel regressions early) and a lightweight parallel `platform-test` job on `windows-latest` and `macos-latest` running only `pytest test_tblight_cli.py test_release_packaging.py` (natively exercising real `cmd.exe` and BSD `sh`/`readlink` launchers without Node.js builds or runtime downloads).
- **Deferred multi-OS release assembly (`.github/workflows/release.yml`)**: Defer all `package-*` runtime downloads, wheel bundling, archive assembly, and full packaged smoke tests strictly to release promotion (`v*` tags) and manual `workflow_dispatch`, building `win64`, `linux-x64`, and `macos-arm64` in parallel plus `macos-x64` on `v*` tags (and opt-in via `include_macos_x64` on manual dry runs), then publishing all produced archives and `.sha256` checksums to the GitHub Release.
- **End-user and developer documentation updates**: Update `README.md`, `docs/en/` and `docs/de/` installation/getting-started/CLI pages to document Windows 11, macOS, and Linux installation (leading with the one-line `curl | sh` installer on macOS & Linux, plus manual `.tar.gz` / `xattr` fallback), `DEVELOPMENT.md`, `CHANGELOG.md`, and `.github/development-journal.md`.

## Capabilities

### New Capabilities

### Modified Capabilities
- `prebuilt-release-package`: Expand self-contained prebuilt release packaging, isolated runtime guarantees, POSIX launcher behavior, and tag-triggered CI smoke verification from Windows-only to Windows (`win64`), Linux (`linux-x64`), and macOS (`macos-arm64`, plus optional `macos-x64`).

## Impact

- **Packaging & scripts**: New `packaging/posix/tblight` launcher, `packaging/posix/install.sh` POSIX installer (published as GitHub Release asset `install.sh`), and `scripts/build_release.py` cross-platform assembler; `scripts/build_windows_release.py` delegates to the shared assembler for backward compatibility.
- **CLI (`tblight.py`)**: Isolated subprocess flags in packaged mode, POSIX `./tblight` conflict hint, and cross-platform `--help` database path text (no backend API or SQLite schema changes; `app.py` stays strictly decoupled from Firebird 2.1 migration modules).
- **CI/CD (`.github/workflows/ci.yml`, `.github/workflows/release.yml`)**: Adds a lightweight parallel `platform-test` job (`windows-latest`, `macos-latest`) and cross-target wheel dry-run check to `ci.yml`; defers all `package-*` assembly and full packaged smoke tests (`win64`, `linux-x64`, `macos-arm64`, `macos-x64`) strictly to `release.yml` on `v*` tags and `workflow_dispatch`.
- **Tests**: Expands `test_release_packaging.py` and `test_tblight_cli.py` to cover `.tar.gz` assembly (symlinks, executable modes, `.pth` isolation, SHA-256 rejection, forbidden-file blocking), POSIX launcher/isolation behavior, and multi-OS workflow contracts.
- **Documentation**: Updates `README.md`, `docs/en/installation.md`, `docs/de/installation.md`, `docs/en/backup-and-catalogs.md`, `docs/de/sicherung-und-kataloge.md`, `docs/en/index.md`, `docs/de/index.md`, `DEVELOPMENT.md`, `CHANGELOG.md`, and `.github/development-journal.md`.
