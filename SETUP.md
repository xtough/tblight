# Contributor Source Setup

**Tourenbuch light** supports source builds and local development on:

- Windows (PowerShell 5.1+ or PowerShell 7+)
- macOS (bash/zsh)
- Linux (bash/zsh)

> Looking for the zero-setup Windows 11 release package instead of building from source? See the [Windows 11 Installation Guide](docs/en/installation.md).

## Minimum Requirements

- **Python 3.11+**
- **Node.js 24 LTS or newer** (minimum pinned in `frontend/.nvmrc`)

Firebird 2.1 is **not** required to install, develop, test, or run Tourenbuch light. It is needed only for the optional legacy Tourenbuch VI migration workflow documented in [MIGRATION.md](MIGRATION.md).

## Python Environment, Dependencies and Web UI Build

Create the local Python virtual environment named `tb`, install Python and frontend dependencies, and build the web UI into `frontend/dist/`:

### PowerShell

```powershell
./scripts/setup_env.ps1
.\tb\Scripts\Activate.ps1
```

### bash/zsh

```bash
./scripts/setup_env.sh
source tb/bin/activate
```

The setup script:

1. Checks that Node.js is installed and meets the documented minimum version; otherwise exits early naming the detected and required versions.
2. Creates the `tb` virtual environment and installs Python dependencies from `requirements.txt`.
3. Installs frontend dependencies strictly from `frontend/package-lock.json` (`npm ci`) and builds the web UI into `frontend/dist/`.

Build output (`frontend/dist/`), installed packages (`frontend/node_modules/`), and generated OpenAPI contract files are git-ignored and never committed.

### Distribution Modes

- **Contributor source checkout**: Local build via `setup_env.*` (requires Python 3.11+ and Node.js 24 LTS+).
- **Prebuilt Windows 11 release**: Self-contained `tblight-<tag>-win64.zip` via GitHub Releases bundling `frontend/dist/` and the official PSF-signed Python 3.12 embeddable runtime — zero local Python or Node.js required (see [docs/en/installation.md](docs/en/installation.md)).

## Obtaining a `TB6.sqlite` Database

Choose whichever path fits your workflow:

1. **Start fresh (no Firebird required)**:

   ```bash
   # Create an empty canonical 47-table database with 27 seeded reference lookup tables
   py init_db.py

   # Or create the initial logbook owner in the same step
   py init_db.py --owner-first-name "Ada" --owner-last-name "Lovelace" --owner-nickname "Ada"
   ```

   If you omit `--owner-*`, you can set the initial logbook owner later in the web UI on the **Persons** (`/personen`) tab or via `POST /api/nutzer`. You can also import `.tblight.zip` / `.tblight.json` starter catalog packages on `/datenbank` or via `py catalog_pkg.py import`.

2. **Restore an existing SQLite backup**:

   ```bash
   py backup_db.py restore --input ./TB6-backup.sqlite.zip --yes
   ```

   You can also restore a `.sqlite` or `.sqlite.zip` backup directly on the **Database** (`/datenbank`) tab.

3. **Optional — Migrate from a Tourenbuch VI Firebird 2.1 backup**:
   See [MIGRATION.md](MIGRATION.md) for Firebird 2.1 prerequisites, `fdb_restore.py`, `migrate_to_sqlite.py`, `validate_migration_fidelity.py`, and `clean_db.py`.
   To export a schema diagram, pass `--er-diagram` to `migrate`. The diagram goes in the candidate database directory, so you do not need write access to the application folder for the export.

## Runtime Environment Variables

All variables are optional; defaults apply when omitted:

- `TB_DB_PATH`: Path to the runtime SQLite database (`TB6.sqlite` in the repo root by default for source checkouts; overrides portable and `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` defaults in `tblight.py`).
- `TB_MAX_BACKUP_BYTES`: Maximum backup upload/extraction size for `/api/backup/restore` (default `268435456` / 256 MiB).

Firebird migration variables (`TBBACKUP`, `TB_FIREBIRD_*`, `TB_ISQL_PATH`, `TB_REPORT_DIR`) are documented in [MIGRATION.md](MIGRATION.md).

## Running the Application

Start the local server (API under `/api` and web UI on <http://localhost:8000>):

```bash
py app.py
py app.py --help
```

`app.py` refuses to start with actionable guidance if the configured SQLite database file or frontend build (`frontend/dist/`) is missing, and never silently creates a 0-byte database file.

To run only the JSON API without a frontend build:

```bash
py app.py --api-only
```

To inspect the unified CLI subcommands (`serve`, `init`, `backup`, `catalog`, `clean`, and migration helpers):

```bash
py tblight.py --help
```

## Next Steps for Developers

For hot-reload frontend development, non-destructive `TB_DB_PATH` testing, `pytest`/`vitest` suites, OpenAPI code generation, documentation linting, and local Windows release packaging, see [DEVELOPMENT.md](DEVELOPMENT.md).
