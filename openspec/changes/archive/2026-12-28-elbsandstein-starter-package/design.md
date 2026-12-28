# Design

## Context

See `proposal.md` for motivation and scope, and `specs/starter-catalog-packages/spec.md` for behavioral requirements.

Key facts verified from the repository and source database:
- `catalog_pkg.py` (#44) already implements the versioned `.tblight.json`/`.tblight.zip` interchange format (`format_version: 1`), fail-closed `public`-profile allowlist validation, sanitized CLI export, and transactional additive import (`add-only`, `fill-missing`, `update-metadata`).
- `init_db.py` (#41) bootstraps an empty canonical 47-table SQLite database with seeded reference tables and strict PK/FK constraints.
- In `TB6.sqlite`, `Sächsische Schweiz` contains `1,132` summits across `13` areas (`GEBIETE`) and `14,093` routes, with `0` populated `WEGE.KEY_BDB` rows, `0` duplicate summit names within any `GEBIET`, and only `1` summit (`2466 Querkopf`) having non-null `GPS_B`/`GPS_L`.
- Brutscher DB (`http://db-sandsteinklettern.gipfelbuch.de/`) exposes sector-scoped JSON endpoints (verified via YacGuide's open-source parsers): `jsongebiet.php`, `jsonteilgebiet.php`, and `jsongipfel.php` (`ngrd` = latitude, `vgrd` = longitude). For `Sächsische Schweiz` (`gebietid=19`, `13` sectors, `1,135` summits), fetching all summit coordinates requires only ~15 small HTTP GET requests total.
- Decoupling & fidelity-gate preservation: this tool is strictly a standalone maintainer build script reading `TB6.sqlite` read-only (via `catalog_pkg.py`) and never touches Firebird, `app.py`, or the migration fidelity pipeline.

## Goals / Non-Goals

**Goals:**
- Provide a clean, self-contained, zero-new-dependency Python CLI (`starter_pkg.py`) with subcommands `fetch`, `build`, and `verify` (plus unit tests in `test_starter_pkg.py` using offline fixtures).
- Fetch Brutscher DB sector summit JSON politely once into a gitignored local cache (`starter_build/cache/bdb/`), enabling fast, deterministic offline matching, review, and rebuilds.
- Guarantee zero guessed/fabricated coordinates, strict `public`-profile privacy/copyright sanitization, and end-to-end verification in a fresh `init_db.py` database before uploading to GitHub Releases.
- Enable safe, idempotent coordinate backfill into the maintainer's personal `TB6.sqlite` via an optional summit-only `.tblight.json` overlay imported with `catalog_pkg.py import --mode fill-missing`.

**Non-Goals:**
- Building an in-app Brutscher DB connector or multi-region sync (tracked in `#46`).
- Fetching route lists (`jsonwege.php`) or comments (`jsonkomment.php`) from Brutscher DB.
- Building a drop-in `.sqlite.zip` starter database (only `.tblight.zip` + `.sha256` will be produced and published).
- Committing raw API dumps, coverage reports, or `.tblight.zip` packages to Git.
- Hosting `.tblight.zip` on GitHub Packages (GitHub Packages lacks a generic browser-downloadable ZIP registry; standalone GitHub Releases provide direct unauthenticated download URLs).

## Decisions

### 1. Standalone CLI Module (`starter_pkg.py`) Using Python Stdlib + `catalog_pkg` / `init_db`
- **Decision**: Implement a single top-level maintainer CLI `starter_pkg.py` (with `test_starter_pkg.py`) using only Python stdlib (`urllib.request`, `urllib.parse`, `sqlite3`, `json`, `html`, `re`, `math`, `time`, `hashlib`, `tempfile`, `pathlib`) plus direct imports of `catalog_pkg` and `init_db`.
- **Rationale**: Matches the repository's flat Python CLI + `test_*.py` layout (`init_db.py`, `backup_db.py`, `catalog_pkg.py`), requires zero new runtime dependencies (not even `httpx`, which is dev-only), and keeps the backend (`app.py`) and migration pipeline completely untouched.
- **Alternatives considered**:
  - Adding fetch/enrichment commands into `catalog_pkg.py` — rejected to avoid mixing external HTTP scraping logic into the core offline catalog format/import engine used by `app.py`.
  - Using `httpx` — unnecessary for 15 sequential GET requests and would add a runtime dependency.

### 2. Three-Stage Pipeline (`fetch` -> `build` -> `verify`) with Untracked Local Workspace (`starter_build/`)
- **Decision**: Separate network retrieval from offline package construction and release-gate verification:
  1. `starter_pkg.py fetch`: Executes the ~15 sequential delayed GET requests (`--delay 1.0`, `--app-id <id>`, ISO-8859-1 encoded `land=Deutschland`) and writes raw responses into `starter_build/cache/bdb/` (`gebiete_Deutschland.json`, `teilgebiete_19.json`, `gipfel_<sektorid>.json`). Skips files already cached unless `--refresh` is passed.
  2. `starter_pkg.py build`: Exports `Sächsische Schweiz` from `TB6.sqlite` via `catalog_pkg.export_package(..., profile="public")` (read-only), decodes/filters cached BDB summits, runs deterministic area-scoped matching + validation, writes:
     - `starter_build/out/saechsische-schweiz.tblight.zip`
     - `starter_build/out/saechsische-schweiz.tblight.zip.sha256`
     - `starter_build/out/saechsische-schweiz.coverage.json` (and `.md` summary)
     - *(optional `--coords-overlay`)* `starter_build/out/saechsische-schweiz.coords-only.tblight.json`
  3. `starter_pkg.py verify`: Runs all automated release-blocking checks on the built `.tblight.zip` (SHA-256 check, strict `public` allowlist validation, coordinate plausibility & non-`(0,0)` check, fresh `init_db.py` bootstrap + `catalog_pkg.import_package` + `PRAGMA foreign_key_check` + zero-personal-data assertion + count/coverage check).
- **Rationale**: Caching decouples server etiquette from iterative matching/override tuning; an independent `verify` step inspects the exact final `.tblight.zip` archive that would be uploaded.
- **Alternatives considered**: Single monolithic fetch-and-build script — rejected because re-tuning overrides or verifying an archive would either re-hit the server or skip archive-level validation.

### 3. Brutscher DB Decoding, Filtering, Matching, and Plausibility Rules
- **Decision**:
  - **Response decoding**: Treat literal `"null"` as `[]`; replace `_` with spaces; decode HTML numeric entities (`&#NNN;`) and legacy Czech escapes (`\u008a`->`Š`, `\u008e`->`Ž`, `\u009a`->`š`, `\u009e`->`ž`).
  - **Climbing-object filter**: Keep only `typ` in `{"G", "M", "B", "S", "A", "H", "N"}` (summits, massifs, boulders, quarries, alpine peaks, caves, unofficial peaks), dropping non-climbing POIs (parking, viewpoints, huts).
  - **Area mapping (`Sächsische Schweiz`)**: Map all 13 TB6 areas 1:1 to BDB `gebietid=19` sectors with explicit alias `Steine -> Gebiet der Steine`. Fail fast if any exported TB6 area has no resolved BDB sector.
  - **Summit matching**:
    1. Apply optional reviewed override file (`--overrides <path>.json`) keyed by `(area, summit)` -> explicit `bdb_gipfel_id`, explicit `(gps_lat, gps_lon)`, or explicit `skip` with a mandatory `reason`.
    2. Otherwise match within the mapped sector using normalized exact name (`strip`, collapse whitespace, `casefold`) across `(GIPFEL, NAME2)` <-> `(gipfelname_d, gipfelname_cz)`.
    3. If step 2 yields 0 hits, attempt a conservative secondary normalization (`ß` <-> `ss`, normalize hyphens/apostrophes/spacing around parentheses) still requiring a **unique** hit.
    4. Any `>1` candidate match is recorded as `ambiguous` and **never guessed**.
  - **Coordinate validation**: Map `ngrd -> gps_lat`, `vgrd -> gps_lon`. Treat blank/non-numeric/`0`/`(0,0)` as missing (`null`). Reject non-finite values, out-of-range WGS84 values, half-null pairs, or pairs outside the Elbsandstein bounding box (`lat in [50.75, 51.10]`, `lon in [13.85, 14.50]`, which also catches swapped lat/lon `(14.x, 50.x)`).
  - **Existing coordinates**: Preserve valid non-null coordinates already present in the source catalog (e.g. `Querkopf`) unless `--overwrite-existing` is passed, and record any distance delta > 200 m against BDB in the coverage report for review.
- **Rationale**: Deterministic, transparent, zero silent heuristics; explicit overrides keep human review auditable without hardcoding ad-hoc special cases into matcher logic.
- **Alternatives considered**: Fuzzy edit-distance matching (Levenshtein/Jaro-Winkler) — rejected because rock names in Saxony have near-homonyms (e.g., *Vorderer/Hinterer*, *Kleiner/Großer*, *Turm/Wächter/Kegel*) where fuzzy matching would assign wrong coordinates silently.

### 4. Standalone GitHub Release Publication & Out-of-Git Hygiene
- **Decision**:
  - Add `starter_build/` and `*.tblight.zip` / `*.tblight.zip.sha256` to `.gitignore` so caches, reports, and built archives can never be committed accidentally.
  - Publish the verified Elbsandstein package manually via `gh release create catalog-elbsandstein-v1 saechsische-schweiz.tblight.zip saechsische-schweiz.tblight.zip.sha256 --latest=false` (with attribution to Jörg Brutscher / `sandsteinklettern.de` and coverage summary in release notes) **only after** Jörg's reply confirms redistribution permission and any preferred `app=` parameter.
  - Keep any tiny reviewed Elbsandstein override file (if needed after inspecting the coverage report) purely as factual `(area, summit) -> bdb_gipfel_id` mappings (or leave it local/optional if zero overrides are needed).
- **Rationale**: Keeps Git lightweight and `#9` app releases 100% reproducible from Git alone; `--latest=false` ensures catalog asset releases never override the repository's "Latest" app release.
- **Alternatives considered**:
  - GitHub Packages (`?tab=packages`, OCI/ghcr.io) — rejected because GitHub Packages has no generic ZIP registry and requires CLI/auth rather than direct browser downloads.
  - Committing `.tblight.json` into Git — rejected per `#45`/`#65` architectural decision to keep curated catalog datasets out of Git.

## Risks / Trade-offs

- **[Risk] Operator permission delay or custom `app=` requirement** → **Mitigation**: Keep `fetch` configurable via `--app-id` and gate only the public `gh release create` upload step on Jörg's confirmation; offline unit tests and local dry-run verification work independently.
- **[Risk] Spelling variants between TB6 (2012) and Brutscher DB (2026) leave unmatched or ambiguous summits** → **Mitigation**: Per-area coverage report enumerates every `missing`, `ambiguous`, and `rejected` summit; reviewed `--overrides` file resolves legitimate spelling changes explicitly without guessing, and remaining genuine gaps (e.g. collapsed/unlisted rocks or rocks lacking BDB GPS) are documented transparently in the release notes.
- **[Risk] Brutscher DB server returns ISO-8859-1 or mixed encodings / transient HTTP errors** → **Mitigation**: Explicit decoding fallback, `"null"` handling, polite 1.0 s delay, and fail-fast HTTP status checking so partial/corrupt responses are never cached as valid JSON.
- **[Risk] Personal `TB6.sqlite` coordinate backfill triggers Firebird migration conflict gate if user still runs Firebird migrations** → **Mitigation**: Emit coordinates as a summit-only `.tblight.json` overlay applied via `catalog_pkg.py import --mode fill-missing` so backfill is transactional, backed up (`.previous`), and idempotently re-applicable in <1 s.

## Migration Plan

No database schema or data migration is required.
- For new users: download `saechsische-schweiz.tblight.zip` from GitHub Releases and import via `/datenbank` (Catalog Import) or `catalog_pkg.py import --mode fill-missing`.
- For personal `TB6.sqlite` backfill: import `saechsische-schweiz.coords-only.tblight.json` via `catalog_pkg.py import --mode fill-missing --dry-run` then `--yes` (rollback available via `TB6.sqlite.previous`).
- For release rollback: delete or replace the standalone `catalog-elbsandstein-v1` GitHub Release asset without touching Git history or app releases.
