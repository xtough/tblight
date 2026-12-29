# Design

## Context

See `proposal.md` for motivation and `specs/prebuilt-release-package/spec.md` for normative behavior.

Currently, **Tourenbuch light** runs only from a source checkout requiring Python 3.11+ and Node.js 24+ (`SETUP.md`). Inspection of the codebase establishes three favorable facts for prebuilt packaging:
- **Zero Node.js runtime dependency**: `frontend/dist/` is a static Vite SPA (~1.25 MB across 5 files).
- **Lean Python runtime footprint**: `requirements.txt` contains only 14 pinned packages (~17.7 MB uncompressed); 13 are pure-Python wheels and the sole native package (`pydantic_core`) publishes prebuilt `win_amd64` wheels on PyPI. `sqlite3` is in Python's stdlib.
- **Pure-stdlib maintenance & migration CLIs**: `init_db.py`, `backup_db.py`, `catalog_pkg.py`, `clean_db.py`, `fdb_restore.py`, `migrate_to_sqlite.py`, and `validate_migration_fidelity.py` have zero third-party dependencies (~100 KB total).

Existing architectural constraints remain strictly intact: `TB6.sqlite` is the sole contract between migration and the application/UI (`app.py` never imports migration code), the fidelity gate (`validate_migration_fidelity.py`) remains mandatory before promotion, and all Firebird tooling remains strictly **Firebird 2.1** (`gbak`, `isql`).

## Goals / Non-Goals

**Goals:**
- Deliver a self-contained, offline-capable Windows 11 `.zip` release (~20 MB) with PSF-signed embeddable Python and minimal CI complexity (zero local compilation, no Rust/C bundler toolchain).
- Make double-clicking `tblight.cmd` safe across upgrades, tolerant of double-launches, and free of Windows Firewall prompts or Defender AV false positives.
- Expose maintenance and Firebird 2.1 migration tools through a thin subcommand CLI using the bundled Python runtime without coupling `app.py` to migration modules.
- Keep the directory layout and CLI cross-platform-ready so Linux/macOS archives (or `.whl` + `uvx`) can be added later without redesigning the app.

**Non-Goals:**
- Windows MSI/MSIX installer, Start Menu shortcuts, auto-updater, or system-tray daemon (a transparent console window with clean `Ctrl+C` / window-close shutdown is intentional for MVP).
- Code-signing infrastructure (EV/OV certificate or Azure Trusted Signing) in MVP.
- Linux and macOS release CI jobs in this initial change (tracked as optional follow-up once Windows MVP ships).
- Bundling Firebird 2.1 binaries or non-source region catalog datasets (region catalogs stay decoupled as standalone `#45` GitHub Release `.tblight.zip` assets).
- Modifying `/api/backup/status` or the frontend UI (the console banner displays the resolved `TB6.sqlite` path cleanly without API churn).

## Decisions

### 1. Packaging Format: Official Python Windows Embeddable Package (`.zip`)

- **Choice**: Assemble a portable archive around `python-3.12.x-embed-amd64.zip` downloaded directly from `python.org` (pinned version + SHA-256 checksum verified in `scripts/build_windows_release.py`), with `requirements.txt` installed via `pip install --only-binary=:all: --platform win_amd64 --python-version 3.12 --implementation cp --target runtime/Lib/site-packages` (honoring pinned versions while also resolving newly required transitive binary wheels such as `opentelemetry-api` after Dependabot updates).
- **Rationale**:
  - `python.exe` and `python312.dll` are digitally signed by the Python Software Foundation, avoiding the Windows Defender AV false positives and 1–3 s `%TEMP%` extraction lag that affect PyInstaller `--onefile`.
  - CI takes under a minute on `windows-latest` with zero C/Rust compilation or PyInstaller hidden-import maintenance.
  - Works 100% offline from first run for non-technical users.
- **Alternatives considered**:
  - *PyInstaller `--onefile` / `--onedir`*: `--onefile` triggers frequent Defender heuristics and temp-unpack delay; `--onedir` still produces an unsigned bootloader `.exe` with bundler complexity for no benefit over PSF-signed embeddable Python.
  - *PyApp (Rust bootstrapper)*: Small release (~5 MB), but requires internet on first launch, a Rust toolchain in CI, and still produces an unsigned `.exe`.
  - *Nuitka*: Still embeds `libpython`, adds 10–20 min MSVC CI builds, and remains unsigned.
  - *Wheel + `uvx` only*: Smallest cross-platform artifact (~1.5 MB), but requires non-technical Windows users to install `uv` and use PowerShell.

### 2. Archive Layout & Isolated Runtime (`python312._pth`)

```text
tblight-<tag>-win64/
  tblight.cmd                 # Windows double-click & CLI entrypoint
  app/
    tblight.py                # Thin CLI dispatcher & server launcher
    app.py, api_models.py, backup_db.py, catalog_pkg.py, init_db.py, clean_db.py
    fdb_restore.py, migrate_to_sqlite.py, validate_migration_fidelity.py
    schema/                   # schema.sql + seed_reference.sql
    frontend/dist/            # Prebuilt Vite SPA (static files only)
  runtime/
    python.exe, python312.dll, python312.zip, ...
    python312._pth            # Pins sys.path strictly to bundled runtime + ../app
    Lib/site-packages/        # 14 pinned requirements.txt wheels
```

- **Isolation via `python312._pth`**: Python's Windows embeddable distribution ignores `PYTHONPATH` and user site-packages when a `._pth` file is present. Writing explicit lines (`python312.zip`, `.`, `Lib\site-packages`, `..\app`, `import site`) guarantees total isolation from any system Python installed on the user's machine.
- **Launcher detection**: `tblight.cmd` sets `TB_LAUNCHER_DIR=%~dp0` and `TB_PACKAGED=1` before invoking `"%~dp0runtime\python.exe" "%~dp0app\tblight.py" %*`. When invoked with zero arguments (double-click) and `tblight.py` exits non-zero, `tblight.cmd` executes `pause` so error messages stay visible instead of closing the console immediately.

### 3. Upgrade-Safe Database Path Resolution & First-Run Bootstrap

- **Resolution precedence** (implemented as a pure, unit-tested helper in `tblight.py`):
  1. Explicit `--db <path>` CLI flag or `TB_DB_PATH` environment variable (`explicit=True`).
  2. Portable override: if `TB6.sqlite` exists in `TB_LAUNCHER_DIR` (packaged mode) or repository root (source checkout), use it (`explicit=False`).
  3. Default fallback:
     - In packaged mode (`TB_PACKAGED=1`): OS user-data directory — `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` on Windows (falling back to `~/AppData/Local/TourenbuchLight/TB6.sqlite`), `$XDG_DATA_HOME/tourenbuch-light/TB6.sqlite` (`~/.local/share/...`) on Linux, `~/Library/Application Support/TourenbuchLight/TB6.sqlite` on macOS.
     - In source checkouts: `<repo_root>/TB6.sqlite` (unchanged from today).
- **Why `%LOCALAPPDATA%` over `Documents\`**: Windows 11 commonly auto-syncs `Documents\` via OneDrive, which causes SQLite file-locking conflicts and conflicted copies on active databases. `%LOCALAPPDATA%` is local-only, writable without admin privileges, and survives extracting `tblight-v0.2.0-win64.zip` into a new folder.
- **Never ship a pre-created `TB6.sqlite` inside the `.zip`**: Eliminates the risk of overwriting a portable user database on unzip-over-existing. Instead, when `tblight serve` runs in packaged mode with `explicit=False` and the resolved DB file does not exist, `tblight.py` calls `init_db.init_database(db_path)` atomically before launching `app.py`.
- **Preserving `sqlite-bootstrap` safety**: Explicit nonexistent `--db` / `TB_DB_PATH` paths and direct `py app.py` invocations continue to fail fast without creating files, preventing typos from silently creating empty databases.

### 4. Thin Subcommand CLI (`tblight.py`) & Strict Migration Decoupling

- **Subcommand map**:
  - *(no subcommand)* or `serve` -> server startup (default `127.0.0.1:8000`, `reload=False`, auto-open browser).
  - `init` -> `init_db.py`
  - `backup` -> `backup_db.py`
  - `catalog` -> `catalog_pkg.py`
  - `clean` -> `clean_db.py`
  - `restore-fdb` -> `fdb_restore.py`
  - `migrate` -> `migrate_to_sqlite.py`
  - `validate` -> `validate_migration_fidelity.py`
- **Subprocess isolation for dispatched tools**: `tblight.py` dispatches maintenance and migration subcommands via `subprocess.run([sys.executable, str(APP_DIR / script), *forwarded_args], env=child_env)` (preserving `stdin`/`stdout`/`stderr`, caller `cwd`, and exact exit code).
  - **Architectural compliance**: `app.py` never imports `migrate_to_sqlite.py`, `fdb_restore.py`, or `validate_migration_fidelity.py`, and even `tblight.py` never imports Firebird migration code into the server process.
  - **Environment & path forwarding**:
    - For `init`, `backup`, `catalog`, `clean`: sets `TB_DB_PATH` in `child_env` to the launcher's resolved DB path (unless already explicitly set by the user).
    - For `migrate`: unless `--help`/`-h` or explicit `--accepted-db`/`--candidate-db` were passed, ensures `resolved_db.parent` exists and forwards `--accepted-db <resolved_db>` and `--candidate-db <resolved_db>.candidate`; if `--tbbackup` is a relative path that exists relative to the caller's `cwd`, resolves it to an absolute path so `migrate_to_sqlite.py`'s `ROOT`-relative helper finds files in the user's working directory.
    - For `validate`: similarly defaults `--target-db`, `--accepted-db`, and `--report-dir <resolved_db.parent>/validation_reports` when not explicitly supplied.
    - For `restore-fdb`: runs directly in caller's `cwd` (already how `fdb_restore.py` locates `TB*.fbk.zip` and writes `TB6DATENBANK.FDB`).

### 5. Localhost Server Startup, Browser Launch & Running-Instance Detection

- **Bind `127.0.0.1` by default in `tblight serve`**: Avoids the Windows Defender Firewall inbound-access dialog triggered by `0.0.0.0`.
- **Programmatic `uvicorn.Server` with readiness probe**: Instead of opening the browser on a blind `sleep`, `tblight serve` configures `uvicorn.Config(backend.app, host=host, port=port, reload=False)` (passing the app object directly, never string `"app:app"` with `reload=True`) and starts a background watcher thread (or `server.startup` hook) that waits until `server.started` is `True` (or the localhost socket responds) before calling `webbrowser.open(url)`.
- **Running-instance detection on occupied port**:
  1. Before starting uvicorn, probe whether `(host, port)` is already accepting TCP connections.
  2. If occupied, send a short-timeout (`1.0 s`) HTTP `GET` to `http://<probe_host>:<port>/openapi.json` and check that the JSON response has `"info": {"title": "Tourenbuch light"}` (verified against `app.py`'s FastAPI title).
  3. If it matches Tourenbuch light: print `"Tourenbuch light is already running at <url>"`, open `<url>` in the browser (unless `--no-browser`), and return exit code `0`.
  4. If it does not match (unrelated process on that port): print an actionable error (`Port <port> is already in use by another program. Run: tblight.cmd serve --port 8001`) and return exit code `1`.
- **Backward-compatible `app.py` flags**: Add optional `--host` (default `0.0.0.0` for direct `app.py` to preserve existing dev LAN testing, or overridden by `tblight serve` to `127.0.0.1`), `--port` (default `8000`), and `--no-reload` to `app.py` so both direct dev use and programmatic use stay clean.

### 6. GitHub Actions Release Pipeline & Changelog Extraction

- **Separate workflow (`.github/workflows/release.yml`)** triggered on:
  - `push: tags: ['v*']` (strictly excluding non-app tags like `catalog-*`!)
  - `workflow_dispatch` (builds, smoke-tests, and uploads the `.zip` + `.sha256` as workflow artifacts without publishing a GitHub Release).
- **Job flow**:
  1. `test` (`ubuntu-latest`): `pytest -v` + offline OpenAPI export artifact (mirrors `ci.yml`).
  2. `frontend` (`ubuntu-latest`, `needs: test`): `npm ci`, `codegen`, `typecheck`, `lint`, `test`, `vite build`, clean-git-status check, upload `frontend/dist/` artifact.
  3. `package-windows` (`windows-latest`, `needs: [test, frontend]`): downloads `frontend/dist/`, runs `python scripts/build_windows_release.py --version <tag> --frontend-dist frontend/dist --output-dir release_build`, runs end-to-end smoke test (extracts the produced `.zip` into a clean temp dir with an isolated `LOCALAPPDATA`, starts `tblight.cmd serve --no-browser --port <free_port>`, verifies first-run canonical DB auto-creation, HTTP 200 on `/` containing HTML and HTTP 200 on `/api/stats` returning JSON, verifies running-instance detection on a second launch, and shuts down cleanly), and uploads the `.zip` + `.sha256`.
  4. `release` (`ubuntu-latest`, `needs: package-windows`, `if: startsWith(github.ref, 'refs/tags/v')`): extracts release notes for `<tag>` from `CHANGELOG.md` via `scripts/extract_changelog.py` (falling back to `[Unreleased]` or GitHub auto-generated notes if no matching version heading exists) and publishes via `gh release create` with `permissions: contents: write`.
- **Reproducibility**: `scripts/build_windows_release.py` pins the exact Python 3.12 embeddable version, URL, and expected SHA-256 digest in constants (overridable via CLI flags for offline testing with local zip fixtures) and verifies the digest before extraction.

## Risks / Trade-offs

- **[Risk] Windows 11 SmartScreen prompt on first launch of downloaded `.cmd`** -> Windows attaches Mark-of-the-Web (`Zone.Identifier`) to downloaded `.zip` files, which can show a one-time blue SmartScreen prompt (*"More info -> Run anyway"*) on `tblight.cmd`. Mitigation: document this clearly in `README.md` release instructions; unlike unsigned PyInstaller `--onefile` `.exe`s, PSF-signed `python.exe` avoids Defender AV quarantine.
- **[Risk] Bundled Python security patches** -> Shipping a pinned `python-3.12.x-embed-amd64.zip` means each release embeds that CPython patch version. Mitigation: pin the version and SHA-256 in one clear constant block in `scripts/build_windows_release.py` so bumping to the latest 3.12.x patch is a 2-line change before tagging a release.
- **[Risk] Windows Defender or file locks during `migrate` / `backup`** -> Antivirus scanners can momentarily lock newly created SQLite files. Mitigation: existing `backup_db._replace_with_retry` and atomic temp-file staging in `init_db.py` already handle transient Windows rename locks; `%LOCALAPPDATA%` avoids OneDrive sync locks.
- **[Risk] `migrate_to_sqlite.py` writes `validation_reports/` under `ROOT` (`app/`) when invoked directly by `run_validation`** -> In a packaged folder extracted under a user-writable directory this succeeds, and passing explicit `--report-dir` in `tblight validate` keeps reports in user data; if a user puts the extracted zip under a read-only path (e.g. `Program Files`), `migrate_to_sqlite.py`'s internal `run_validation()` could fail writing `app/validation_reports/`. Mitigation: honor optional `TB_REPORT_DIR` env var in `validate_migration_fidelity.py` (defaulting to `ROOT / "validation_reports"` unchanged) and have `tblight migrate` / `tblight validate` set `TB_REPORT_DIR` to `<resolved_db.parent>/validation_reports` when not explicitly set.
- **[Risk] Tag collision with `#45` catalog releases (`catalog-elbsandstein-v1`)** -> Mitigation: trigger `.github/workflows/release.yml` strictly on `tags: ['v*']` (starts with `v`), never `*v*`.

## Migration Plan

1. No database schema or data migration is required; `TB6.sqlite` format is unchanged.
2. Existing source-checkout users continue running `./scripts/setup_env.ps1`/`.sh` and `py app.py` identically.
3. End users upgrade packaged releases by downloading and extracting the new `tblight-vX.Y.Z-win64.zip` and double-clicking `tblight.cmd` (which automatically opens `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite`, or a portable `TB6.sqlite` if copied next to `tblight.cmd`).
4. Rollback: keep the previous extracted `tblight-vX.Y.Z-win64/` folder or re-download the prior GitHub Release; `TB6.sqlite` and `TB6.sqlite.previous` in `%LOCALAPPDATA%\TourenbuchLight\` remain untouched.
