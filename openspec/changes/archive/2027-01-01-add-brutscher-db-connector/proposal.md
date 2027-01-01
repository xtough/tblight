# Proposal

## Why

Issue `#46` calls for connecting Tourenbuch light to Jörg Brutscher's actively maintained Sandstein-Wegedatenbank (`http://db-sandsteinklettern.gipfelbuch.de/`), covering 183 regions, ~26,000 summits (~20,400 with GPS), and ~134,000 routes. Following operator guidance to use `download.php` instead of registering an `app=` JSON API identifier, adopting the static Format 2 dump (`daten/klefue.klf`) as a shared core eliminates per-sector PHP/MySQL load while serving both end-user region imports/refreshes and maintainer prepackaged `.tblight.zip` starter bundles.

## What Changes

- **Shared `klefue.klf` parser, mapper, and end-user CLI (`bdb_klf.py`, exposed as `tblight bdb`)**:
  - Politely download and cache `http://db-sandsteinklettern.gipfelbuch.de/daten/klefue.klf` via conditional HTTP GET (`ETag` / `If-Modified-Since`) or read a user-supplied local `.klf` file, guarding against single-region overwrites on `download.php` so a healthy multi-region cache is never silently replaced by a partial dump.
  - Stream-parse `$GEBIET`, `$TEILGEBIET`, `$GIPFEL`, and `$WEGE` (always skipping `$Kommentare` and `$BENUTZER`), decode CP1252/HTML entities/legacy Czech escapes, filter climbing objects (`TYP` in `{G, M, B, S, A, H, N}`), normalize `LAND` names against canonical seed rows, parse Saxon and UIAA/numeric grades (`grade`, `grade_ou`, `grade_rp`, `grade_jump`, raw `grade_original`), validate WGS84 coordinates, and populate `WEGE.KEY_BDB` (`WEGID`) alongside public first-ascent (`first_ascent_year`, `first_ascent_text`) and route-description (`description`) fields under `catalog_pkg.py`'s existing `format_version: 1` (`share`) schema with `sandsteinklettern.de` attribution.
  - Provide subcommands `fetch`, `list`, `export`, and `import` (reusing `catalog_pkg.py`'s `--dry-run`, conflict modes `add-only` / `fill-missing` / `update-metadata`, idempotent `KEY_BDB` matching, and automatic rolling `.previous` pre-import backup).
- **Maintainer starter-bundle pipeline upgrades (`starter_pkg.py`)**:
  - Support `klefue.klf` as the primary local-cached Brutscher DB source when enriching existing `TB6.sqlite` slices with GPS (keeping the existing `json*.php` sector fetcher as an optional secondary path for now).
  - Add direct-from-BDB starter bundle generation (`--from-bdb`) and release-readiness verification for any BDB region without requiring a legacy `TB6.sqlite` source database, preserving BDB's public first-ascent and route-description fields while still blocking personal tables, `PRIVAT = 'T'`, `NOTIZ`, `CRUX`, `TIPP`, guidebook ratings (`*_HEINI`/`*_KKF`), GUIDs, or invalid coordinates.
- **Launcher & shared release packaging (`tblight.py`, `scripts/build_release.py`, `.gitignore`)**:
  - Register `bdb` as a maintenance subcommand in `tblight` (inheriting resolved `TB_DB_PATH`), stage `bdb_klf.py` in all prebuilt Windows/Linux/macOS release archives, add its help to native smoke checks, and exclude local `.klf` caches from Git. Keep `scripts/build_windows_release.py` as the existing compatibility wrapper.
- **Out of scope for this change**: Web UI integration on `/datenbank` (tracked separately in `#88`) and retiring the existing `json*.php` sector fetcher in `starter_pkg.py` (deferred).

## Capabilities

### New Capabilities
- `brutscher-db-connector`: Offline-capable Brutscher DB (`klefue.klf` Format 2) fetcher with conditional caching and partial-dump protection, streaming TSV parser and Tourenbuch catalog mapper (including `KEY_BDB`, grades, coordinates, first-ascent facts, and route descriptions), and end-user CLI (`fetch`, `list`, `export`, `import`) wired into the `#44` additive catalog merge engine.

### Modified Capabilities
- `starter-catalog-packages`: Extend the maintainer bundle workflow to consume cached `klefue.klf` as its primary Brutscher DB source (alongside the existing optional `json*.php` sector cache) and to build and verify standalone `.tblight.zip` starter bundles directly from Brutscher DB without requiring a `TB6.sqlite` source database.
- `prebuilt-release-package`: Add `bdb` to the thin `tblight` maintenance subcommand dispatcher and bundle `bdb_klf.py` into the self-contained Windows release archive.

## Impact

- **New modules & tests**: `bdb_klf.py` (zero new runtime dependencies — Python stdlib + `catalog_pkg`), `test_bdb_klf.py` (offline fixture-based unit and end-to-end tests).
- **Updated modules & tests**: `starter_pkg.py`, `test_starter_pkg.py`, `tblight.py`, `test_tblight_cli.py`, `scripts/build_release.py`, `test_release_packaging.py`, `.gitignore`.
- **Database, backend & migration**: Zero SQLite schema changes, zero changes to `app.py` / `api_models.py` / `frontend/`, and zero coupling to the Firebird 2.1 migration pipeline. `catalog_pkg.py` (`format_version: 1`) remains backward-compatible and unchanged in wire format.
