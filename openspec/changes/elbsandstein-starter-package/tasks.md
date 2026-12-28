# Tasks

## 1. Repository Hygiene & CLI Scaffolding

- [x] 1.1 Update `.gitignore` to exclude `starter_build/`, `*.tblight.zip`, and `*.tblight.zip.sha256`, and verify via `git check-ignore -v starter_build/cache/bdb/gipfel_1.json starter_build/out/saechsische-schweiz.tblight.zip saechsische-schweiz.tblight.zip.sha256` that all local cache, report, and release artifacts are ignored
- [x] 1.2 Create `starter_pkg.py` CLI skeleton with `--help` for root and `fetch`, `build`, and `verify` subcommands plus Elbsandstein (`Sächsische Schweiz`) region configuration (`gebietid=19`, `Steine -> Gebiet der Steine` alias, bounding box `[50.75..51.10, 13.85..14.50]`), and verify `python starter_pkg.py --help` and subcommand `--help` exit with status 0

## 2. Brutscher DB Fetcher, Local Cache & Payload Decoder

- [x] 2.1 Implement sector-batched Brutscher DB HTTP client (`jsongebiet.php`, `jsonteilgebiet.php`, `jsongipfel.php` only) with ISO-8859-1 `land=` encoding, configurable `--app-id`, polite `--delay`, custom `User-Agent`, and cache-first disk persistence (`--refresh` to re-fetch), and verify via mocked unit tests in `test_starter_pkg.py` that initial fetch respects throttling/URLs and cached runs perform zero HTTP calls
- [x] 2.2 Implement Brutscher DB payload decoding (`"null"` empty responses, `_` -> space, HTML numeric entities `&#NNN;`, legacy Czech escapes `\u008a`/`\u008e`/`\u009a`/`\u009e`) and climbing-object filtering (`G`, `M`, `B`, `S`, `A`, `H`, `N`), and verify unit tests in `test_starter_pkg.py` confirm non-climbing POIs are excluded and encoded names decode cleanly

## 3. Deterministic Matcher, Coordinate Validation & Coverage Reporting

- [x] 3.1 Implement area-scoped summit matching (`GIPFEL`/`NAME2` vs `gipfelname_d`/`gipfelname_cz`, exact normalized pass + conservative secondary pass requiring unique hits, explicit `--overrides` JSON support, and ambiguity rejection without guessing) and verify unit tests in `test_starter_pkg.py` cover unique matches, area aliases, spelling overrides, and multi-candidate ambiguity rejection
- [x] 3.2 Implement WGS84 coordinate parsing/validation (`ngrd` -> `gps_lat`, `vgrd` -> `gps_lon`, `0`/`(0,0)`/blank -> `null`, finiteness, range, non-swapped, Elbsandstein bounding box, and preservation of valid existing coordinates with discrepancy logging) and verify unit tests in `test_starter_pkg.py` reject `(0,0)`, swapped `(14.1, 50.9)`, half-null, and out-of-region pairs
- [x] 3.3 Implement structured per-area coverage and provenance reporting (`.coverage.json` and `.coverage.md` listing `matched`, `preserved_existing`, `missing`, `ambiguous`, and `rejected` counts and summit items) and verify unit tests in `test_starter_pkg.py` validate report totals and fail-on-unresolved-ambiguity behavior

## 4. Starter Package Build, Coordinate Overlay & Fresh-DB Verification Gate

- [ ] 4.1 Implement `starter_pkg.py build` to export `Sächsische Schweiz` via `catalog_pkg.export_package(..., profile="public")`, enrich summit coordinates, set explicit `source` and `sandsteinklettern.de` (Jörg Brutscher) `attribution`, write deterministic `.tblight.zip` + `.sha256`, and optionally emit a summit-only `.coords-only.tblight.json` overlay; verify in `test_starter_pkg.py` that built archives pass `public`-profile validation and the overlay cleanly backfills coordinates via `catalog_pkg.import_package(..., mode="fill-missing")` without touching ascents or notes
- [ ] 4.2 Implement `starter_pkg.py verify` to validate SHA-256 checksum, strict `public`-profile allowlist, coordinate plausibility across all summits, and end-to-end import into a fresh temporary `init_db.py` canonical database (checking zero FK violations, zero personal/private rows, and matching counts/GPS coverage); verify unit tests in `test_starter_pkg.py` confirm valid packages exit 0 and tampered/leaky/bad-coordinate packages exit non-zero

## 5. End-to-End Elbsandstein Build, Review & Publication Readiness

- [ ] 5.1 Run `python starter_pkg.py fetch --region "Sächsische Schweiz" --delay 1.0` against Brutscher DB (~15 delayed GET requests into gitignored `starter_build/cache/bdb/`), then run `python starter_pkg.py build` against local `TB6.sqlite` to produce `starter_build/out/saechsische-schweiz.tblight.zip`, `.sha256`, coverage reports, and optional `.coords-only.tblight.json`, and verify `git status` shows zero untracked build/cache files
- [ ] 5.2 Inspect the generated `saechsische-schweiz.coverage.md` report, resolve any `ambiguous` or `rejected` Elbsandstein summits via a reviewed override file if needed, rebuild, and verify `python starter_pkg.py verify starter_build/out/saechsische-schweiz.tblight.zip --region "Sächsische Schweiz"` exits with status 0
- [ ] 5.3 Run the full Python test suite (`pytest`) and verify all existing tests plus `test_starter_pkg.py` pass without regressions, and update `CHANGELOG.md` and `.github/development-journal.md` to record the starter package enrichment pipeline and key decisions
- [ ] 5.4 Once Jörg Brutscher confirms redistribution permission and any preferred `app=` / attribution wording, publish the verified `saechsische-schweiz.tblight.zip` and `saechsische-schweiz.tblight.zip.sha256` as standalone GitHub Release assets under tag `catalog-elbsandstein-v1` (`gh release create ... --latest=false` as `xtough`), verify the release assets and direct download URLs, and update issues `#65` and `#45`

## Workflow follow-up

- Optionally apply `starter_build/out/saechsische-schweiz.coords-only.tblight.json` to local personal `TB6.sqlite` using `catalog_pkg.py import --mode fill-missing --dry-run` followed by `--yes`.
- Archive the `elbsandstein-starter-package` OpenSpec change after implementation and review complete, and rebase the branch onto the latest `main`.
