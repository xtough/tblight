# Migrating from Tourenbuch VI

If you are starting fresh, you can skip this page completely. Follow this guide only if you want to import an existing **Tourenbuch VI** (2012) backup into Tourenbuch light.

## Prerequisites

- **Firebird 2.1.7 Server Package** installed and running on your Windows machine:
  - Download **`Firebird-2.1.7.18553_0_x64.exe`** (*64-bit Classic & Superserver — Windows executable installer*) from [firebirdsql.org/en/firebird-2-1](https://firebirdsql.org/en/firebird-2-1/) (*Downloads -> Server Packages -> Discontinued Versions -> Firebird 2.1*).
  - **Why the full installer is required**: Migration uses three components included in that installer — the running **Firebird 2.1 Server** (default **Superserver** service on `localhost:3050`), **`gbak.exe`** (to restore `.fbk.zip`), and **`isql.exe`** (to export tables and verify fidelity). `gbak` alone is not enough, and the separate **Embedded ZIP** (`*_embed.zip`) does not include `gbak`, `isql`, or a server.
  - **Tested migration path**: Firebird **2.1.7 on Windows**. See the compatibility notes below for historical versions and untested platforms.
- Your Tourenbuch VI backup archive (typically named `TB Sicherung YYYYMMDD_HHMM.fbk.zip` or an extracted `TB6DATENBANK.FDB` file).
- A [Tourenbuch light release package](./installation.md): `tblight.cmd` on Windows or `tblight` on macOS/Linux.

### Compatibility and Untested Platforms

- **macOS/Linux**: Firebird 2.1 server and tools might also work, but migration on these platforms has **never been tested**. Contributions and confirmations are welcome! Normal Tourenbuch light app support on these platforms does not certify Firebird migration. Obtain a compatible Firebird 2.1 package from the same download page; historical binaries may not run on your modern OS or architecture (especially Apple Silicon). Do not substitute a newer Firebird server just because it installs more easily.
- **Original Firebird 1.5 backend**: Tourenbuch VI was built on **Firebird Embedded 1.5**, according to its author's [technical foundations](http://www.gipfelbuch.de/tourenbuch/) section. Restoring an original backup with Firebird 1.5 might be possible, but has never been tested here. This is **not** compatibility with the complete current migration: our exporter and validator use `TRIM()` (introduced in Firebird 2.0), and Firebird 1.5 cannot open a database restored in Firebird 2.1's ODS 11.1 format. Use Firebird 2.1.7 for the documented workflow.
- **Firebird 3, 4, and 5**: These cannot open the ODS 11.x input used by this migration. They are not supported replacements for Firebird 2.1.

## Firebird Credentials

On an unchanged Firebird installation, restoration and migration default to **user `SYSDBA`, password `masterkey`** without a password prompt. If an older Tourenbuch light release asks for the SYSDBA password, enter `masterkey` unless you changed it during Firebird installation. Do not reset a secured server to this default.

For a changed password, configure **both stages** before running the commands below. Restoration uses the first nonempty value of `ISC_PASSWORD`, then `ISQL_PASSWORD`; migration and validation use `TB_FIREBIRD_PASS`. Replace the placeholder with your installation's password (commands containing passwords can remain in shell history):

```powershell
# PowerShell
$env:ISC_PASSWORD = "YOUR_SYSDBA_PASSWORD"
$env:TB_FIREBIRD_PASS = $env:ISC_PASSWORD
```

```sh
# macOS/Linux: bash or zsh
export ISC_PASSWORD='YOUR_SYSDBA_PASSWORD'
export TB_FIREBIRD_PASS="$ISC_PASSWORD"
```

Unset these variables or close the terminal after migration. If authentication fails, the command reports Firebird's error and exits; it does not retry or ask for another password.

## Step-by-Step Migration with `tblight.cmd`

Open PowerShell or Command Prompt inside your Tourenbuch light folder and run:

Ensure Firebird's `bin` directory is on `PATH`. In PowerShell you can instead set explicit executable paths if tool discovery fails:

```powershell
$env:TB_GBAK_PATH = "C:/Program Files/Firebird/Firebird_2_1/bin/gbak.exe"
$env:TB_ISQL_PATH = "C:/Program Files/Firebird/Firebird_2_1/bin/isql.exe"
```

Stop any running Tourenbuch light instance first. Keep your original backup safe. If you already have `TB6DATENBANK.FDB`, skip restoration and pass its path to migration.

```powershell
# 1. Restore the Firebird .fbk.zip backup into TB6DATENBANK.FDB
.\tblight.cmd restore-fdb "C:\Path\To\TB Sicherung 20260613_1207.fbk.zip"

# 2. Migrate Firebird -> SQLite (validates full fidelity before promotion)
.\tblight.cmd migrate --tbbackup .\TB6DATENBANK.FDB

# 3. Optional: prune legacy desktop-only tables down to the lean 47-table runtime schema
.\tblight.cmd clean --in-place
```

## Step-by-Step Migration on macOS/Linux (Untested)

These steps are conditional on a working Firebird 2.1 installation; **Firebird migration on POSIX has never been tested**.

1. [Install Tourenbuch light](./installation.md), then install a compatible **Firebird 2.1 full server package** including `gbak` and Firebird `isql`. Start the server using that package's instructions and confirm it listens on `localhost:3050`. The embedded package alone is not enough.
2. Open Terminal and enter your extracted Tourenbuch light folder. Choose a location the Firebird service account can traverse and where it can create/read/write `TB6DATENBANK.FDB`; a private home directory may prevent this. Arrange narrowly scoped access with your administrator rather than running Tourenbuch light as root or opening all home-directory permissions. Stop any running Tourenbuch light instance and keep the original backup safe.
3. Find the **Firebird 2.1** executables and set their paths if needed. The paths below are examples; replace them with your actual installation paths. An unrelated ODBC program also called `isql` is not suitable:

   ```sh
   cd "/path/to/extracted/tblight-folder"
   export TB_GBAK_PATH='/opt/firebird/bin/gbak'
   export TB_ISQL_PATH='/opt/firebird/bin/isql'
   "$TB_GBAK_PATH" -z
   "$TB_ISQL_PATH" -z
   ```

   Check that the reported version is Firebird 2.1; if `isql` enters its SQL prompt, type `QUIT;`. Apply the custom-password variables above only if needed.
4. Restore your archive (skip this if you already have a restored `.FDB`):

   ```sh
   ./tblight restore-fdb "/path/to/TB Sicherung 20260613_1207.fbk.zip"
   ```

5. Migrate the restored database. Full fidelity is checked automatically before acceptance:

   ```sh
   ./tblight migrate --tbbackup "$PWD/TB6DATENBANK.FDB"
   ```

6. Only after successful migration, optionally remove legacy tables and start the app:

   ```sh
   ./tblight clean --in-place
   ./tblight
   ```

If installed using the one-line installer, you can use `tblight` (or `~/.local/bin/tblight`) instead of `./tblight` from a Firebird-accessible working directory. If you want to re-run `validate`, do so **before** cleanup: the full fidelity check expects the legacy tables too.

## What Happens During Migration

1. `restore-fdb` extracts the `.fbk` file from your ZIP archive, patches legacy character-set metadata in the temporary backup, and invokes Firebird 2.1 `gbak` to produce `TB6DATENBANK.FDB` in the current working directory.
2. `migrate` exports all tables into a candidate SQLite file (`TB6.sqlite.candidate`) and runs a strict fidelity validation gate before promoting it to `TB6.sqlite`. If an existing `TB6.sqlite` was already present, it is preserved as `TB6.sqlite.previous`.
3. `clean --in-place` optionally removes the 62 legacy desktop/staging tables that Tourenbuch light does not use, compacts the database, and saves a `.previous` rollback copy first.

## Where the Migrated Database Is Written

Packaged `migrate` writes **directly to the resolved active database location**. You normally do not need to copy a database from the release folder afterward. Defaults are:

| Platform | Upgrade-safe database location |
| --- | --- |
| Windows | `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` |
| macOS | `~/Library/Application Support/TourenbuchLight/TB6.sqlite` |
| Linux | `~/.local/share/tourenbuch-light/TB6.sqlite` (or `$XDG_DATA_HOME/tourenbuch-light/TB6.sqlite`) |

- **Portable mode**: If `TB6.sqlite` already exists beside `tblight.cmd` or `tblight`, that file takes precedence over the default user-data location.
- **Explicit location**: Set `TB_DB_PATH` to an absolute path before migration, cleanup, and launch to use the same chosen destination throughout. The technical migration script also provides `--accepted-db`/`--candidate-db`; those flags alone do not configure subsequent cleanup or app launch.
- **Moving to another computer/location**: Copy the accepted `TB6.sqlite` to that machine's active location while the app is stopped, or restore it on the **Database** tab. Keep rollback copies safe.

Once your migrated `TB6.sqlite` is in place, you can stop or uninstall Firebird 2.1 — it is never needed to run Tourenbuch light day to day.

## Technical Migration Reference

For source-checkout migration commands, Firebird environment variables (`TBBACKUP`, `TB_FIREBIRD_*`, `TB_ISQL_PATH`), fidelity-gate details, and cross-platform migration verification, see [MIGRATION.md on GitHub](https://github.com/xtough/tblight/blob/main/MIGRATION.md).
