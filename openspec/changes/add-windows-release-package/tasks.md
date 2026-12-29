# Tasks

## 1. Backend Server Options & Validation Report Directory

- [x] 1.1 Add optional `--host`, `--port`, and `--no-reload` flags plus a programmatic `run_server()` helper to `app.py` (passing the `app` object directly when reload is disabled while preserving existing `py app.py`, `py app.py --api-only`, `--help`, and missing-DB fail-fast behavior), add unit tests in `test_app_api.py`, and verify `py -m pytest test_app_api.py -v` passes.
- [x] 1.2 Honor optional `TB_REPORT_DIR` environment variable as the default `--report-dir` in `validate_migration_fidelity.py` (preserving `ROOT / "validation_reports"` when unset), add a unit test confirming env/flag precedence, and verify `py validate_migration_fidelity.py --help` exits 0 without modifying files.

## 2. Thin Subcommand CLI & Windows Launcher (`tblight.py` and `tblight.cmd`)

- [x] 2.1 Implement upgrade-safe database path resolution (`--db` / `TB_DB_PATH` > portable `TB6.sqlite` next to launcher or repo root > OS user-data directory `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` on Windows, XDG on Linux, Application Support on macOS) and safe first-run canonical bootstrap (atomic `init_db.init_database()` in packaged default mode only, refusing nonexistent explicit paths and never overwriting existing files) in `tblight.py`; add comprehensive unit tests in `test_tblight_cli.py` and verify `py -m pytest test_tblight_cli.py -v` passes.
- [x] 2.2 Implement `tblight serve` (default when invoked with no subcommand) in `tblight.py`: bind `127.0.0.1:8000` by default with `reload=False`, support `--host`, `--port`, `--no-browser`, and `--db`, open the default browser only after the server is accepting connections, detect an already-running Tourenbuch light instance via `/openapi.json` title probe (open browser and exit 0), and fail cleanly with actionable `--port` guidance when an unrelated process occupies the port; add unit tests with ephemeral localhost listeners in `test_tblight_cli.py` and verify `py -m pytest test_tblight_cli.py -v` passes.
- [x] 2.3 Implement self-describing `--help` and isolated subprocess dispatch in `tblight.py` for `init`, `backup`, `catalog`, `clean`, `restore-fdb`, `migrate`, and `validate` (forwarding resolved `TB_DB_PATH`, migration `--accepted-db`/`--candidate-db`/`TB_REPORT_DIR` defaults, relative `--tbbackup` resolution against caller `cwd`, and exact child exit codes while keeping `app.py` strictly decoupled from migration modules); add unit tests in `test_tblight_cli.py` (including a decoupling check on `app.py`) and verify `py -m pytest test_tblight_cli.py -v` passes.
- [x] 2.4 Add `packaging/windows/tblight.cmd` setting `TB_LAUNCHER_DIR` and `TB_PACKAGED=1`, invoking `"%~dp0runtime\python.exe" "%~dp0app\tblight.py" %*`, and pausing on non-zero exit when launched with no arguments (double-click); add launcher assertions in `test_tblight_cli.py` and verify `py -m pytest test_tblight_cli.py -v` passes.

## 3. Windows Embeddable Release Assembler & Changelog Extractor

- [x] 3.1 Implement `scripts/build_windows_release.py` with pinned Python 3.12 embeddable URL and SHA-256 verification (with local-zip override for offline testing), binary-only `requirements.txt` installation into `runtime/Lib/site-packages`, isolated `runtime/python312._pth` generation, `app/` staging (runtime and pure-stdlib migration scripts, `schema/`, `frontend/dist/`, excluding any `TB6.sqlite`, caches, or tests), `tblight.cmd` placement, `.zip` + `.sha256` emission, and an end-to-end `--smoke-test` command; add `release_build/` to `.gitignore`, add unit tests in `test_release_packaging.py` verifying archive contents, SHA-256 mismatch failure, `._pth` isolation, and absence of `TB6.sqlite`/Node files, and verify `py -m pytest test_release_packaging.py -v` passes.
- [x] 3.2 Implement `scripts/extract_changelog.py` to extract release notes for a given `v*` tag from `CHANGELOG.md` (with deterministic fallback when no matching version heading exists), add unit tests in `test_release_packaging.py`, and verify `py -m pytest test_release_packaging.py -v` passes.

## 4. GitHub Actions Release Workflow & Documentation

- [x] 4.1 Add `.github/workflows/release.yml` triggered on `push: tags: ['v*']` and `workflow_dispatch`, gating `package-windows` (`windows-latest`) on backend `test` and `frontend` checks, running `scripts/build_windows_release.py` + packaged Windows smoke test (`GET /`, `GET /api/stats`, first-run DB bootstrap, running-instance detection, isolated `PYTHONPATH`), uploading artifacts on dry runs, and publishing `tblight-<tag>-win64.zip` + `.sha256` with extracted `CHANGELOG.md` notes on `v*` tags; add workflow validation tests in `test_release_packaging.py` and verify `py -m pytest test_release_packaging.py -v` passes.
- [x] 4.2 Update `README.md`, `SETUP.md`, `DEVELOPMENT.md`, `CHANGELOG.md`, and `.github/development-journal.md` to document Windows 11 prebuilt release usage, upgrade-safe `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` vs. portable override, one-time SmartScreen Mark-of-the-Web note, and `tblight.cmd` subcommands (including Firebird 2.1 migration) while keeping contributor source-checkout docs distinct; verify documented `tblight.py --help` and subcommand `--help` invocations match actual output.

## 5. End-to-End Verification

- [ ] 5.1 Run full backend tests (`py -m pytest -v`) and frontend verification (`npm run typecheck`, `npm run lint`, `npm run test`, `npm run build` in `frontend/`) and confirm all checks pass with zero regressions.
- [ ] 5.2 Assemble a Windows embeddable release locally via `scripts/build_windows_release.py` using the fresh `frontend/dist/` and run its end-to-end smoke test against an isolated temporary `LOCALAPPDATA` with a conflicting `PYTHONPATH`, confirming first-run canonical DB creation, HTTP 200 on `/` and `/api/stats`, subcommand `--help` dispatch, running-instance detection, clean shutdown, and clean `git status`.

## Workflow follow-up

- Archive the change after implementation and review requirements are satisfied.
- Verify the archived specs with `openspec validate --strict`.
