# Migrating from Tourenbuch VI

If you are starting fresh, you can skip this page completely. Follow this guide only if you want to import an existing **Tourenbuch VI** (2012) backup into Tourenbuch light.

## Prerequisites

- **Firebird 2.1.7 Server Package** installed and running on your Windows machine:
  - Download **`Firebird-2.1.7.18553_0_x64.exe`** (*64-bit Classic & Superserver — Windows executable installer*) from [firebirdsql.org/en/firebird-2-1](https://firebirdsql.org/en/firebird-2-1/) (*Downloads -> Server Packages -> Discontinued Versions -> Firebird 2.1*).
  - **Why the full installer is required**: Migration uses three components included in that installer — the running **Firebird 2.1 Server** (default **Superserver** service on `localhost:3050`), **`gbak.exe`** (to restore `.fbk.zip`), and **`isql.exe`** (to export tables and verify fidelity). `gbak` alone is not enough, and the separate **Embedded ZIP** (`*_embed.zip`) does not include `gbak`, `isql`, or a server.
  - **Version requirement**: Tourenbuch VI databases use Firebird 2.1's on-disk format (ODS 11.1). Older versions (such as Firebird 1.5) and newer versions (Firebird 3, 4, or 5) are incompatible; only **Firebird 2.1 (2.1.7)** is tested and supported.
- Your Tourenbuch VI backup archive (typically named `TB Sicherung YYYYMMDD_HHMM.fbk.zip` or an extracted `TB6DATENBANK.FDB` file).
- The extracted Windows 11 Tourenbuch light release folder containing `tblight.cmd`.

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

```powershell
# 1. Restore the Firebird .fbk.zip backup into TB6DATENBANK.FDB
.\tblight.cmd restore-fdb "C:\Path\To\TB Sicherung 20260613_1207.fbk.zip"

# 2. Migrate Firebird -> SQLite (validates full fidelity before promotion)
.\tblight.cmd migrate --tbbackup .\TB6DATENBANK.FDB

# 3. Optional: prune legacy desktop-only tables down to the lean 47-table runtime schema
.\tblight.cmd clean --in-place
```

### What Happens During Migration

1. `restore-fdb` extracts the `.fbk` file from your ZIP archive and invokes Firebird 2.1 `gbak` with the proper character-set flags to produce `TB6DATENBANK.FDB`.
2. `migrate` exports all tables into a candidate SQLite file (`TB6.sqlite.candidate`) and runs a strict fidelity validation gate before promoting it to `TB6.sqlite`. If an existing `TB6.sqlite` was already present, it is preserved as `TB6.sqlite.previous`.
3. `clean --in-place` optionally removes the 62 legacy desktop/staging tables that Tourenbuch light does not use, compacts the database, and saves a `.previous` rollback copy first.

## Moving the Migrated Database to Your Active Location

- **Default upgrade-safe location**: Copy the resulting `TB6.sqlite` into `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` (or restore it directly on the **Database** tab after launching `tblight.cmd`).
- **Portable mode**: Leave `TB6.sqlite` directly next to `tblight.cmd` — Tourenbuch light automatically picks it up on launch.

Once your migrated `TB6.sqlite` is in place, you can stop or uninstall Firebird 2.1 — it is never needed to run Tourenbuch light day to day.

## Technical Migration Reference

For source-checkout migration commands, Firebird environment variables (`TBBACKUP`, `TB_FIREBIRD_*`, `TB_ISQL_PATH`), fidelity-gate details, and cross-platform migration verification, see [MIGRATION.md on GitHub](https://github.com/xtough/tblight/blob/main/MIGRATION.md).
