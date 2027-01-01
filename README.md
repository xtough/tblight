# Tourenbuch light

[![CI](https://github.com/xtough/tblight/actions/workflows/ci.yml/badge.svg)](https://github.com/xtough/tblight/actions/workflows/ci.yml)
[![CodeQL Advanced](https://github.com/xtough/tblight/actions/workflows/codeql.yml/badge.svg)](https://github.com/xtough/tblight/actions/workflows/codeql.yml)
[![Docs](https://github.com/xtough/tblight/actions/workflows/docs.yml/badge.svg)](https://github.com/xtough/tblight/actions/workflows/docs.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/xtough/tblight/badges/coverage.json)](https://github.com/xtough/tblight/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/xtough/tblight)](https://github.com/xtough/tblight/releases/latest)
[![License: BSD-3-Clause](https://img.shields.io/badge/License-BSD_3--Clause-blue.svg)](LICENSE)

![Tourenbuch light banner](docs/assets/tourenbuch-light-social-preview-v2.jpg)

**Tourenbuch light** is a lightweight, offline-ready web climbing logbook backed by a single SQLite file (`TB6.sqlite`). Start a fresh climbing logbook right away — optionally importing curated area catalogs such as *Sächsische Schweiz* — or bring decades of existing *Tourenbuch VI* (2012) records along via the optional migration workflow.

## User Documentation

Read the bilingual end-user manual on GitHub Pages (or browse the Markdown sources directly under `docs/`):

- **English Manual**: [https://xtough.github.io/tblight/](https://xtough.github.io/tblight/) ([source](docs/en/index.md))
- **Deutsches Handbuch**: [https://xtough.github.io/tblight/de/](https://xtough.github.io/tblight/de/) ([Quelle](docs/de/index.md))

## Quick Start (Prebuilt Releases — Windows, macOS & Linux)

End users do **not** need Python, Node.js, or Firebird:

- **Windows 11**: Download `tblight-vX.Y.Z-win64.zip` from [GitHub Releases](https://github.com/xtough/tblight/releases), extract it to any folder, and double-click **`tblight.cmd`** (on the one-time Windows SmartScreen prompt, choose **More info -> Run anyway**).
- **macOS (Apple Silicon & Intel) & Linux (`x86_64`)**: Run the one-line installer in Terminal (downloads and SHA-256-verifies the prebuilt `.tar.gz` via `curl` without macOS browser quarantine):

  ```sh
  curl -fsSL https://github.com/xtough/tblight/releases/latest/download/install.sh | sh
  ```

  Then double-click **`~/Applications/Tourenbuch light.command`** in Finder on macOS, or run **`tblight`** in Terminal on macOS and Linux.

On first launch, Tourenbuch light initializes an upgrade-safe SQLite database in your OS user-data directory (`%LOCALAPPDATA%\TourenbuchLight\TB6.sqlite` on Windows, `~/Library/Application Support/TourenbuchLight/TB6.sqlite` on macOS, `~/.local/share/tourenbuch-light/TB6.sqlite` on Linux), starts the local server on `http://127.0.0.1:8000`, and opens your browser. Open **Persons** (`/personen`) to create yourself with **Set as logbook owner** checked, and optionally import a `.tblight.zip` starter catalog package on the **Database** (`/datenbank`) tab.

See the full [Installation & Safe Upgrades guide](docs/en/installation.md) and [Getting Started guide](docs/en/getting-started.md) for details.

![Tourenbuch light — Statistics view](docs/assets/tblight-statistics.png)

## Documentation Map

| Audience | Document | Contents |
| --- | --- | --- |
| End users (English) | [User Documentation (EN)](docs/en/index.md) | Windows, macOS & Linux install, first-run owner setup, UI guide, backups, starter catalogs, TB6 migration |
| End users (Deutsch) | [Benutzerhandbuch (DE)](docs/de/index.md) | Installation (Windows, macOS, Linux), Erste Schritte, Handbuch, Sicherung, Katalogpakete, TB6-Umstieg |
| Contributors | [SETUP.md](SETUP.md) | Source-checkout setup (Python 3.11+, Node.js 24 LTS+), obtaining `TB6.sqlite`, running `app.py` |
| Developers | [DEVELOPMENT.md](DEVELOPMENT.md) | `TB_DB_PATH` testing, `pytest`/`vitest`, OpenAPI codegen, docs linting, local release builds |
| TB6 migration (technical) | [MIGRATION.md](MIGRATION.md) | Optional Firebird 2.1 source migration (`fdb_restore.py`, `migrate_to_sqlite.py`, `clean_db.py`) and schema diagram export (`--er-diagram`) |
| TB6 internals & fidelity | [MIGRATION_FIDELITY.md](MIGRATION_FIDELITY.md), [FIREBIRD_INTERNALS.md](FIREBIRD_INTERNALS.md) | Fidelity gate check classification and reverse-engineered TB6 Firebird schema |
| Project governance | [CONTRIBUTING.md](CONTRIBUTING.md), [CHANGELOG.md](CHANGELOG.md), [SECURITY.md](SECURITY.md) | Contribution workflow, SemVer release notes, and security reporting |

Interactive REST API documentation is available at `http://localhost:8000/docs` whenever the local server is running. Summit map queries (`GET /api/gipfel/map`) return filtered geocoded summits with live climbing status and unpositioned-summit coverage, and summit writes (`POST` / `PUT /api/gipfel`) enforce finite WGS84 coordinate bounds (`-90 <= GPS_B <= 90`, `-180 <= GPS_L <= 180`).

## Acknowledgements and Important Notice

- **Iven Eissner**: Heartfelt thanks to Iven Eissner (<http://www.gipfelbuch.de/tourenbuch/>) for creating and maintaining the original *Tourenbuch* applications, which I have used for more than 25 years. This project is an independent open-source reconstruction effort, not affiliated with but endorsed by Iven Eissner.
- **Jörg Brutscher & sandsteinklettern.de**: Summit geolocations in the curated Elbsandstein (*Sächsische Schweiz*) starter catalog package are sourced from <http://db-sandsteinklettern.gipfelbuch.de/> with attribution to Jörg Brutscher.

## License

Licensed under the [BSD 3-Clause License](LICENSE).
