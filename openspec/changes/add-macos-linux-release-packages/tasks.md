# Tasks

## 1. POSIX Launcher & CLI Subprocess Isolation

- [ ] 1.1 Create the unified symlink-aware POSIX launcher `packaging/posix/tblight` (LF line endings, `#!/usr/bin/env sh`, sets `TB_LAUNCHER_DIR` and `TB_PACKAGED=1`, `exec`s `runtime/bin/python3 -I app/tblight.py "$@"`) and add unit tests in `test_release_packaging.py` verifying its syntax/contents plus native launcher execution tests (real `sh` + symlink + hostile `PYTHONPATH` on POSIX; real `cmd.exe` + `tblight.cmd` on Windows).
- [ ] 1.2 Update `tblight.py` so packaged non-Windows subprocess dispatches in `prepare_subcommand_invocation()` pass `-I` and strip `PYTHONPATH`, `run_serve()` recommends `./tblight serve --port <port>` on POSIX port conflicts, and `--help` text lists Windows, macOS, and Linux default database paths; add/update unit tests in `test_tblight_cli.py` and verify `pytest test_tblight_cli.py -v` passes.

## 2. Cross-Platform Release Assembler & Smoke Test

- [ ] 2.1 Implement `scripts/build_release.py` with `TARGET_SPECS` for `win64` (PSF embeddable `.zip`) and `linux-x64`, `macos-arm64`, `macos-x64` (pinned SHA-256-verified `astral-sh/python-build-standalone` `20261215` `install_only_stripped` `.tar.gz`), including safe tar extraction unwrapping `python/` into `runtime/`, `tblight_app.pth` (`../../../../app`) generation, target-specific `pip install --only-binary=:all:` wheel installation, a fast `--check-wheels` dry-run mode validating binary wheel availability across all targets, deterministic symlink/permission-preserving `.tar.gz` and `.zip` creation with forbidden-file guards, and `.sha256` output; retain `scripts/build_windows_release.py` as a backward-compatible wrapper. Verify with unit tests in `test_release_packaging.py` covering `win64`, `linux-x64`, `macos-arm64`, and `macos-x64` layouts, symlinks, `0755` launcher mode, `tblight_app.pth`, `--check-wheels`, SHA-256 mismatch rejection, and forbidden-file blocking (`pytest test_release_packaging.py -v`).
- [ ] 2.2 Extend `smoke_test_release()` in `scripts/build_release.py` to support native Windows (`.zip`) and POSIX (`.tar.gz`) archives — isolating `LOCALAPPDATA` / `XDG_DATA_HOME` / `HOME` and injecting a hostile `PYTHONPATH` to verify `--help`, subcommand `--help`, first-run 47-table DB bootstrap, HTTP 200 on `/` and `/api/stats`, and running-instance detection; verify locally on Windows with `py scripts/build_release.py --target win64 --version v0.0.0-dev --smoke-test` and `py scripts/build_release.py --check-wheels`.

## 3. Continuous Cross-Platform PR CI & Multi-OS Release Promotion

- [ ] 3.1 Update `.github/workflows/ci.yml` to run `python scripts/build_release.py --check-wheels` in `test` (`ubuntu-latest`) and add a lightweight parallel `platform-test` job on `windows-latest` and `macos-latest` running only `pytest test_tblight_cli.py test_release_packaging.py -v` (zero Node.js build, zero runtime downloads). Add CI workflow contract assertions in `test_release_packaging.py` and verify `pytest test_release_packaging.py -v` passes.
- [ ] 3.2 Update `.github/workflows/release.yml` so all `package-*` runtime downloads, archive assembly, and full packaged smoke tests stay deferred strictly to `v*` tag promotion and manual `workflow_dispatch`: run a parallel `package` matrix (`win64` on `windows-latest`, `linux-x64` on `ubuntu-latest`, `macos-arm64` on `macos-latest`) plus `package-macos-x64` (`macos-15-intel`, triggered on `v*` tags or `workflow_dispatch` with `include_macos_x64: true`), each uploading `release-assets-<target>`, with `release` downloading all `release-assets-*` via `merge-multiple: true` and gating publication strictly on `v*` tags and all enabled jobs passing. Update release workflow contract tests in `test_release_packaging.py` and verify `pytest test_release_packaging.py -v` passes.

## 4. End-User & Developer Documentation

- [ ] 4.1 Update `README.md`, `docs/en/index.md`, `docs/de/index.md`, `docs/en/installation.md`, `docs/de/installation.md`, `docs/en/backup-and-catalogs.md`, and `docs/de/sicherung-und-kataloge.md` to document Linux (`linux-x64`) and macOS (`macos-arm64` / `macos-x64`) `.tar.gz` installation, `./tblight` usage, OS user-data paths, safe upgrades, and macOS `xattr -dr com.apple.quarantine` / `curl` guidance; verify with `npm run docs:lint`, `npm run docs:check-links`, and `npm run docs:build` in `docs/`.
- [ ] 4.2 Update `DEVELOPMENT.md` (local `scripts/build_release.py` usage), `CHANGELOG.md` (`[Unreleased]` summary), and `.github/development-journal.md` (key decision on `python-build-standalone` + `.tar.gz` + POSIX `-I` isolation); verify docs linting passes cleanly.

## 5. Final Integration Verification

- [ ] 5.1 Run full backend test suite (`py -m pytest -v`), `openspec validate add-macos-linux-release-packages --strict`, and confirm `git status` contains no generated artifacts (`release_build/`, `frontend/dist/`, `TB6.sqlite`).
