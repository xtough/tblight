# Design

## Context

See `proposal.md` for motivation and capability scope.

Relevant existing architecture in **Tourenbuch light**:
- **Backend (`app.py`, `api_models.py`)**: FastAPI + `sqlite3` serving the SPA and `/api/*` on one origin. `owner_role_cte()` already derives live `lead` / `follow` / `attempt` / `other` classifications from `SEILSCHAFT` + `BEGART.V` without reading Firebird's legacy `COUNT_GIPFELBEST` cache. `TB6.sqlite` is the sole contract between migration and the runtime app; `GIPFEL.GPS_B` (latitude) and `GIPFEL.GPS_L` (longitude) already exist in the canonical schema.
- **Frontend (`frontend/src/`)**: React 19 + TypeScript 7 + Vite 8 SPA with TanStack Router (URL-driven state), TanStack Query, React Aria Components, typed DE/EN catalogs, and OpenAPI-generated types (`openapi-typekit`). Heavy optional UI (`chart.js` in `/statistik`) is lazy-loaded. Pure domain logic lives in framework-free `frontend/src/domain/` modules, and browser-only preferences (`tb.lang`) live in `localStorage`.
- **Geographic explorer (`WegeView.tsx`, `HierarchyDetailPane.tsx`, `SummitEditor.tsx`)**: `/wege` currently toggles between `Tree` and `List` modes with shared geographic, grade, search, and `only_mine` filters and a right-hand detail pane protected by `EditorGuard`.

## Goals / Non-Goals

**Goals:**
- Render global summit maps out of the box with zero API keys, zero paid accounts, and zero tile-policy friction for a distributed localhost app.
- Keep non-map views 100% same-origin/offline and keep the initial frontend bundle unaffected via lazy loading.
- Reuse `/wege` filters, URL state, `HierarchyDetailPane`, `EditorGuard`, and `owner_role_cte` so map browsing and coordinate editing feel native to the existing explorer.
- Keep `TB6.sqlite` schema untouched and ensure optional user API keys never touch the backend or database backups.

**Non-Goals:**
- Bundling or self-hosting offline global map tiles or restoring legacy TB6 `KARTEN`/`KOORDINATEN` raster GIFs.
- Adding a separate top-level `/karte` navigation tab (the main header is already tight on narrow viewports).
- Implementing `#24` hierarchy tree progress bars/statistics charts or `#46` live online catalog sync (we only align marker status colors with `#24`'s 4-state model).
- Multi-summit bulk geolocation import UI (handled by `#44`/`#65` catalog packages).

## Decisions

### 1. Map engine: lazy-loaded `maplibre-gl` over Leaflet
- **Choice**: Use `maplibre-gl` loaded strictly via dynamic `import()` / `React.lazy` when `view=map` or the map coordinate picker is opened.
- **Rationale**: `maplibre-gl` natively renders both **vector tiles** (required for OpenFreeMap) and **raster XYZ tiles** (BKG TopPlusOpen, Mapy.com `outdoor`, custom XYZ), provides built-in GeoJSON marker clustering, crisp HiDPI rendering, and leaves a clean future door open for user-supplied local `.pmtiles` archives.
- **Alternative considered**: **Leaflet** (~40 kB gzip vs ~200–300 kB gzip for MapLibre). Rejected because Leaflet cannot natively render OpenFreeMap vector tiles without heavy third-party plugins, leaving no rock-solid, policy-safe, zero-key global default basemap (OSM Standard discourages hardcoded distributed defaults without custom `User-Agent`, and OpenTopoMap's classic raster service retired in Jan 2026). Lazy-loading MapLibre isolates its chunk to map users only.

### 2. Basemap presets & browser-local configuration (`frontend/src/domain/map-config.ts`)
- **Choice**: Define a pure, validated configuration module persisted in `localStorage` (`tb.map.config`) supporting four source types:
  1. `openfreemap` (**default**): OpenFreeMap vector styles (`liberty` default, optional `bright` / `positron` / `fiord`), `https://tiles.openfreemap.org/styles/<style>`, zero API key.
  2. `topplusopen`: BKG TopPlusOpen raster tiles (`https://sgx.geodatenzentrum.de/wmts_topplus_open/tile/1.0.0/web/default/WEBMERCATOR/{z}/{y}/{x}.png`), zero API key, attribution `© Bundesamt für Kartographie und Geodäsie` (`dl-de/by-2-0`).
  3. `mapy-outdoor`: Mapy.com REST API `outdoor` raster tiles (`https://api.mapy.com/v1/maptiles/outdoor/256/{z}/{x}/{y}?apikey=<userKey>`, optional retina `@2x`), enabled when the user enters their own free API key; attribution `© Seznam.cz, a.s., © OpenStreetMap`.
  4. `custom-xyz`: User-supplied tile URL template + optional attribution, validated to allow only `https://` (or `http://localhost` / `http://127.0.0.1` for local tile servers) and require `{z}`, `{x}`, and `{y}` placeholders.
- **Rationale**: Storing preferences and optional API keys strictly in `localStorage` (matching `tb.lang`) requires zero DB schema changes, zero backend secret handling, and guarantees personal keys never leak into `.sqlite.zip` backups or `.tblight.zip` exports.
- **Alternative considered**: Storing settings in a new SQLite table or config file. Rejected to preserve canonical schema purity and avoid secret leakage in backups.

### 3. Explorer integration: `Tree | List | Map` in `/wege`
- **Choice**: Extend `WegeViewMode` to `'tree' | 'list' | 'map'` (`?view=map`), add *"Show on map"* buttons in `Land`, `Region`, `Gebiet`, `Gipfelgruppe`, and `Gipfel` detail panes, and render `SummitMapView` in the left master pane while keeping `HierarchyDetailPane` on the right.
- **Rationale**: Clicking any summit marker opens `GipfelDetailPanel` side-by-side without hiding the map; all existing `/wege` filters, breadcrumb navigation, and browser Back history work unchanged. Outside `view=map` (and outside the coordinate picker modal), zero map code or tile requests execute.
- **Alternative considered**: Embedding a small map inside each hierarchy detail pane. Rejected because detail panes are narrow and clicking a summit would replace the area map with the summit detail pane.

### 4. Backend map read contract: `GET /api/gipfel/map`
- **Choice**: Add a dedicated, non-paginated `GET /api/gipfel/map` endpoint in `app.py` with explicit Pydantic response models in `api_models.py`:
  - Accepts the same filter parameters as `/wege` (`land_id`, `region_id`, `gebiet_id`, `gruppe_id`, `grdmin`, `grdmax`, `search`, `only_mine`).
  - Reuses existing route/hierarchy filter clauses and `owner_role_cte` in one set-based SQL query (no per-summit N+1 queries) to classify each summit live as `led`, `follow`, `attempt`, `unclimbed`, or (when no `NUTZER` exists) `climbed` / `unclimbed`.
  - Returns `{ total, positioned, unpositioned, items, unpositioned_items }` where `items` are summits with valid finite `GPS_B`/`GPS_L` (`-90..90`, `-180..180`), and `unpositioned_items` are lightweight `{ ID, GIPFEL, GEBIET_ID, GEBIET, STATUS }` rows so users can open and place missing summits directly from the map bar.
  - Guards optional `GPS_B`/`GPS_L` columns via `_has_column()` so minimal legacy schemas still return HTTP 200.
- **Rationale**: Paginating a map breaks viewport fitting and clustering; even the full ~4,700-summit catalog serializes compactly (~150–250 kB JSON), and typical filtered `Region`/`Gebiet` queries return tens to hundreds of rows in milliseconds.
- **Decoupling & fidelity gate**: No deviation — `app.py` reads `TB6.sqlite` purely via SQLite queries and does not modify schema or touch migration code.

### 5. Backend WGS84 write validation on `POST`/`PUT /api/gipfel`
- **Choice**: Validate newly supplied non-null `GPS_B` (`-90.0 <= lat <= 90.0`, finite) and `GPS_L` (`-180.0 <= lon <= 180.0`, finite) in `GipfelPayload`, returning HTTP 422 on invalid values while accepting `0`, explicit `null`, and omitted fields on partial updates.
- **Rationale**: Prevents invalid coordinates from entering `TB6.sqlite` via UI or API without breaking existing `GPS_B: 0` unit tests or partial legacy updates.

### 6. Pure guidebook coordinate parser (`frontend/src/domain/coordinates.ts`)
- **Choice**: Build a small, zero-dependency TypeScript parser and formatter supporting:
  - **DD**: `50.91639, 14.22167`, `50,91639; 14,22167`, `N 50.91639 E 14.22167`, `50.91639° N, 14.22167° O`
  - **DDM**: `50° 54.983' N, 14° 13.300' E`, `N50 54,983 O14 13,300`
  - **DMS**: `50° 54' 59.0" N, 14° 13' 18.0" E`, `50°54'59"N 14°13'18"O`, `50 54 59 N 14 13 18 E`
  - Recognizes `N`/`S` (latitude) and `E`/`W`/`O` (longitude, German *Ost*), prefix or suffix hemisphere, dot or comma decimals, and handles longitude-first order cleanly when explicit hemisphere letters are present (`14°13'18"E 50°54'59"N`).
  - Validates finite ranges (`|lat| <= 90`, `|lon| <= 180`, `0 <= min < 60`, `0 <= sec < 60`) and rejects contradictory sign + hemisphere (e.g., `-50° N`).
  - `SummitEditor` replaces the two raw `<input type="number">` inputs with one guidebook-friendly coordinate field + live parsed WGS84 DD preview (`50.916390, 14.221670`) + Clear action, keeping existing dirty-field diff semantics so untouched coordinates are never re-submitted.
- **Rationale**: Climbing guidebooks across Germany, Czechia, France, and the Alps mix DD, DDM, DMS, and German `O`/comma conventions. Keeping parsing in a pure domain module makes exhaustive edge-case unit testing fast and deterministic.

### 7. Click-to-place coordination without breaking `EditorGuard`
- **Choice**:
  - When `WegeView` is in `view=map`, hold an optional lightweight `mapPickSession` (`{ active, coords, onPicked }`) passed to both `SummitMapView` and `HierarchyDetailPane` → `SummitEditor`. Activating *"Pick on map"* enables crosshair click-to-place and a draggable draft pin on the main map while keeping `SummitEditor` mounted and dirty-guarded.
  - When `WegeView` is in `Tree` or `List` mode, *"Pick on map"* inside `SummitEditor` opens a lazy-loaded React Aria `Modal` (`MapCoordinatePickerModal`). If the summit lacks coordinates, the modal queries `GET /api/gipfel/map?gebiet_id=<id>` (falling back to `region_id`) to fit the initial viewport to geocoded sibling summits before letting the user click and confirm.
- **Rationale**: Avoids unmounting `SummitEditor` or triggering `EditorGuard` navigation prompts just to pick a coordinate, and ensures unpositioned summits can be placed cleanly from any view mode.

## Risks / Trade-offs

- **WebGL unavailable (older GPUs, headless environments, jsdom tests)** → Encapsulate MapLibre instantiation behind a thin `MapCanvas` wrapper with explicit WebGL feature/error handling that renders a localized fallback message instead of crashing; mock `MapCanvas` cleanly in Vitest/jsdom unit tests while keeping coordinate parser, basemap config, and view-state logic 100% real-tested.
- **External tile server outage or offline usage** → Listen to MapLibre `error` events, display a non-blocking localized offline/tile-error notice with basemap switcher and retry, and keep summit detail browsing and manual DD/DDM/DMS coordinate entry fully functional.
- **Chunk size of `maplibre-gl` (~200–300 kB gzip)** → Isolate `maplibre-gl` and its CSS inside a lazy-loaded chunk imported only when `view=map` or the map picker modal mounts, leaving the main SPA chunk size unchanged.
- **Comma ambiguity in pasted DD pairs (e.g., `50,91639, 14,22167`)** → Enforce explicit deterministic parsing rules (split on `;`, `/`, or whitespace when decimal commas are used; accept `lat, lon` for dot-decimal pairs; reject ambiguous inputs rather than guessing) and always show the live normalized WGS84 preview before Save.
- **User API key exposure** → Keep Mapy.com keys strictly in browser `localStorage`, mask the key input (`type="password"` with optional reveal toggle), never send keys to `/api/*`, and never log tile URLs containing API keys to the console.
