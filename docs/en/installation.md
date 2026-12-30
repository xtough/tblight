# Installation and Safe Upgrades

**Tourenbuch light** ships as self-contained desktop packages for **Windows 11**, **macOS** (Apple Silicon & Intel), and **Linux** (`x86_64`). You do **not** need to install Python, Node.js, or any database server.

## Install on Windows 11

1. Open [GitHub Releases](https://github.com/xtough/tblight/releases) and download the latest `tblight-vX.Y.Z-win64.zip` archive (and optionally its matching `.sha256` checksum file).
2. Extract the archive to any folder you like, for example `C:\Tools\tblight\`.
3. Double-click **`tblight.cmd`** inside the extracted folder.

### Windows SmartScreen Prompt on First Launch

Because the archive is downloaded from the internet, Windows attaches a Mark of the Web and may display a one-time **Windows Defender SmartScreen** prompt when you launch `tblight.cmd`:

1. Click **More info**.
2. Click **Run anyway**.

The bundled Python runtime (`runtime\python.exe`) is the official Windows embeddable package signed by the Python Software Foundation.

## Install on macOS (Apple Silicon & Intel)

The recommended way on macOS is the one-line installer, which downloads and SHA-256-verifies the matching release archive via `curl` (avoiding browser quarantine prompts) and creates a clickable launcher in your `Applications` folder:

1. Open **Terminal** and run:

   ```sh
   curl -fsSL https://github.com/xtough/tblight/releases/latest/download/install.sh | sh
   ```

2. Launch Tourenbuch light either by:
   - Double-clicking **`~/Applications/Tourenbuch light.command`** in Finder, or
   - Running **`tblight`** in Terminal (if `~/.local/bin` is on your `PATH`, or `~/.local/bin/tblight`).

### Manual Archive Download on macOS

If you prefer downloading `tblight-vX.Y.Z-macos-arm64.tar.gz` (Apple Silicon) or `tblight-vX.Y.Z-macos-x64.tar.gz` (Intel) manually in a web browser, macOS attaches a `com.apple.quarantine` attribute to the extracted binaries. Clear it once before running `./tblight`:

```sh
xattr -dr com.apple.quarantine ./tblight-vX.Y.Z-macos-arm64
cd tblight-vX.Y.Z-macos-arm64
./tblight
```

## Install on Linux (`x86_64`)

Prebuilt Linux archives target standard `glibc`-based desktop distributions (Ubuntu, Debian, Fedora, Arch, openSUSE).

1. Run the one-line installer in a terminal:

   ```sh
   curl -fsSL https://github.com/xtough/tblight/releases/latest/download/install.sh | sh
   ```

2. Start Tourenbuch light by running **`tblight`** (or `~/.local/bin/tblight`).

You can also download `tblight-vX.Y.Z-linux-x64.tar.gz` directly from [GitHub Releases](https://github.com/xtough/tblight/releases), extract it with `tar -xzf tblight-vX.Y.Z-linux-x64.tar.gz`, and run `./tblight` inside the extracted folder.

## What Happens Automatically on Startup

- On your very first launch, Tourenbuch light creates a fresh, empty SQLite database automatically.
- It starts the local web server on `http://127.0.0.1:8000` (bound strictly to your own computer, avoiding firewall prompts).
- Once ready, your default web browser opens automatically.

### Stopping and Re-Opening the App

- **Keep the console / Terminal window open** while using Tourenbuch light.
- To stop the application cleanly, close the window or press `Ctrl+C`.
- If you launch Tourenbuch light again while it is already running, it detects the running server and simply opens a new browser tab.

## Where Your Logbook Is Stored

Release archives never contain a pre-created `TB6.sqlite` file, so installing or extracting a newer version can never overwrite your climbing history.

Tourenbuch light resolves your database location in this order:

1. **Explicit override**: A `--db <path>` command-line flag or the `TB_DB_PATH` environment variable (fails immediately if that file does not exist, preventing accidental empty files from typos).
2. **Portable mode**: If a `TB6.sqlite` file sits directly next to `tblight.cmd` (Windows) or `tblight` (macOS/Linux), that file is used. This is convenient for USB drives or self-contained folders.
3. **Default upgrade-safe location**:

   | Operating System | Default Database Path |
   | --- | --- |
   | **Windows 11** | `%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` (outside OneDrive-synced `Documents\`) |
   | **macOS** | `~/Library/Application Support/TourenbuchLight/TB6.sqlite` |
   | **Linux** | `~/.local/share/tourenbuch-light/TB6.sqlite` (or `$XDG_DATA_HOME/tourenbuch-light/TB6.sqlite`) |

## Upgrading to a Newer Release

Create a quick backup on the **Database** tab first (recommended before any upgrade), stop the running server window, and then:

- **Windows 11**: Download and extract the new `tblight-vX.Y.Z-win64.zip` into a new folder (or replace the old folder) and double-click `tblight.cmd`. In **portable mode**, copy your `TB6.sqlite` next to the new `tblight.cmd` first.
- **macOS & Linux**: Re-run the installer command:

  ```sh
  curl -fsSL https://github.com/xtough/tblight/releases/latest/download/install.sh | sh
  ```

  The installer verifies the new SHA-256 checksum, replaces the application folder cleanly (preserving any portable `TB6.sqlite` if present), and automatically reuses your existing logbook.

## Next Steps

Continue to [Getting Started](./getting-started.md) to set yourself as the logbook owner and optionally import a starter climbing catalog.
