# Installation and Safe Upgrades

On Windows 11, **Tourenbuch light** ships as a self-contained ZIP archive. You do **not** need to install Python, Node.js, or any database server.

## Install on Windows 11

1. Open [GitHub Releases](https://github.com/xtough/tblight/releases) and download the latest `tblight-vX.Y.Z-win64.zip` archive (and optionally its matching `.sha256` checksum file).
2. Extract the archive to any folder you like, for example `C:\Tools\tblight\`.
3. Double-click **`tblight.cmd`** inside the extracted folder.

### Windows SmartScreen Prompt on First Launch

Because the archive is downloaded from the internet, Windows attaches a Mark of the Web and may display a one-time **Windows Defender SmartScreen** prompt when you launch `tblight.cmd`:

1. Click **More info**.
2. Click **Run anyway**.

The bundled Python runtime (`runtime\python.exe`) is the official Windows embeddable package signed by the Python Software Foundation.

### What Happens Automatically on Startup

- On your very first launch, `tblight.cmd` creates a fresh, empty SQLite database automatically.
- It starts the local web server on `http://127.0.0.1:8000` (bound strictly to your own computer, so Windows Firewall does not prompt for network access).
- Once ready, your default web browser opens automatically.

### Stopping and Re-Opening the App

- **Keep the console window open** while using Tourenbuch light.
- To stop the application cleanly, close the console window or press `Ctrl+C`.
- If you double-click `tblight.cmd` while Tourenbuch light is already running, it detects the running server and simply opens a new browser tab.

## Where Your Logbook Is Stored

The release archive never contains a pre-created `TB6.sqlite` file, so extracting a newer version can never overwrite your climbing history.

Tourenbuch light resolves your database location in this order:

1. **Explicit override**: A `--db <path>` command-line flag or the `TB_DB_PATH` environment variable (fails immediately if that file does not exist, preventing accidental empty files from typos).
2. **Portable mode**: If a `TB6.sqlite` file sits directly next to `tblight.cmd`, that file is used. This is convenient for USB drives or self-contained folders.
3. **Default upgrade-safe location**:

   ```text
   %LOCALAPPDATA%\TourenbuchLight\TB6.sqlite
   ```

   This folder stays outside OneDrive-synced `Documents\` folders and is reused automatically across upgrades.

## Upgrading to a Newer Release

If you use the default `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` location:

1. Create a quick backup on the **Database** tab first (recommended before any upgrade).
2. Stop the running `tblight.cmd` window.
3. Download and extract the new `tblight-vX.Y.Z-win64.zip` into a new folder (or replace the old folder).
4. Double-click `tblight.cmd` — your existing logbook opens immediately.

If you use **portable mode**, copy your `TB6.sqlite` file next to the new `tblight.cmd` before launching.

## Next Steps

Continue to [Getting Started](./getting-started.md) to set yourself as the logbook owner and optionally import a starter climbing catalog.
