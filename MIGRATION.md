# Migrating from Tourenbuch VI (Firebird 2.1 to SQLite)

This guide covers the optional technical workflow for migrating an existing **Tourenbuch VI** (2012) Firebird database (`TB6DATENBANK.FDB` or `TB*.fbk.zip`) into **Tourenbuch light**'s SQLite runtime database (`TB6.sqlite`).

> For prebuilt packages on Windows (`tblight.cmd`) or macOS/Linux (`tblight`), see the shorter end-user walkthrough in [English](docs/en/migration.md) or [Deutsch](docs/de/migration.md). Firebird migration on macOS/Linux is untested, independently of normal app support.

## Prerequisites

- **Firebird 2.1.7 Server Package** (Classic or Superserver, tested with **2.1.7**) installed and running locally from [firebirdsql.org/en/firebird-2-1](https://firebirdsql.org/en/firebird-2-1/) (*Downloads -> Server Packages -> Discontinued Versions -> Firebird 2.1*):
  - **Windows 64-bit (recommended)**: `Firebird-2.1.7.18553_0_x64.exe` (*64-bit Classic & Superserver — Windows executable installer*, installs the Firebird 2.1 Server service plus `gbak.exe` and `isql.exe` into `C:\Program Files\Firebird\Firebird_2_1\bin\`).
  - **Linux / macOS (untested migration)**: A compatible Classic (`FirebirdCS`) or Superserver (`FirebirdSS`) 2.1.7 package might also work. Migration on these platforms has never been tested; confirmations and contributions are welcome. Historical binaries may not work on a modern OS or architecture, particularly Apple Silicon. Launcher/platform tests do not certify Firebird migration.
  - **Required components**: The migration pipeline needs **all three** parts — a **running Firebird 2.1 server** listening on `localhost:3050` (both `fdb_restore.py` and `migrate_to_sqlite.py` connect via `localhost:<path>`), **`gbak`** (restoring `.fbk.zip` -> `TB6DATENBANK.FDB`), and **`isql`** (schema/data extraction and fidelity-gate SQL queries, because Python Firebird drivers require Firebird 3+). **`gbak` alone is not sufficient**, and the **Embedded ZIP** (`*_embed.zip`) does **not** work out of the box (no `gbak`, no `isql`, no TCP server).
  - **Version constraint**: The tested migration path is **Firebird 2.1.7 on Windows**, with a restored **ODS 11.1** input. The exporter and validator use built-in `TRIM()` (added in Firebird 2.0). **Firebird 3, 4, or 5** cannot open the ODS 11.x input and are not supported replacements.
  - **Historical Firebird 1.5**: The author's [Tourenbuch VI technical foundations](http://www.gipfelbuch.de/tourenbuch/) identify **Firebird Embedded 1.5** as the original backend. Restoring an original backup with 1.5 might be possible but is untested here. Full migration with the current scripts is not supported on 1.5: it lacks the SQL used by export/validation and cannot open a database restored as ODS 11.1. This historical origin does not imply all original Tourenbuch VI files were already ODS 11.1; use 2.1.7 for this workflow.
  - Once `TB6.sqlite` is migrated and verified, Firebird 2.1 is no longer needed and can be stopped or uninstalled.
- A Tourenbuch VI backup archive (`TB Sicherung YYYYMMDD_HHMM.fbk.zip`) or an already restored `TB6DATENBANK.FDB`.
- Either a configured contributor checkout ([SETUP.md](SETUP.md)) or an installed/extracted release package (`tblight.cmd` on Windows, `tblight` on POSIX).
- Tools on `PATH`, or explicit `TB_GBAK_PATH` and `TB_ISQL_PATH` values pointing to **Firebird 2.1** executables. On POSIX, an ODBC executable also called `isql` is not a substitute. The Firebird service account must be able to traverse the input directory and create/read/write the `.FDB`; arrange narrowly scoped access, not a root application launch or a broad home-directory permission change.

## Packaged Windows CLI Quick Path

From PowerShell or Command Prompt inside the extracted release folder:

```powershell
.\tblight.cmd restore-fdb "TB Sicherung 20260613_1207.fbk.zip"
.\tblight.cmd migrate --tbbackup .\TB6DATENBANK.FDB
.\tblight.cmd validate
.\tblight.cmd clean --in-place
```

## Source-Checkout Migration Workflow

Complete [source setup](SETUP.md) first, then work in the repository root. Windows examples below use `py` with the `tb` virtual environment activated (`.\tb\Scripts\Activate.ps1`). For POSIX, use `python` in the activated environment as shown here, not the Windows `py` launcher:

```sh
source tb/bin/activate
# Replace example paths with your actual Firebird 2.1 installation paths
export TB_GBAK_PATH='/opt/firebird/bin/gbak'
export TB_ISQL_PATH='/opt/firebird/bin/isql'
"$TB_GBAK_PATH" -z
"$TB_ISQL_PATH" -z
# If isql opens its SQL prompt, type QUIT;

# Skip restoration if an .FDB already exists
python fdb_restore.py "/path/to/TB Sicherung 20260613_1207.fbk.zip"
python migrate_to_sqlite.py --tbbackup "$PWD/TB6DATENBANK.FDB"
# Only continue after migration succeeds; validate before pruning tables
python validate_migration_fidelity.py --tbbackup "$PWD/TB6DATENBANK.FDB"
python clean_db.py --db ./TB6.sqlite --in-place
python tblight.py
```

These POSIX Firebird migration commands are **untested**. Stop any running Tourenbuch light instance first, retain your original backup, and configure changed-password variables from the credential section below before restoration. Verify Firebird 2.1 version output and server access permissions before starting. Use `python3` for environment creation if needed; the activated `tb` environment supplies `python`.

### Packaged POSIX Quick Path (Untested)

With the same working Firebird server/tool/permission prerequisites, run in an extracted release folder:

```sh
./tblight restore-fdb "/path/to/TB Sicherung 20260613_1207.fbk.zip"
./tblight migrate --tbbackup "$PWD/TB6DATENBANK.FDB"
./tblight validate --tbbackup "$PWD/TB6DATENBANK.FDB"
./tblight clean --in-place
./tblight
```

For an installed package use `tblight` or `~/.local/bin/tblight` instead, from a Firebird-accessible working directory. Unlike direct source scripts, packaged migration writes directly to the resolved active database location:

| Platform | Default accepted database |
| --- | --- |
| Windows | `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` |
| macOS | `~/Library/Application Support/TourenbuchLight/TB6.sqlite` |
| Linux | `${XDG_DATA_HOME:-$HOME/.local/share}/tourenbuch-light/TB6.sqlite` |

An existing portable `TB6.sqlite` beside the launcher takes precedence over these defaults. `TB_DB_PATH` overrides both and should be an absolute path used consistently for migration, cleanup, and launch. Explicit `--accepted-db`/`--candidate-db` flags alone do not configure subsequent commands. No post-migration copy is needed when the active location was already targeted; when moving a database elsewhere, stop the app and copy the accepted file or restore it through the **Database** tab.

### 1. Restore a Firebird Backup Archive (`fdb_restore.py`)

`fdb_restore.py` extracts `.fbk` from a `TB*.fbk.zip` archive to a temporary file, patches legacy FSS character-set metadata, invokes Firebird 2.1 `gbak -rep -v`, offers a backup before overwriting an existing `TB6DATENBANK.FDB` in the working directory, and cleans up temporary files automatically:

```powershell
# Auto-discover a TB*.fbk.zip backup in the current directory
py fdb_restore.py

# Or specify the backup file explicitly
py fdb_restore.py "TB Sicherung 20260613_1207.fbk.zip"
```

Restoration uses user `SYSDBA` and the first nonempty password from `ISC_PASSWORD`, then `ISQL_PASSWORD`, otherwise `masterkey` without prompting. Migration and validation separately default to `SYSDBA/masterkey` through `TB_FIREBIRD_USER`/`TB_FIREBIRD_PASS`. If an older release prompts for the SYSDBA password, enter `masterkey` for an unchanged installation, or your changed installation password. Do not reset a secured server to the default. Authentication errors are reported without retries or another password prompt.

For nondefault credentials, configure **both stages** before running restoration and migration. Replace these placeholders with your password; password-bearing commands can remain in shell history:

```powershell
# PowerShell
$env:ISC_PASSWORD = "YOUR_SYSDBA_PASSWORD"
$env:TB_FIREBIRD_PASS = $env:ISC_PASSWORD
```

```sh
# bash/zsh
export ISC_PASSWORD='YOUR_SYSDBA_PASSWORD'
export TB_FIREBIRD_PASS="$ISC_PASSWORD"
```

Unset these variables or close the terminal when finished. No supplied passwords are written to configuration files by the migration scripts.

### 2. Migrate and Promote to SQLite (`migrate_to_sqlite.py`)

```powershell
# Run full migration: Firebird 2.1 -> TB6.sqlite.candidate -> fidelity gate -> promote to TB6.sqlite
py migrate_to_sqlite.py

# Override the Firebird input file explicitly
py migrate_to_sqlite.py --tbbackup ./TB6DATENBANK.FDB
```

`migrate_to_sqlite.py` writes a candidate database to `TB6.sqlite.candidate`, adds deterministic secondary indexes and `ANALYZE` statistics, and runs the migration fidelity and delta gates before promoting:

- **On PASS**: `TB6.sqlite.candidate` is promoted to `TB6.sqlite`, and any previous `TB6.sqlite` is preserved as `TB6.sqlite.previous`.
- **On FAIL**: `TB6.sqlite` is left untouched and `TB6.sqlite.candidate` remains on disk for inspection.

### 3. Re-Validate an Existing `TB6.sqlite` (`validate_migration_fidelity.py`)

```powershell
py validate_migration_fidelity.py
py validate_migration_fidelity.py --help
```

See [MIGRATION_FIDELITY.md](MIGRATION_FIDELITY.md) for check classification, blocking criteria, and JSON validation report format, and [FIREBIRD_INTERNALS.md](FIREBIRD_INTERNALS.md) for reverse-engineered TB6 Firebird internals.

### 4. Optionally Prune Legacy Tables (`clean_db.py`)

`migrate_to_sqlite.py` migrates all 109 Firebird tables so `validate_migration_fidelity.py` can verify 1:1 fidelity. Once accepted, `clean_db.py` can prune the 62 non-canonical legacy desktop, report, staging, and trigger-cache tables down to the lean 47-table canonical runtime schema (compact with `VACUUM` and `ANALYZE`):

```powershell
# Inspect non-canonical tables and row counts without modifying anything
py clean_db.py --dry-run

# Write a cleaned copy to a separate file
py clean_db.py --db ./TB6.sqlite --output ./TB6_clean.sqlite

# Clean in place (saves a rollback snapshot at TB6.sqlite.previous first)
py clean_db.py --db ./TB6.sqlite --in-place
```

## Migration Environment Variables

All variables are optional; defaults apply when omitted:

- `TBBACKUP`: Path to Firebird input file (`TB6DATENBANK.FDB` in repo root by default).
- `TB_FIREBIRD_HOST`: Firebird host (`localhost` default).
- `TB_FIREBIRD_USER`: Firebird user (`SYSDBA` default).
- `TB_FIREBIRD_PASS`: Firebird password (`masterkey` default).
- `TB_ISQL_PATH`: Explicit path to the Firebird 2.1 `isql` executable (resolved from `PATH` by default).
- `TB_REPORT_DIR`: Directory for migration fidelity validation reports (`validation_reports/` in repo root by default).
- `TB_GBAK_PATH`: Explicit Firebird 2.1 `gbak` executable for restoration (otherwise discovered on `PATH`).
- `ISC_PASSWORD`, then `ISQL_PASSWORD`: First nonempty SYSDBA password override for restoration only (`masterkey` fallback); these do not configure migration/validation.

### Shell Examples

#### PowerShell

```powershell
$env:TBBACKUP = "C:/data/TB6DATENBANK.FDB"
$env:TB_ISQL_PATH = "C:/Program Files/Firebird/Firebird_2_1/bin/isql.exe"
py migrate_to_sqlite.py
```

#### bash/zsh

```bash
export TBBACKUP="/data/TB6DATENBANK.FDB"
export TB_ISQL_PATH="/opt/firebird/bin/isql"
python migrate_to_sqlite.py
```

## Preflight Diagnostics, Compatibility and Fallback

Both migration and validation commands print preflight diagnostics before execution (resolved root path, `TBBACKUP`, Firebird DSN, `isql` path, and target database path) and exit early with actionable messages if a dependency is missing.

Compatibility notes:

- Firebird 2.1 client and server compatibility must match the source TB6 database format.
- Local Firebird access uses `host:path` DSN syntax; quote environment variables containing spaces.
- If `isql` is not on `PATH`, set `TB_ISQL_PATH` explicitly.
- There is no alternate non-Firebird extraction backend for `.FDB` files.

Fallback steps if migration fails:

1. Run `py validate_migration_fidelity.py --help` (Windows) or `python validate_migration_fidelity.py --help` (activated POSIX environment) and verify expected parameters.
2. Set `TB_ISQL_PATH` explicitly to a verified Firebird 2.1 `isql` binary.
3. Set `TBBACKUP` explicitly to a readable `TB6DATENBANK.FDB` file.
4. Re-run migration or validation and inspect preflight output and `validation_reports/latest.json`.

## Cross-Platform Migration Verification Checklist

To confirm equivalent migration behavior across Windows and a non-Windows platform:

1. Set `TBBACKUP` and `TB_ISQL_PATH` explicitly.
2. Run `py migrate_to_sqlite.py` on Windows or `python migrate_to_sqlite.py` in an activated POSIX environment and confirm promotion succeeds.
3. Run the matching `py`/`python validate_migration_fidelity.py` before cleanup and confirm `PASS`/`FAIL` matches for the same snapshot.
4. Compare `validation_reports/latest.json` summary fields (`status`, `checks_run`, `blocking_failures`).
