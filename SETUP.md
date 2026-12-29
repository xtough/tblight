# Platform-Independent Setup

**Tourenbuch light** supports development and migration workflows on:

- Windows (PowerShell 5.1+ or PowerShell 7+)
- macOS (bash/zsh)
- Linux (bash/zsh)

## Minimum Requirements

- Python 3.11+
- Node.js 24 LTS or newer (the minimum is pinned in `frontend/.nvmrc`)
- Firebird 2.1 `isql` client
- Firebird database backup/input file (`TB6DATENBANK.FDB` by default)

## Python Environment, Dependencies and Web UI Build

Create the local project environment named `tb`, install dependencies, and build the web UI.

### PowerShell

```powershell
./scripts/setup_env.ps1
.\\tb\\Scripts\\Activate.ps1
```

### bash/zsh

```bash
./scripts/setup_env.sh
source tb/bin/activate
```

The setup script:

1. Checks that Node.js is installed and at least the minimum version. If not, it stops and names the detected and required versions.
2. Creates the `tb` venv and installs Python dependencies from `requirements.txt` (if `requirements.txt` is missing, it installs runtime modules and creates the file).
3. Installs the frontend dependencies strictly from `frontend/package-lock.json` (`npm ci`) and builds the web UI into `frontend/dist/`.

Build output (`frontend/dist/`) and installed packages (`frontend/node_modules/`) are git-ignored and never committed.

### Transition Note for Existing Contributors

Earlier versions served a vanilla JS page from `static/` and needed Python only.
After updating:

1. Install Node.js 24 LTS or newer.
2. Re-run `./scripts/setup_env.ps1` or `./scripts/setup_env.sh` once.
3. `py app.py` now refuses to start if the web UI build is missing, and tells you how to build it. Use `py app.py --api-only` to run only the API without Node.js.

Distribution options for the web UI:

- **A (contributor source checkout):** local source build at setup time (requires Node.js).
- **B (rejected):** committed build output.
- **C (prebuilt release, issue #9):** self-contained Windows 11 `.zip` via GitHub Releases (`tblight-<tag>-win64.zip`), bundling prebuilt static `frontend/dist/` assets and the official PSF-signed Python 3.12 Windows embeddable runtime — zero local Node.js or Python installation required (see [README.md](README.md)).

## Canonical Environment Variables

- `TB_DB_PATH`: path to runtime SQLite database (`TB6.sqlite` in repo root by default for source checkouts; overrides portable and `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` defaults in `tblight.py`)
- `TB_REPORT_DIR`: directory for migration fidelity validation reports (`validation_reports/` in repo root by default)
- `TBBACKUP`: path to Firebird input database/backup file (TB6 migration only)
- `TB_FIREBIRD_HOST`: Firebird host (`localhost` default)
- `TB_FIREBIRD_USER`: Firebird user (`SYSDBA` default)
- `TB_FIREBIRD_PASS`: Firebird password (`masterkey` default)
- `TB_ISQL_PATH`: explicit path to `isql` executable

All variables are optional; defaults are used when omitted.

## Canonical Commands

These commands are the same on all supported platforms. Run any CLI with `--help` for full options and examples.

### Initialize a fresh database (no Firebird required)

```bash
py init_db.py
py init_db.py --db ./TB6_fresh.sqlite --owner-first-name "Ada" --owner-last-name "Lovelace"
py init_db.py --help
```

### Prune a migrated database to the canonical 47-table schema

```bash
py clean_db.py --dry-run
py clean_db.py --db ./TB6.sqlite --output ./TB6_clean.sqlite
py clean_db.py --db ./TB6.sqlite --in-place
py clean_db.py --help
```

### 0. Restore Firebird backup

```bash
py fdb_restore.py
```

Or specify a backup file explicitly:

```bash
py fdb_restore.py "TB Sicherung 20260613_1207.fbk.zip"
```

### 1. Run migration (candidate -> validate -> promote)

```bash
py migrate_to_sqlite.py
```

### 2. Run fidelity validation only

```bash
py validate_migration_fidelity.py
```

### 3. Override Firebird input file explicitly

```bash
py migrate_to_sqlite.py --tbbackup ./TB6DATENBANK.FDB
```

### 4. Run local server (API and web UI)

```bash
py app.py
py app.py --help
```

Serves the API under `/api` and the web UI on <http://localhost:8000>.
Exits with actionable instructions if the SQLite database file or frontend build is missing (never silently creates a 0-byte database file).

### 5. Run the API only (no web UI build required)

```bash
py app.py --api-only
```

## Shell Examples

### PowerShell

```powershell
$env:TBBACKUP = "C:/data/TB6DATENBANK.FDB"
$env:TB_ISQL_PATH = "C:/Program Files/Firebird/Firebird_2_1/bin/isql.exe"
py migrate_to_sqlite.py
```

### bash/zsh

```bash
export TBBACKUP="/data/TB6DATENBANK.FDB"
export TB_ISQL_PATH="/opt/firebird/bin/isql"
py migrate_to_sqlite.py
```

## Preflight Diagnostics

Both migration and validation commands print preflight diagnostics before execution, including:

- resolved root path
- resolved Firebird input (`TBBACKUP`)
- resolved Firebird DSN
- resolved `isql` executable path
- target database path (validation)

If a required dependency is missing, execution exits early with actionable messages.

## Compatibility Notes and Known Limitations

- Firebird server/client compatibility must match the source database format.
- Local Firebird access assumes `host:path` DSN syntax.
- Spaces in file paths are supported; quote env var values in shells.
- If `isql` is not on `PATH`, set `TB_ISQL_PATH` explicitly.
- This workflow does not provide an alternate non-Firebird extraction backend.

## Fallback Guidance

If setup fails:

1. Run `py validate_migration_fidelity.py --help` and verify expected parameters.
2. Set `TB_ISQL_PATH` explicitly to a known working `isql` binary.
3. Set `TBBACKUP` explicitly to a known readable Firebird database file.
4. Re-run migration/validation and inspect preflight diagnostics.

## Manual Cross-Platform Verification Steps

Use this checklist to verify equivalent behavior across Windows and at least one non-Windows environment:

1. Set `TBBACKUP` and `TB_ISQL_PATH` explicitly.
2. Run `py migrate_to_sqlite.py` and confirm promotion succeeds.
3. Run `py validate_migration_fidelity.py` and confirm PASS/FAIL matches for the same data snapshot.
4. Compare generated `validation_reports/latest.json` summary fields (`status`, `checks_run`, `blocking_failures`).

## Development

For non-destructive testing of fresh or cleaned canonical SQLite databases alongside your real `TB6.sqlite` via `TB_DB_PATH` and canonical schema maintenance, see [DEVELOPMENT.md](DEVELOPMENT.md).

### Frontend Development (hot reload)

Run the API and the Vite dev server side by side:

```bash
py app.py --api-only
```

```bash
cd frontend
npm run dev
```

Open the URL printed by Vite (default <http://localhost:5173>); `/api` requests are proxied to <http://localhost:8000>.

Frontend checks (all run in CI):

```bash
cd frontend
npm run typecheck   # TypeScript 7 (tsc --noEmit)
npm run lint        # oxlint
npm run test        # Vitest
npm run build       # production build into frontend/dist/
```

### Running Tests

Backend unit tests (`pytest`) cover the API, the web UI serving behaviour, migration delta logic, and `fdb_restore.py`:

```bash
py -m pytest -v
```

### Maintenance Guidance

When scripts or dependencies change:

1. Keep canonical commands in this file up to date.
2. Keep preflight diagnostics aligned with required dependencies.
3. Re-run manual cross-platform verification checklist.
4. Update `MIGRATION_FIDELITY.md` when validation behavior or report contracts change.

### Dependency Manifest Maintenance

After changing frontend dependencies, run `npm install <package>@latest` in `frontend/` and commit both `package.json` and `package-lock.json`.

After changing Python runtime dependencies:

1. Activate the `tb` environment.
2. Install/update packages.
3. Regenerate `requirements.txt` with:

```bash
py -m pip freeze > requirements.txt
```
