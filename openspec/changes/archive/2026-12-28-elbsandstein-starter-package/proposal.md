# Proposal

## Why

New users starting Tourenbuch light without a legacy Tourenbuch VI backup currently start with an empty canonical database (`init_db.py`) and have no curated climbing catalog to import (#45). At the same time, the legacy TB6 catalog lacks real WGS84 summit coordinates (`GIPFEL.GPS_B` / `GPS_L` is populated for only 1 of 1,132 Sächsische Schweiz summits), so publishing an unenriched sanitized slice would ship without geolocations (#65).

## What Changes

- Introduce a standalone, maintainer-only starter catalog build and coordinate-enrichment workflow (`starter-catalog-packages`) that produces a shrink-wrapped **Sächsische Schweiz (Elbsandstein)** `.tblight.zip` starter package (plus SHA-256 checksum) ready for upload as a standalone **GitHub Release** asset (decoupled from `#9` app releases).
- Fetch Elbsandstein summit coordinates politely from Jörg Brutscher's Sandstein-Wegedatenbank (`db-sandsteinklettern.gipfelbuch.de`) using sector-batched JSON requests (~15 delayed GET requests total, skipping routes/comments) cached locally in an untracked directory so matching, review, and rebuilds run completely offline.
- Match and validate WGS84 coordinates against the sanitized `public`-profile catalog export (`catalog_pkg.py`), rejecting ambiguous, swapped, `(0, 0)`, or regionally implausible coordinates rather than guessing, and generating a per-area coverage and review report.
- Support optional emission of a minimal summit-only `.tblight.json` coordinate patch so the verified Elbsandstein coordinates can also be backfilled into a local `TB6.sqlite` via `catalog_pkg.py import --mode fill-missing` without direct SQLite mutation.
- Enforce an automated release-readiness verification gate (strict `public`-profile allowlist/privacy check, coordinate plausibility check, and clean end-to-end import into a fresh `init_db.py` database) before publishing the `.tblight.zip` asset to GitHub Releases.
- Keep raw Brutscher DB caches, review reports, and generated starter `.tblight.zip` artifacts out of Git via `.gitignore`; leave all other regions for the general online connector (#46) and document Jörg Brutscher / `sandsteinklettern.de` attribution in user docs (#42).

## Capabilities

### New Capabilities
- `starter-catalog-packages`: Maintainer pipeline to fetch and cache sector-level summit geolocations from Brutscher DB, deterministically match and validate coordinates with coverage/review reporting, build verified `public`-profile `.tblight.zip` starter packages (and optional summit-only coordinate overlays), and gate standalone GitHub Release publication.

### Modified Capabilities
<!-- None — reuses the existing catalog-packages (#44) format, validation, export, and additive import contract without changing its requirements. -->

## Impact

- **New maintainer CLI module & tests**: A standalone SQLite/stdlib-only Python enrichment & package-build script (decoupled from `app.py` and Firebird migration modules) plus offline unit tests using fixture payloads.
- **Repository hygiene**: `.gitignore` updated to exclude untracked Brutscher DB cache, local build outputs, coverage reports, and generated `.tblight.zip` / `.sha256` files so Git stays clean and `#9` app releases remain 100% reproducible from Git alone.
- **Release artifact (out of Git)**: First published curated starter catalog asset (`saechsische-schweiz.tblight.zip` + `.sha256`) uploaded to a standalone GitHub Release tag (e.g. `catalog-elbsandstein-v1`) once operator permission from Jörg Brutscher is confirmed.
- **Dependencies**: Zero new runtime Python or frontend dependencies; uses Python stdlib (`urllib.request`, `sqlite3`, `json`, `zipfile`, `hashlib`) and existing `catalog_pkg.py` / `init_db.py`.
