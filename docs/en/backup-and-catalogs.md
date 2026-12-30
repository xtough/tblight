# Backup, Restore and Catalog Packages

The **Database** tab gives you safe, one-click control over your entire SQLite logbook and lets you merge climbing area catalogs without touching your personal ascents.

![Database view showing active database status, backup controls, and catalog import](../assets/en/datenbank.png)

## Active Database Status

The top card shows the active SQLite filename, file size, last modified timestamp, table count, content summary (areas, summits, routes, ascents), active **Logbook owner** (with a direct setup link if unset), and whether an automatic `.previous` rollback snapshot is currently available.

## Creating an Online Backup

You can back up your logbook safely at any time, even while actively editing in the browser:

- **Download `.sqlite.zip` (recommended)**: Packages a consistent SQLite online backup together with a `manifest.json` file and a SHA-256 integrity checksum.
- **Download `.sqlite`**: Downloads a raw, ready-to-open SQLite file.

Both formats include your entire catalog plus all personal ascents, rope teams, persons, and day notes.

## Restoring a Full Database Backup

Full restore replaces the **entire** active database (catalog and all personal records) with a `.sqlite` or `.sqlite.zip` backup file:

1. Select your backup file under **Restore database**.
2. Review and confirm the explicit replacement dialog.
3. Tourenbuch light validates the checksum (for ZIP archives), SQLite integrity, foreign keys, and schema constraints before touching your active file.
4. Your outgoing database is automatically saved as `TB6.sqlite.previous` right beside `TB6.sqlite` before the restored file takes effect, and all views refresh immediately.

## Importing Climbing Catalog Packages

Catalog import is **additive** — it merges climbing regions, areas, summit groups, summits, routes, and multi-pitch metadata from a `.tblight.json` or `.tblight.zip` package while leaving your personal ascents, rope teams, persons, and local notes untouched.

1. Select a `.tblight.zip` or `.tblight.json` file under **Catalog Import**.
2. Choose a conflict mode for records that already exist locally:
   - **Fill missing (default)**: Adds new catalog items and fills only empty metadata fields on existing items.
   - **Add only**: Inserts only new catalog items and leaves existing items completely unchanged.
   - **Update metadata**: Adds new items and refreshes catalog metadata on matching items (while still preserving your personal ascents and local notes).
3. Click **Preview import** to run a read-only dry run and inspect per-entity added, updated, and skipped counts plus any warnings.
4. Click **Import catalog** to apply the merge in a single transaction after automatically saving a `.previous` rollback snapshot.

> **Attribution**: Curated Elbsandstein (*Sächsische Schweiz*) starter catalog packages include summit geolocations sourced from [db-sandsteinklettern.gipfelbuch.de](http://db-sandsteinklettern.gipfelbuch.de/) with attribution to **Jörg Brutscher** and `sandsteinklettern.de`.

## Optional Command-Line Subcommands (`tblight` / `tblight.cmd`)

Power users on Windows, macOS, and Linux can invoke maintenance and migration subcommands from the command line using the bundled runtime — no separate Python installation required (use `.\tblight.cmd` on Windows or `tblight` / `./tblight` on macOS and Linux):

```sh
# Start the server on a custom port without opening a browser
tblight serve --port 8001 --no-browser

# Create an online backup from the command line
tblight backup backup --output ./TB6-backup.sqlite.zip

# Inspect all available subcommands and options
tblight --help
tblight serve --help
tblight backup --help
tblight catalog --help
```
