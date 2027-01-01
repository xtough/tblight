# Design

## Context

See `proposal.md` for motivation and capability scope, and `specs/*/spec.md` for observable behavioral contracts.

Relevant existing architecture in **Tourenbuch light**:
- **`catalog_pkg.py` (`#44`)** already implements the `format_version: 1` hierarchical `.tblight.json` / `.tblight.zip` package schema, fail-closed `public` and `share` allowlist validation, exact matching via `WEGE.KEY_BDB` (with case-insensitive name fallback), conflict modes (`add-only`, `fill-missing`, `update-metadata`), transactional `PRAGMA foreign_key_check`, and automatic rolling `<db>.previous` pre-import snapshots.
- **`starter_pkg.py` (`#45` / `#65`)** currently fetches Brutscher DB summit coordinates sector-by-sector (`jsongebiet.php`, `jsonteilgebiet.php`, `jsongipfel.php`), exports `TB6.sqlite` slices under the `public` profile, enriches `gps_lat`/`gps_lon`, emits per-area coverage reports, and runs a fresh-`init_db.py` release verification gate.
- **`tblight.py` & `scripts/build_release.py`** dispatch maintenance subcommands via isolated subprocesses with resolved `TB_DB_PATH` and stage an explicit allowlist (`APP_PYTHON_FILES`) into Windows/Linux/macOS release archives. `scripts/build_windows_release.py` is a compatibility wrapper; current tests live in `test_tblight_cli.py` and `test_release_packaging.py`.
- **Live Brutscher DB verification (2026-12-29)**: Operator Jörg Brutscher advised using `http://db-sandsteinklettern.gipfelbuch.de/download.php` with no `app=tblight` JSON registration. `daten/klefue.klf` (Format 2, `29.2 MB` static nginx file rebuilt at `00:00:05`) contains `$GEBIET:` (`183` regions), `$TEILGEBIET:` (`958` sectors), `$GIPFEL:` (`26,018` objects; `25,593` climbing; `20,427` with GPS), and `$WEGE:` (`134,214` routes with `WEGID`), followed by `$Kommentare:` (`28,601`) and `$BENUTZER:` (`1,331`).
- **Decoupling & fidelity-gate constraints**: Zero deviation — `bdb_klf.py` and `starter_pkg.py` interact with `TB6.sqlite` solely through `catalog_pkg.py` (and `init_db.py` for verification), never touching `app.py` or the Firebird 2.1 migration pipeline.

## Goals / Non-Goals

**Goals:**
- Provide one clean, zero-extra-dependency Python stdlib module (`bdb_klf.py`) that fetches/caches `klefue.klf`, stream-parses Format 2 TSV sections, maps any selected region(s) or sector(s) into validated `format_version: 1` catalog packages, and serves as the `tblight bdb` end-user CLI.
- Reuse `bdb_klf.py` inside `starter_pkg.py` for both (1) `TB6.sqlite` coordinate enrichment from `klefue.klf` (keeping the existing `json*.php` loader as an optional secondary path) and (2) direct-from-BDB `.tblight.zip` starter bundle generation and verification.
- Keep `catalog_pkg.py`'s wire format (`format_version: 1`) and `public`-profile copyright protections for legacy `TB6.sqlite` exports completely untouched.

**Non-Goals:**
- Web UI endpoints or `/datenbank` frontend integration (tracked separately in `#88`).
- Supporting `daten/gipfel.csv` as a data source.
- Retiring `starter_pkg.py`'s existing `json*.php` sector fetcher in this change (optional future cleanup once `klefue.klf` is proven in practice).
- Importing `$Kommentare:` or `$BENUTZER:`, or mapping sparse averaged community `QUALITAET`/`SICHERUNG` floats.

## Decisions

### 1. Primary source: static `daten/klefue.klf` (Format 2) over `gipfel.csv` and `json*.php`
- **Choice**: Use `http://db-sandsteinklettern.gipfelbuch.de/daten/klefue.klf` as the primary Brutscher DB source across `bdb_klf.py` and `starter_pkg.py`, while retaining `starter_pkg.py`'s existing `json*.php` sector fetcher as an explicit optional fallback (`--source-mode json`).
- **Rationale**: `klefue.klf` is served as a single static nginx file (zero PHP/MySQL server load, zero `app=` registration requirement), covers all 183 regions with both summits/GPS and routes (`WEGID` -> `KEY_BDB`), and was explicitly designed for Tourenbuch (`filespec.htm`).
- **Alternatives considered**:
  - `daten/gipfel.csv`: Rejected because `download.php` overwrites it in place for whichever single region was last submitted (live check showed Sächsische Schweiz only), it has no routes, drops `GIPFELID`/`SEKTORID`/`TYP`/`STATUS`/`GIPFELNAME_CZ`/`GIPFELNR`, and mixes non-climbing POIs (`Parkplatz`, huts, inns) under the same `Symbol# = 8246`.
  - `json*.php` exclusively: Rejected because Jörg Brutscher ruled out `app=tblight` registration and advised using `download.php`.
  - `daten/klefue.kf3` (Format 3, `38.9 MB`): Rejected because it is larger, less maintained per `filespec.htm`, and omits stable numeric `GIPFELID` / `WEGID` keys needed for `WEGE.KEY_BDB`.

### 2. Conditional HTTP caching & partial-dump protection
- **Choice**: Store `klefue.klf` alongside a small JSON sidecar (`klefue.klf.meta.json` holding `etag`, `last_modified`, `fetched_at`, `size_bytes`, `region_count`). On `fetch`, send `If-None-Match` / `If-Modified-Since` when the cache exists and handle `304 Not Modified` without downloading payload bytes. Stream downloads to a temporary file, inspect its `$GEBIET:` count before promoting atomically, and refuse to overwrite an existing multi-region cache (`region_count > 1`) with a `<= 1`-region dump unless `--allow-partial` is passed.
- **Rationale**: Because `download.php` exposes a public form where a user can regenerate `klefue.klf` for a single `gebid`, validating region count before atomic replacement prevents accidentally clobbering a healthy full cache.
- **Cache path defaults**:
  - `bdb_klf.py` (`tblight bdb`): defaults to `<os_user_data_dir>/bdb_cache/klefue.klf` in packaged mode (`TB_PACKAGED=1`) or `<repo>/bdb_cache/klefue.klf` in source checkouts, overridable via `--cache-dir`, `--klf <path>`, or `TB_BDB_CACHE_DIR`.
  - `starter_pkg.py`: defaults to `starter_build/cache/bdb/klefue.klf` (or `--klf <path>`).
  - Add `bdb_cache/` and `*.klf` to `.gitignore`.

### 3. Single-pass streaming parser stopping at `$Kommentare:`
- **Choice**: Parse `klefue.klf` line-by-line in a single pass over `$GEBIET:`, `$TEILGEBIET:`, `$GIPFEL:`, and `$WEGE:`, stopping immediately as soon as `$Kommentare:` (or `$BENUTZER:`) is encountered. Decode lines as `cp1252` (with `errors="replace"`), reuse `decode_bdb_text` rules (HTML numeric entities `&#NNN;`/`&#xHHH;`, legacy Czech escapes `\u008a`/`\u008e`/`\u009a`/`\u009e`, underscores -> spaces), and validate column counts per section so malformed rows (such as the single live shifted-tab row in `$GIPFEL:`) emit a structured warning and are skipped cleanly.
- **Rationale**: Stopping before `$Kommentare:` skips ~10+ MB of comment text and user tables completely, keeping parse time under ~1 second for the entire 134k-route file and guaranteeing comment/user data never enters memory.
- **Alternatives considered**: Loading the whole file into memory and splitting all sections — unnecessary RAM overhead and risks touching user/comment tables.

### 4. Preserving public first-ascent & route descriptions without weakening `public` TB6 exports
- **Choice**: Emit Brutscher DB packages from `bdb_klf.py` (and `starter_pkg.py build --from-bdb`) using `catalog_pkg.py`'s existing `profile: "share"` (`format_version: 1`) containing `first_ascent_year` (`EBEG`), `first_ascent_text` (`EB_TEXT`), and `description` (`BESCHREIBUNG`) from `klefue.klf` — while explicitly leaving `notes`, `crux`, `tip`, `$Kommentare`, `$BENUTZER`, and personal tables omitted/null. Keep `catalog_pkg.py`'s `public` profile allowlist unchanged so `catalog_pkg.py export --profile public` on a legacy `TB6.sqlite` continues to strip potentially copyrighted printed-guidebook text.
- **Rationale**: Per `adrhinw.htm`, Brutscher DB contributors warrant that route descriptions and first-ascent records are free of third-party copyright and intended for free non-commercial Tourenbuch use with attribution. Reusing `catalog_pkg.py`'s `share` profile requires zero changes to `catalog_pkg.py`'s `format_version: 1` contract and preserves full backward compatibility for existing `TB6.sqlite` exports.
- **Alternatives considered**: Moving `description` and `first_ascent_text` into `catalog_pkg.py`'s `public` profile — rejected because `catalog_pkg.py export --profile public` on personal legacy TB6 databases would then export potentially copyrighted commercial guidebook prose from `WEGE.BESCHREIBUNG`.

### 5. Deterministic field & grade mapping rules
- **Country (`LAND`)**: Normalize BDB country strings against canonical seeded `LAND` entries (including explicit aliases `Slowakei -> (SK, Slowakische Republik)`, `Großbritannien -> (GB, Grossbritannien (UK))`, plus exact case-insensitive lookup against `seed_reference.sql` names; fallback for unseeded countries like `Russland` -> `(RUS, Russland)` so `catalog_pkg` auto-creates cleanly).
- **Hierarchy & ordering**:
  - `$GEBIET` -> `REGIONEN` (`name = GEBIET`), `$TEILGEBIET` -> `GEBIETE` (`name = SEKTORNAME_D`, `name2 = SEKTORNAME_CZ`, ordered by `SEKTORNR` then `SEKTORID`).
  - `$GIPFEL` -> `GIPFEL` (filtered to `TYP in {G, M, B, S, A, H, N}` mapped 1:1 to `GIPFELTYPEN`; `name = GIPFELNAME_D or GIPFELNAME_CZ`, `name2 = GIPFELNAME_CZ` when distinct; `STATUS`: `'' -> 'keine'`, `'Z' -> 'zeitweilig'`, `'T' -> 'teilweise'`, `'X'/'E' -> 'Sperrung'`; ordered by `GIPFELNR` then `GIPFELID`).
  - Coordinates: `LAT -> gps_lat`, `LONG -> gps_lon`; `0`, `(0, 0)`, empty, or non-numeric -> `null`; non-finite or out of `[-90, 90] / [-180, 180]` (or outside configured regional bbox in `starter_pkg.py`) -> `null` + warning/rejected entry.
- **Routes (`$WEGE` -> `WEGE`)**:
  - `key_bdb = WEGID` (integer), `name = WEGNAME_D or WEGNAME_CZ` (skip + warn if both empty), `name2 = WEGNAME_CZ` when distinct, `type = 'Kletterweg'`, `status = 'Sperrung'` when `WEGSTATUS in {'3', '5'}` else `'keine'`, ordered by `WEGNR` then `WEGID` (`number` set to integer `WEGNR` when integral).
  - First ascent: parse 4-digit year (`1800..2100`) from `ERSTBEGEHUNGSDATUM` -> `first_ascent_year`; assemble `first_ascent_text` concisely from non-empty `ERSTBEGEHERVORSTIEG`, `ERSTBEGEHERNACHSTIEG`, and `ERSTBEGEHUNGSDATUM` (e.g., `"<vorstieg>, <nachstieg> (<datum>)"` omitting empty segments).
  - Description: `WEGBESCHREIBUNG_D` (fallback `WEGBESCHREIBUNG_CZ` if `_D` is empty); `notes`/`crux`/`tip` omitted; `quality`/`protection` left `null` (86% of BDB rows are `0` and the rest are averaged floats).
  - **Grades**: Always preserve trimmed raw `SCHWIERIGKEIT` in `grade_original` (`GRDO`) when non-empty. Parse Saxon tokens (`I`..`XIIc` mapped to `GRADE.GRDX` `1..24`):
    - Plain Saxon grade (e.g. `VIIb`, `VIIa !`) -> `grade`.
    - Parenthesized o.U. grade (e.g. `VIIb (VIIc)`) -> `grade` + `grade_ou`.
    - Redpoint grade (e.g. `RP VIIIa` -> `grade_rp = 10` and `grade = 10` if no separate af grade; `VIIIa RP VIIIb` -> `grade = 10`, `grade_rp = 11`).
    - Jump grade (e.g. `1`..`4` in Saxon jump notation like `3` when paired with jump/Sprung, or `Sprung 2` / `VIIa (3)` -> `grade_jump` in `1..4`).
    - Non-Saxon / UIAA numeric strings (e.g. `6+`, `7-`, `5`) -> fall back to `SCHWIERIGKEITSWERTUNG` when integer in `1..24` -> `grade` (keeping `grade_original` intact).
- **Attribution**: Always set `source` (e.g. `"Brutscher DB (klefue.klf)"`) and `attribution` (`"Data & summit geolocations: sandsteinklettern.de (Jörg Brutscher)"`) in both manifest and payload.

### 6. `starter_pkg.py` integration & verification gate updates
- **Choice**:
  - `starter_pkg.py fetch`: defaults to `--source-mode klf` (calling `bdb_klf.fetch_klf` into `starter_build/cache/bdb/klefue.klf`); `--source-mode json` preserves the existing throttled `json*.php` sector fetcher.
  - `starter_pkg.py build`:
    - Default mode (TB6 slice enrichment): loads sectors & summits from cached `klefue.klf` (or `--source-mode json` for legacy JSON cache), keeps strict `public` profile output.
    - Direct BDB mode (`--from-bdb`): requires no `--db`, converts the requested region (by name, slug, or numeric `GEBIETID`) via `bdb_klf`, applies regional `BoundingBox` validation when configured in `REGION_CONFIGS` (or global finite WGS84 validation otherwise), emits per-area GPS coverage JSON + Markdown reports, and writes deterministic `.tblight.zip` + `.sha256`.
  - `starter_pkg.py verify`:
    - Validates archive SHA-256 sidecar, `sandsteinklettern.de` attribution, coordinates (regional bbox if region is in `REGION_CONFIGS` or `--region` matches a configured bbox; global WGS84 finite + non-zero otherwise), clean idempotent import into a fresh `init_db.py` DB, zero FK violations, zero personal tables, zero `PRIVAT != 'F'`, zero `NOTIZ`/`CRUX`/`TIPP`/`*_HEINI`/`*_KKF`/`GIP_GUID`/`WEG_GUID`.
    - Enforces `BESCHREIBUNG IS NULL AND EB_TEXT IS NULL` strictly when package `profile == "public"` (TB6-exported slices), and permits non-null `BESCHREIBUNG`/`EB_TEXT` when package `profile == "share"` with `sandsteinklettern.de` attribution (direct-from-BDB bundles).

### 7. Launcher (`tblight.py`) & Shared Release Packaging
- **Choice**: Add `"bdb": ("bdb_klf.py", "Fetch, list, export, or import catalogs from Brutscher DB (sandsteinklettern.de)")` to `MAINTENANCE_SUBCOMMANDS` in `tblight.py`, and add `"bdb_klf.py"` to `APP_PYTHON_FILES` in `scripts/build_release.py` (including `["bdb", "--help"]` in native smoke tests). Test with `test_tblight_cli.py` and `test_release_packaging.py`; leave the Windows compatibility wrapper unchanged.
- **Rationale**: Reuses the release builder consolidated on main, keeps `bdb_klf.py` isolated as a maintenance subprocess with inherited `TB_DB_PATH` resolution and zero coupling to `app.py`, and supports the existing Windows/Linux/macOS launchers without duplicate packaging logic.

## Risks / Trade-offs

- **[Risk] Someone submits `download.php` with a single `gebid` shortly before a user runs `bdb fetch`** → **Mitigation**: `fetch` inspects `$GEBIET:` count on the downloaded temp file and refuses to replace an existing multi-region cache with a `<= 1`-region dump unless `--allow-partial` is passed; `list`/`export`/`import` also fail fast with a clear message if the requested region is absent.
- **[Risk] Real-world quirks in 134k community-entered `klefue.klf` rows (shifted tabs, unusual grade strings, blank German route names, Windows-1250 Czech escapes)** → **Mitigation**: Defensive per-line column checks, `WEGNAME_CZ` fallback, non-fatal warnings for unparseable rows, always preserving raw `SCHWIERIGKEIT` in `grade_original`, and comprehensive unit tests using real edge-case rows sampled from live `klefue.klf`.
- **[Risk] Merging a BDB-generated package into a legacy TB6 database whose routes lack `KEY_BDB`** → **Mitigation**: `catalog_pkg.py` already matches routes by `KEY_BDB` first and falls back to exact normalized `(GIPFEL, WEG)` name within the resolved parent; running `bdb import --mode fill-missing` backfills `KEY_BDB` onto matched legacy routes so all subsequent refreshes match cleanly by `KEY_BDB` without duplicating routes or touching personal ascents.
- **[Risk] Large 29.2 MB cache file accidentally committed to Git** → **Mitigation**: Add `bdb_cache/` and `*.klf` to `.gitignore` (alongside existing `starter_build/`), and default packaged-mode caches to the OS user-data directory outside any repo.
- **[Risk] Allowing `share` profile in `starter_pkg.py verify` could accidentally accept a personal TB6 `share` export** → **Mitigation**: Even for `share` packages, `verify` rejects any non-null `NOTIZ` (on Region/Area/Group/Summit/Route), `CRUX`, `TIPP`, `*_HEINI`, `*_KKF`, `PRIVAT != 'F'`, personal tables, or missing `sandsteinklettern.de` attribution, and requires explicit `--profile public` (default) vs `--from-bdb` / `--allow-bdb-descriptions` alignment.

## Migration Plan

No SQLite schema changes or data migrations are required.
- Existing users with migrated or bootstrapped `TB6.sqlite` can run `tblight bdb fetch`, `tblight bdb list`, and `tblight bdb import --region "<name>" --dry-run` followed by `--yes` (automatic rollback available via `TB6.sqlite.previous`).
- Maintainers can build new region starter bundles directly via `py starter_pkg.py fetch` and `py starter_pkg.py build --from-bdb --region "<name>"` followed by `py starter_pkg.py verify <archive>`.
- Rollback: removing `bdb_klf.py` and reverting `starter_pkg.py`/`tblight.py` leaves `TB6.sqlite` and `catalog_pkg.py` completely unaffected.
