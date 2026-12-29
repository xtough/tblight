# Migrating from Tourenbuch VI

If you are starting fresh, you can skip this page completely. Follow this guide only if you want to import an existing **Tourenbuch VI** (2012) backup into Tourenbuch light.

## Prerequisites

- **Firebird 2.1** installed on your Windows machine (`gbak` and `isql` command-line tools).
  - **Important**: Tourenbuch VI databases require **Firebird 2.1** specifically. Newer Firebird versions (3, 4, or 5) use incompatible database formats and cannot read Tourenbuch VI backups.
- Your Tourenbuch VI backup archive (typically named `TB Sicherung YYYYMMDD_HHMM.fbk.zip` or an extracted `TB6DATENBANK.FDB` file).
- The extracted Windows 11 Tourenbuch light release folder containing `tblight.cmd`.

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

Once your migrated `TB6.sqlite` is in place, you no longer need Firebird 2.1 to run Tourenbuch light day to day.

## Technical Migration Reference

For source-checkout migration commands, Firebird environment variables (`TBBACKUP`, `TB_FIREBIRD_*`, `TB_ISQL_PATH`), fidelity-gate details, and cross-platform migration verification, see [MIGRATION.md on GitHub](https://github.com/xtough/tblight/blob/main/MIGRATION.md).
