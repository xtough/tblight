# Proposal

## Why

Issue `#6` calls for displaying climbed and unclimbed `GIPFEL` on a geographic map across `LAND`, `REGION`, `GEBIET`, and `GIPFELGRUPPE` scopes. Now that `#65` / `#45` provide verified WGS84 summit coordinates in `GIPFEL.GPS_B` / `GIPFEL.GPS_L` (and legacy raster GIFs in `KARTEN`/`KOORDINATEN` were dropped from the canonical schema), users need a zero-cost, globally usable map integrated into the geographic explorer — plus practical manual coordinate entry (click-to-place and guidebook DD/DDM/DMS text input) for the summits outside curated packages.

## What Changes

- **Interactive Summit Map in `/wege` (`Tree | List | Map`)**: Add a 3rd view mode (`?view=map`) to the unified geographic explorer, reusing all existing `/wege` filters (`Land`, `Region`, `Gebiet`, `Gipfelgruppe`, grade range, search, and *"Only my ascents"*) and URL navigation state, plus *"Show on map"* shortcuts in `Land`, `Region`, `Gebiet`, `Gipfelgruppe`, and `Gipfel` detail panes. Clicking a summit marker opens `GipfelDetailPanel` side-by-side without losing the map.
- **Zero-config global basemap with configurable alternatives**: Lazy-load MapLibre GL JS with **OpenFreeMap** vector tiles as the default zero-key global basemap, alongside a built-in basemap switcher and browser-local (`localStorage`) settings for **BKG TopPlusOpen** (no API key, German/European topographic coverage), **Mapy.com `outdoor`** (optional user-supplied free API key), and a **custom XYZ tile URL**. Non-map views stay 100% same-origin/offline with zero external requests; map views degrade gracefully when offline.
- **Live-derived 4-state summit markers & clustering**: Color summit markers live from `SEILSCHAFT` + `BEGART.V` (aligned with `#24`: red = led, blue = follow-only, amber = attempted-only, grey = unclimbed; owner-less fallback = climbed vs. unclimbed), cluster dense markers at `LAND`/`REGION` zoom, auto-fit to geocoded summits in scope, and display a positioned/unpositioned summit counter with quick access to unpositioned summits.
- **Guidebook coordinate input & click-to-place editing**: Upgrade `SummitEditor` coordinate entry to parse **DD**, **DDM**, and **DMS** text (supporting `N`/`S`/`E`/`W` plus German `O` for *Ost* and dot or comma decimals) with live normalized WGS84 decimal-degree preview, and add **click-to-place** coordinate picking directly on the main map (in `view=map`) or via a lazy-loaded map-picker modal (from `Tree`/`List`, centered on existing coordinates or geocoded sibling summits in the same area/region).
- **Backend map read endpoint & WGS84 write validation**: Add a lightweight, non-paginated, OpenAPI-typed `GET /api/gipfel/map` endpoint honoring `/wege` filters, and enforce finite WGS84 range validation (`-90..90` latitude, `-180..180` longitude) for newly supplied `GPS_B`/`GPS_L` values in `POST /api/gipfel` and `PUT /api/gipfel/{gipfel_id}`.

## Capabilities

### New Capabilities
- `summit-map`: Interactive summit map browsing, live 4-state climbing status markers and clustering, configurable basemap presets and browser-local settings, guidebook DD/DDM/DMS coordinate parsing, and click-to-place summit coordinate picking.

### Modified Capabilities
- `web-ui`: Extend `/wege` from `Tree | List` to `Tree | List | Map` with *"Show on map"* detail-pane shortcuts and clarify the offline/same-origin requirement so external map tiles load strictly on demand when the map or coordinate picker is opened.
- `api-contract`: Declare explicit OpenAPI schemas for `GET /api/gipfel/map` and its typed summit marker, climbing status, and unpositioned-summit summary payloads.
- `write-api`: Validate newly supplied `GPS_B` (`-90..90`) and `GPS_L` (`-180..180`) as finite WGS84 coordinates on `POST /api/gipfel` and `PUT /api/gipfel/{gipfel_id}` while preserving untouched legacy values and valid numeric zero.

## Impact

- **Backend (`app.py`, `api_models.py`, `tests/`)**: One new read-only endpoint (`GET /api/gipfel/map`) reusing existing filter and `owner_role_cte` SQL helpers; WGS84 range validation on `GipfelPayload`; zero SQLite schema changes and zero migration-pipeline coupling.
- **Frontend (`frontend/package.json`, `frontend/src/domain/`, `frontend/src/views/`, `frontend/src/components/`, `frontend/src/i18n/`)**: New lazy-loaded dependency `maplibre-gl`, framework-free coordinate parser (`frontend/src/domain/coordinates.ts`) and basemap configuration helper (`frontend/src/domain/map-config.ts`), map view and picker components, `SummitEditor` coordinate input upgrade, and DE/EN message catalog entries.
- **Database & Privacy**: No changes to `TB6.sqlite` schema or Firebird migration. Optional user API keys and basemap preferences live exclusively in browser `localStorage` so secrets never enter SQLite backups or catalog exports.
