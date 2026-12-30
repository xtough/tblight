# Design

## Context

See `proposal.md` for motivation and `specs/prebuilt-release-package/spec.md` for normative behavior.

The Windows 11 MVP release pipeline (`scripts/build_windows_release.py`, `packaging/windows/tblight.cmd`, `tblight.py`, `.github/workflows/release.yml`) already established a cross-platform-ready foundation:
- `tblight.py` already implements upgrade-safe OS user-data directory resolution for Windows (`%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite`), macOS (`~/Library/Application Support/TourenbuchLight/TB6.sqlite`), and Linux (`$XDG_DATA_HOME/tourenbuch-light/TB6.sqlite`, defaulting to `~/.local/share/tourenbuch-light/TB6.sqlite`).
- `requirements.txt` contains 14 pinned packages: 13 pure-Python wheels plus `pydantic_core==2.50.5`, which publishes prebuilt CPython 3.12 wheels for `win_amd64`, `manylinux2014_x86_64`, `macosx_11_0_arm64`, and `macosx_10_12_x86_64`.
- `frontend/dist/` is a static Vite SPA (~1.25 MB) with zero Node.js runtime dependency.
- All maintenance and Firebird 2.1 migration scripts remain pure stdlib and strictly decoupled from `app.py` (`TB6.sqlite` remains the sole contract; Firebird 2.1 remains the sole supported Firebird version).

## Goals / Non-Goals

**Goals:**
- Deliver self-contained, offline-capable `.tar.gz` + `.sha256` releases for `linux-x64`, `macos-arm64`, and `macos-x64` using the same `app/` + `runtime/` + launcher layout as Windows (`win64`).
- Provide a smooth, zero-Gatekeeper macOS & Linux install/upgrade experience via a one-line `curl | sh` installer (`packaging/posix/install.sh`, published as a GitHub Release asset `install.sh`) that verifies SHA-256, links `~/.local/bin/tblight`, and creates a locally generated, non-quarantined clickable `~/Applications/Tourenbuch light.command` on macOS.
- Keep the archive internal launcher minimal and uniform: a single executable POSIX `sh` launcher (`./tblight`) for both Linux and macOS.
- Guarantee strict host-Python isolation (`python3 -I` + bundled `.pth`) across both `serve` and every dispatched maintenance/migration subcommand.
- Consolidate Windows, Linux, and macOS assembly and native smoke testing into one maintainable script (`scripts/build_release.py`) with zero CI compilation.
- Test the small platform-specific surfaces continuously on every PR in `ci.yml` (native Windows/macOS/Linux CLI & launcher tests plus cross-target binary wheel dry-run checks) while deferring all `package-*` runtime downloads, archive assembly, and full packaged smoke tests strictly to `release.yml` on `v*` tag promotion and manual `workflow_dispatch`.

**Non-Goals:**
- Signed/notarized macOS `.app` bundle or `.dmg` disk image ($99/yr Apple Developer ID).
- Homebrew Formula tap (`brew install xtough/tap/tblight` — deferred as a follow-up that can reuse the exact same `.tar.gz` + `.sha256` release assets).
- Linux desktop integration packages (`.deb`, `.rpm`, AppImage, Flatpak, Snap) or `linux-arm64` in this change (easy to add later via a single `TARGET_SPECS` entry).
- Single-file binary bundlers (PyInstaller, Nuitka) or wheel/`uvx` distribution.
- iOS packaging (tracked separately in #90).
- Bundling Firebird 2.1 binaries or non-source region catalog datasets.

## Decisions

### 1. POSIX Python Runtime: Pinned `astral-sh/python-build-standalone` (`install_only_stripped`)

- **Choice**: Keep Windows on the official PSF-signed `python-3.12.10-embed-amd64.zip` (important for Windows Defender AV reputation), and use pinned, SHA-256-verified `astral-sh/python-build-standalone` release `20261215` (`cpython-3.12.16+20261215`, `install_only_stripped` variant) for POSIX targets:
  - `linux-x64`: `cpython-3.12.16+20261215-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz` (~29.6 MB, SHA-256 `482ab7e324d42b0701f9ae88a8a86e9591b84a9a89d69e91d760796474609aad`)
  - `macos-arm64`: `cpython-3.12.16+20261215-aarch64-apple-darwin-install_only_stripped.tar.gz` (~21.7 MB, SHA-256 `608715a9847420a9928bdf8d2fb8138b85fdd688880a5f957c25513160597255`)
  - `macos-x64`: `cpython-3.12.16+20261215-x86_64-apple-darwin-install_only_stripped.tar.gz` (~21.3 MB, SHA-256 `c6383b7e07bfda82bde259e716b1a66b57e794601bc883c4a60a14d5685fa995`)
- **Rationale**:
  - `python.org` does not publish relocatable embeddable tarballs for Linux or macOS; `python-build-standalone` (maintained by Astral and used by `uv`) is the de facto standard relocatable CPython distribution with `$ORIGIN/../lib` (Linux) and `@executable_path/../lib` (macOS) RPATHs and bundled `sqlite3`/OpenSSL.
  - `install_only_stripped` strips debug symbols and build artifacts, keeping total compressed archives around ~25–33 MB while retaining a complete working CPython 3.12 stdlib.
- **Alternatives considered**:
  - *PyInstaller `--onefile` / `--onedir`*: Adds bundler/hidden-import maintenance, `--onefile` temp extraction latency, and slower CI without solving unsigned macOS Gatekeeper.
  - *`uvx` + Python wheel*: Smallest download, but requires `uv` and internet access on first run instead of an offline self-contained package.
  - *System Python + bundled venv*: Breaks across host Python versions and distro library differences.

### 2. Archive Format (`.tar.gz` for POSIX, `.zip` for Windows) & Package Layout

```text
tblight-<tag>-<target>/
  tblight                     # Executable POSIX sh launcher (0755; tblight.cmd on win64)
  LICENSE
  app/
    tblight.py                # Thin CLI dispatcher & server launcher
    app.py, api_models.py, backup_db.py, catalog_pkg.py, init_db.py, clean_db.py
    fdb_restore.py, migrate_to_sqlite.py, validate_migration_fidelity.py
    schema/                   # schema.sql + seed_reference.sql
    frontend/dist/            # Prebuilt Vite SPA (static files only)
  runtime/                    # Relocatable python-build-standalone (unwrapped from python/)
    bin/python3 -> python3.12
    lib/libpython3.12.(so|dylib)
    lib/python3.12/site-packages/
      tblight_app.pth         # Contains "../../../../app" for -I isolation
      ...                     # 14 pinned requirements.txt wheels
```

- **Why `.tar.gz` for Linux & macOS (instead of `.zip`)**:
  - `python-build-standalone` relies on symlinks (`bin/python3 -> python3.12`, `libpython3.12.so -> libpython3.12.so.1.0`) and executable file modes (`0755`). Python's `zipfile.ZipFile.write()` does not natively preserve symlinks (it dereferences and duplicates binaries or breaks SONAME links).
  - `tarfile` preserves symlinks, relative link targets, and Unix permissions natively, is standard on both Linux and macOS (Terminal `tar -xzf` and macOS Finder Archive Utility both extract it out of the box), and supports deterministic sorted member ordering with normalized `mtime`/`uid`/`gid`.
- **Safe tar extraction**: When extracting downloaded runtime tarballs and in smoke tests, validate every member path (rejecting absolute paths, `..` traversal, and symlinks/hardlinks escaping the destination directory; use Python 3.12 `tarfile` `filter="data"` / explicit member checks).
- **Unwrapping `python/` top-level dir**: `python-build-standalone` tarballs place files under a top-level `python/` folder; the assembler maps `python/...` into `runtime/...` so the package layout matches Windows (`runtime/` directly under `tblight-<tag>-<target>/`).

### 3. Unified POSIX Launcher (`packaging/posix/tblight`) & Strict Isolation

- **Launcher (`packaging/posix/tblight`)**:
  ```sh
  #!/usr/bin/env sh
  set -eu
  SOURCE=$0
  while [ -L "$SOURCE" ]; do
      DIR=$(CDPATH= cd -- "$(dirname -- "$SOURCE")" && pwd)
      TARGET=$(readlink "$SOURCE")
      case "$TARGET" in
          /*) SOURCE=$TARGET ;;
          *)  SOURCE=$DIR/$TARGET ;;
      esac
  done
  SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$SOURCE")" && pwd)
  export TB_LAUNCHER_DIR="$SCRIPT_DIR"
  export TB_PACKAGED=1
  exec "$SCRIPT_DIR/runtime/bin/python3" -I "$SCRIPT_DIR/app/tblight.py" "$@"
  ```
  - Symlink-aware resolution allows advanced users to symlink `tblight` onto their `PATH` (e.g., `/usr/local/bin/tblight`) while still finding `runtime/`, `app/`, and portable `TB6.sqlite` in the real release folder.
  - `exec` replaces the shell process with Python so signals (`Ctrl+C`, `SIGTERM`) reach uvicorn directly with zero zombie wrapper shell.
- **Isolation via `python3 -I` + `tblight_app.pth`**:
  - On Windows embeddable Python, `python312._pth` automatically enables isolated mode. On POSIX `python-build-standalone`, `._pth` does not exist; instead, invoking `python3 -I` ignores `PYTHONPATH`, `PYTHONHOME`, all `PYTHON*` env vars, and user site-packages (`~/.local/lib/python3.12/site-packages`), while still loading `runtime/lib/python3.12/site-packages/`.
  - Because `-I` implies `-P` (`safe_path`), Python does **not** add `app/` (the script's directory) to `sys.path`. Writing `runtime/lib/python3.12/site-packages/tblight_app.pth` with `../../../../app` cleanly adds `app/` relative to `site-packages` during `site` initialization — making `import app`, `import init_db`, `import validate_migration_fidelity`, etc. work identically in the main server process and in every subprocess.
- **Subprocess isolation in `tblight.py`**:
  - Update `prepare_subcommand_invocation()` so that when `is_packaged(environ)` is True, it strips `PYTHONPATH` from `child_env` and inserts `"-I"` before `str(script_path)` on non-Windows platforms (on Windows `python312._pth` already enforces strict isolation, and keeping Windows command lists unchanged avoids unnecessary churn while POSIX subprocesses gain identical `-I` protection).
  - Update `run_serve()`'s port-conflict hint to show `./tblight serve --port <next_port>` on POSIX (since `.` is not on `PATH`) and `tblight.cmd serve --port <next_port>` on Windows.
  - Update `format_top_level_help()` and `build_serve_parser()` epilog to list the default packaged database locations for Windows, macOS, and Linux.

### 3b. One-Line Zero-Quarantine POSIX Installer (`packaging/posix/install.sh`)

- **Why over browser-downloaded unsigned `.tar.gz`**: On macOS 15+ (Sequoia and newer), Safari/Chrome attaches `com.apple.quarantine` to downloaded archives and Finder propagates it to every extracted binary (`runtime/bin/python3.12`, `libpython3.12.dylib`, `_pydantic_core.*.so`), forcing casual users through multiple System Settings → Privacy & Security approvals or manual `xattr` commands. Downloading via `curl` never sets `com.apple.quarantine`.
- **Behavior**:
  - Published as a GitHub Release asset `install.sh` (from `packaging/posix/install.sh`), invoked via:
    `curl -fsSL https://github.com/xtough/tblight/releases/latest/download/install.sh | sh`
  - Auto-detects OS (`Darwin` → `macos`, `Linux` → `linux`) and architecture (`arm64`/`aarch64` → `arm64`, `x86_64`/`amd64` → `x64`).
  - Resolves version from `TB_VERSION` (if set) or the `https://github.com/xtough/tblight/releases/latest` redirect tag (with `TB_BASE_URL` override for offline unit testing in CI).
  - Downloads `tblight-<tag>-<target>.tar.gz` and `.sha256`, verifies SHA-256 via `shasum -a 256` (macOS) or `sha256sum` (Linux) before touching any existing files, extracts into a temp staging dir, preserves any portable `TB6.sqlite` from an existing install dir, and atomically replaces the install directory:
    - macOS default (`TB_INSTALL_DIR`): `$HOME/Applications/TourenbuchLight`
    - Linux default (`TB_INSTALL_DIR`): `${XDG_DATA_HOME:-$HOME/.local/share}/tblight` (intentionally distinct from `tourenbuch-light/TB6.sqlite`!)
  - Creates symlink `${TB_BIN_DIR:-$HOME/.local/bin}/tblight -> <install_dir>/tblight` (printing a `PATH` hint if needed).
  - On macOS, generates a local non-quarantined clickable `$HOME/Applications/Tourenbuch light.command` (`0755`) that launches `"$INSTALL_DIR/tblight"` in Terminal and pauses on non-zero exit — giving casual Mac users a familiar double-click icon in `~/Applications` with zero Gatekeeper prompts and zero AppleScript permission dialogs.
- **Alternatives considered**:
  - *Signed & notarized `.app`/`.dmg`*: Best zero-Terminal Safari UX, but requires a $99/yr Apple Developer account + CI certificate/notarization secrets.
  - *Homebrew Formula (`brew install xtough/tap/tblight`)*: Clean zero-quarantine upgrade UX for Homebrew users; deferred as a follow-up reusing the exact same `.tar.gz` + `.sha256` release assets.

### 4. Wheel Installation Across Targets

- `install_runtime_wheels()` uses `pip install --only-binary=:all: --platform <pip_platform> --python-version 3.12 --implementation cp --target <site_packages_dir> -r requirements.txt` with target-specific platform tags:
  - `win64`: `win_amd64` -> `runtime/Lib/site-packages`
  - `linux-x64`: `manylinux2014_x86_64` -> `runtime/lib/python3.12/site-packages`
  - `macos-arm64`: `macosx_11_0_arm64` -> `runtime/lib/python3.12/site-packages`
  - `macos-x64`: `macosx_10_12_x86_64` -> `runtime/lib/python3.12/site-packages`
- All 14 pinned packages in `requirements.txt` (including transitive pure-Python dependencies) resolve strictly from prebuilt binary wheels with zero C/Rust compiler requirement.

### 5. Unified Cross-Platform Assembler (`scripts/build_release.py`)

- **Choice**: Refactor the assembler into `scripts/build_release.py` driven by a `TARGET_SPECS` dictionary (`win64`, `linux-x64`, `macos-arm64`, `macos-x64`), supporting `--target <name>` (defaulting to current host OS/arch when omitted, or explicit in CI) and `--smoke-test` / `--smoke-test-archive`.
- **Backward compatibility**: Keep `scripts/build_windows_release.py` as a minimal compatibility wrapper forwarding to `scripts/build_release.py` (re-exporting existing helpers/constants used by tests or scripts) or update `test_release_packaging.py` and `DEVELOPMENT.md` to target `build_release.py` while keeping `build_windows_release.py` working for existing invocations.
- **Native smoke test parity**: `smoke_test_release()` supports both `.zip` (Windows) and `.tar.gz` (Linux/macOS):
  - Verifies archive structure, launcher presence (+ executable bit on POSIX), `runtime/` Python binary, absence of `TB6.sqlite` and Node binaries.
  - Creates a hostile `PYTHONPATH` containing a sabotaged `fastapi.py` that raises `RuntimeError` if imported.
  - Isolates the OS user-data location (`LOCALAPPDATA` on Windows, `XDG_DATA_HOME` on Linux, `HOME` on macOS) and unsets `TB_DB_PATH`.
  - Runs `--help`, `init --help`, and `migrate --help` (proving subcommand isolation under hostile `PYTHONPATH`).
  - Launches `serve --no-browser --port <free_port>`, polls `GET /api/stats` (HTTP 200 + `"summary"` key), checks `GET /` (HTTP 200 + HTML), verifies the 47-table canonical `TB6.sqlite` was auto-created in the isolated OS user-data path, verifies running-instance detection on a second `serve` launch, and terminates the process tree cleanly (`SIGTERM`/`SIGKILL` on POSIX, `taskkill` on Windows).

### 6. Split Between Continuous PR CI (`ci.yml`) and Release Promotion (`release.yml`)

- **PR CI (`.github/workflows/ci.yml`) — fast platform-specific checks, zero archive assembly**:
  1. **Cross-target wheel dry-run check** (in `test` on `ubuntu-latest`): runs `python scripts/build_release.py --check-wheels` (executing `pip install --dry-run --only-binary=:all: --platform <tag> --python-version 3.12 --implementation cp -r requirements.txt` for `win64`, `linux-x64`, `macos-arm64`, and `macos-x64`, taking ~3–5 seconds using wheel metadata only). Catches Dependabot PRs that introduce a package missing a binary wheel for any target before merge instead of failing on release day.
  2. **Lightweight parallel `platform-test` job** (`windows-latest` and `macos-latest`, running in parallel with `test` and `frontend` so wall-clock PR time is practically unchanged): installs `requirements-dev.txt` (pip-cached) and runs only `pytest test_tblight_cli.py test_release_packaging.py -v`. This natively exercises real BSD `sh` + `readlink` symlink resolution and `-I` isolation on macOS, real `cmd.exe` + `tblight.cmd` + NTFS path semantics on Windows, and archive assembly invariants — with zero Node.js builds and zero 20–30 MB Python runtime downloads.
- **Release Promotion (`.github/workflows/release.yml`) — full `package-*` assembly & native smoke tests**:
  - **Trigger discipline**: Strictly `push: tags: ["v*"]` and `workflow_dispatch` — never on pull requests or pushes to `main`.
  - **Workflow inputs (`workflow_dispatch`)**:
    - `version` (string, default `v0.0.0-dryrun`)
    - `include_macos_x64` (boolean, default `false` — lets maintainers opt in to Intel macOS dry-run testing without slowing down normal dry runs)
  - **Jobs**:
    1. `test` (`ubuntu-latest`): `pytest -v` + OpenAPI export.
    2. `frontend` (`ubuntu-latest`, `needs: test`): `npm ci`, `codegen`, `typecheck`, `lint`, `test`, `vite build`, clean-git check, upload `frontend-dist`.
    3. `package` (`needs: [test, frontend]`, `strategy.fail-fast: false`, matrix):
       - `win64` on `windows-latest`
       - `linux-x64` on `ubuntu-latest`
       - `macos-arm64` on `macos-latest`
       Each uploads `release-assets-<target>` containing its archive + `.sha256`.
    4. `package-macos-x64` (`needs: [test, frontend]`, `runs-on: macos-15-intel`, `if: startsWith(github.ref, 'refs/tags/v') || inputs.include_macos_x64 == true`):
       - Runs `scripts/build_release.py --target macos-x64 ... --smoke-test` and uploads `release-assets-macos-x64`.
    5. `release` (`ubuntu-latest`, `needs: [package, package-macos-x64]`, `if: ${{ always() && startsWith(github.ref, 'refs/tags/v') && needs.package.result == 'success' && (needs.package-macos-x64.result == 'success' || needs.package-macos-x64.result == 'skipped') }}`):
       - Downloads all `release-assets-*` artifacts (`merge-multiple: true`), copies `packaging/posix/install.sh` into `release-assets/install.sh`, extracts notes from `CHANGELOG.md`, and publishes all archives, `.sha256` files, and `install.sh` via `gh release create`.
       - Using explicit `needs.*.result` checks ensures any failure in `package` or `package-macos-x64` blocks release publication, while still allowing `release` to evaluate cleanly if `package-macos-x64` is ever skipped.

## Risks / Trade-offs

- **[Risk] macOS Gatekeeper / `com.apple.quarantine` on manual browser-downloaded archives** -> Downloading a `.tar.gz` directly in Safari/Chrome attaches `com.apple.quarantine`, which Finder propagates to extracted unsigned Mach-O binaries (`runtime/bin/python3.12`, `libpython3.12.dylib`, and `pydantic_core` `.so`). Mitigation: recommend the one-line `curl | sh` installer (`install.sh`, which never sets `com.apple.quarantine` and creates a non-quarantined clickable `~/Applications/Tourenbuch light.command`) as the primary install method in `docs/en/installation.md`, `docs/de/installation.md`, and `README.md`, and document `xattr -dr com.apple.quarantine <folder>` for users who choose manual browser downloads.
- **[Risk] GitHub Actions `macos-15-intel` runner availability or future deprecation** -> GitHub has progressively retired Intel macOS runners (`macos-13`, `macos-14` was arm64-only). Mitigation: isolate `macos-x64` in its own dedicated optional job (`package-macos-x64`) rather than the core matrix so adjusting or disabling Intel macOS builds later is a single-job change that never disturbs `win64`, `linux-x64`, or `macos-arm64`.
- **[Risk] Linux glibc version compatibility** -> `x86_64-unknown-linux-gnu` from `python-build-standalone` targets glibc 2.17+ (`manylinux2014` baseline), covering Ubuntu 20.04+, Debian 10+, Fedora, Arch, and openSUSE, but not musl-based distros like Alpine Linux. Mitigation: document glibc-based Linux desktop support; Alpine/musl users can run from source.
- **[Risk] Headless Linux or missing `xdg-open` during browser auto-open** -> `webbrowser.open()` fails harmlessly or opens a text browser if no GUI session exists. Mitigation: `_wait_and_open_browser()` already catches browser-open exceptions and prints `Web UI: http://127.0.0.1:8000`; users on headless hosts can pass `--no-browser`.
- **[Risk] Bundled CPython security patches** -> Pinning `python-build-standalone` tag `20261215` (CPython `3.12.16`) means updates require bumping the constants in `scripts/build_release.py`. Mitigation: centralize all target URLs and SHA-256 digests in one `TARGET_SPECS` table so refreshing Python versions before a release is a single clean edit.

## Migration Plan

1. No database schema or data migration is required; `TB6.sqlite` format is unchanged.
2. Existing Windows release packaging (`tblight-<tag>-win64.zip`) and contributor source-checkout workflows remain 100% backward-compatible.
3. Linux and macOS end users install by downloading and extracting `tblight-vX.Y.Z-<target>.tar.gz` and running `./tblight`; upgrading simply extracts the newer archive and reuses the existing database in the OS user-data directory (or portable `TB6.sqlite` if copied alongside `tblight`).
4. Rollback: keep the previous extracted folder or re-download the prior GitHub Release; user databases in OS user-data directories remain untouched.
