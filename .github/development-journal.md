# Development Journal

## Software Stack

| Layer | Technology |
|---|---|
| Migration | Python, Firebird 2.1 tools (`gbak`, `isql`) — never later versions |
| Runtime database | SQLite (`TB6.sqlite`) — sole contract between migration and app |
| Backend | Python, FastAPI, `sqlite3`, uvicorn (`app.py`) |
| Frontend | React 19, TypeScript 7 (native compiler), Vite 8, React Compiler (Babel preset) |
| Routing / data | TanStack Router (code-based routes, validated search params), TanStack Query |
| UI components | React Aria Components (unstyled, accessible), CSS Modules + design tokens |
| Charts | Chart.js (bundled, tree-shaken, lazy-loaded with the Statistik view) |
| i18n | Own typed message catalogs (`frontend/src/i18n/`), React Aria `I18nProvider`, browser `Intl` |
| Tests | `pytest` (backend), Vitest + Testing Library + jsdom (frontend) |
| Lint | oxlint (TypeScript, React, react-hooks, jsx-a11y, vitest rules) |
| CI | GitHub Actions: `test` (pytest) and `frontend` (typecheck, lint, test, build) |

## Key Decisions

- **`TB6.sqlite` is the only contract** between migration and app; `app.py` never imports migration code.
- **React over Svelte** (Dec 2026): React's core API has been stable since hooks, governance sits with the React Foundation, the ecosystem is ~25x larger, and AI coding agents generate it most reliably. Svelte was rejected mainly for API churn (Svelte 5.62 deprecations point to a breaking Svelte 6; SvelteKit 3.0 had 20+ breaking changes).
- **Plain SPA served by FastAPI** — no SSR, no meta-framework, no Node.js at runtime. `py app.py` serves API and UI on one origin; `py app.py --api-only` for frontend development with `npm run dev` (Vite proxies `/api`).
- **Thin framework layer**: formatting, pagination and search-param parsing live in framework-free TypeScript (`frontend/src/domain/`), unit-tested without React.
- **All navigation state lives in the URL** (filters, page, open detail panel); opening a detail panel pushes a history entry so browser Back closes it.
- **No generated files in git** — neither build output (`frontend/dist/`) nor generated sources. Hence code-based routes (no `routeTree.gen.ts`) and a hand-written API client.
- **TypeScript 7 + hand-written API client**: OpenAPI generators (`openapi-typescript`, `@hey-api/openapi-ts`) and `typescript-eslint` did not support TS 7 at implementation time. End-to-end typed responses (Pydantic response models + codegen) are tracked in issue #10, as is a possible return to ESLint.
- **Distribution**: (A) local source build with Node.js at setup time — current; (B) committed build output — rejected permanently; (C) prebuilt GitHub Release package — later, issue #9.
- **Logbook owner = `NUTZER` row with the lowest ID** (owner-scoped-views): TB6's own database-user record, linked to `PERSONEN`. TB6 planned multi-user support (a family sharing one database) but never shipped it. No heuristic such as "person with the most ascents". Without a usable `NUTZER` record every view falls back to unscoped behavior. A progressive multi-user evolution (showing the active user's name without login when only one `NUTZER` exists, adding/promoting `PERSONEN` to `NUTZER` with a UI user switcher, and later optional password/IdP auth) is tracked in issue #34; computing owner flags per request rather than caching them keeps that transition straightforward.
- **An owner ascent means the owner is in the `SEILSCHAFT`**; counts and statistics only use successful ones (owner's own `VERSUCH='F'`). That's TB6's rule, as seen in its trigger-maintained `COUNT_GIPFELBEST`. Historical first ascents (rope team without the owner, or none) stay reachable in route detail, marked "fremd".
- **Derived flags are computed per request, never stored** (`EIGENE`, the ascent list's `VERSUCH`, all `N_BEGEHUNGEN`). Storing them would duplicate `SEILSCHAFT`, break normalization, require migration-time backfills, go stale on rope-team edits, and need rewriting whenever the active user changed. The same is why the migrated caches `COUNT_GIPFELBEST` and `SEILSCHAFT.BEGNR` aren't read: SQLite has no triggers to maintain them.
- **UI localization with typed catalogs, no i18n library** (add-ui-i18n): `de.ts` is the source catalog, `en.ts` is typed `Record<MessageKey, string>`, so `tsc` fails on missing or extra keys. Both are bundled (a few kB). i18next, react-intl and Lingui were rejected as more runtime or tooling than two languages need; the dotted keys keep a later migration mechanical.
- **Only UI text is translated.** Database table/column names and contents (names, tags, grades, styles, roles such as *Vorstieg*) and backend error details stay as stored. URLs, including German route paths like `/wege`, stay language-independent.
- **Language = browser preference, not URL state**: remembered choice in `localStorage` (`tb.lang`), else first supported `navigator.languages` entry, else German (the original TB6 audience). Shared links show the recipient's language.
- **`.gitignore` names the local dumps explicitly** (issue #18): root-anchored patterns for the ad-hoc `.txt` redirects (`debug*`, `gbak_*`, `migrate_*`, `startup_*`, `probe`, `tables_out`, `tb_strings`) instead of a blanket `*.txt` with `!` exceptions, so new tracked text files aren't silently ignored. A new kind of dump needs its own pattern.
- **Language switch is `DE | EN` text, not flags**: Windows doesn't render flag emoji, and flags denote countries, not languages. It's a React Aria `ToggleButtonGroup` (exposed as a radio group) in the header; modal detail panels intentionally have none.
- **TB6 Saxon three-grade model + original grade** (#17): every route (`WEGE`) stores up to three Saxon difficulty indices referencing `GRADE` (`GRDX = 0` maps to `GRDR = NULL` as an unset sentinel): `GRDX` = base *alles frei* (`a.f.`, resting in rings and teammate support), `GRDXOU` = *ohne Unterstützung* (`o.U.`, resting in rings, no teammate support — **not** Onsight), and `GRDXRP` = *Rotpunkt* (`RP`, whole pitch without resting; *onsight* and *flash* share this same grade). Routes in non-Saxon areas also carry an original grade string `WEGE.GRDO` in the area's native scale (`GEBIETE.SKALA` → `SKALEN.SKALA` / `SKALEN.AKZ`, shown as stored).
- **TB6 quality scale from table `Q`** (#16): `WEGE.QW` maps `-2..3` to `--` (*sehr schlecht*), `-` (*schlecht*), `~` (*normal*), `★` (*gut*), `★★` (*sehr gut*), `★★★` (*herausragend*), matching `Q.Q` and `Q.TT_TEXT`.
- **Lazy `Wege` hierarchy tree**: `/wege` defaults to a lazy collapsible tree (`Land → Region → Gebiet → [Gipfelgruppe] → Gipfel → Wege`) built on React Aria `Tree` + TanStack Query `useQueries()` backed by `GET /api/wege/tree`, alongside a `Tree | List` toggle to the paginated flat table. `GIPFELGRUPPEN` is optional (~9% of summits across 21 areas); ungrouped summits sit directly under their `Gebiet`.
- **Unified master-detail hierarchy in preparation for editing (#2, #23)**: Consolidate `/gebiete` and `/wege` into a single master-detail geographic explorer (tree/list on the left, selected node detail pane on the right for every level `Land` → `Region` → `Gebiet` → `Gipfelgruppe` → `Gipfel` → `Weg`, plus an interactive filter breadcrumb and `NUTZER`-scoped *"only my ascents"* filter including attempts; summitted vs. attempted progress is deferred to #24). This master-detail structure is deliberately designed in preparation for planned CRUD and reordering capabilities (#23): creating new child items from the master/node pane, editing and safe two-step deleting any selected item in the detail pane, and reordering siblings via TB6's `POSNR` column (present on `REGIONEN`, `GEBIETE`, `GIPFEL`, `WEGE`, `BEGEHUNGEN`, and `SEILSCHAFT`; absent on `LAND` and `GIPFELGRUPPEN`).
- **SQLite secondary indexes emitted during migration, not mirrored blindly from Firebird `RDB$INDICES` (#26)**: Firebird automatically indexes every `FOREIGN KEY`, whereas SQLite does not. Rather than mirroring ~150 Firebird indexes (which include ~100 legacy/import/spell/redundant indexes and collation-sensitive `UNIQUE` constraints, yet still lack SQLite's covering index for owner-scoped rope-team lookups), `migrate_to_sqlite.py` emits deterministic secondary indexes after bulk load and `PRAGMA foreign_key_check`: (1) seven SQLite query-path/covering indexes (`WEGE(GRDX)`, `BEGEHUNGEN(DATUM)`, `SEILSCHAFT(PERSON_ID, VERSUCH, BEGEHUNG_ID)`, and `VC`/`VS`/`VA`/`VN(WEG_ID, <tag>)`), followed by (2) automatic single-column indexes for every migrated Firebird FK not already covered by a single-column PK or composite leftmost prefix, followed by `ANALYZE` (`sqlite_stat1`). Both `validate_migration_fidelity.py` and `compare_sqlite_delta` already exclude `sqlite_%` internal tables and compare user row data only.
- **Product branding: *Tourenbuch light* (#32)**: This application's user-facing name is **Tourenbuch light** (UI page title, header brand, FastAPI/OpenAPI title, and primary docs), while references to the original 2012 Firebird desktop app, backup/migration tooling (`fdb_restore.py`, `migrate_to_sqlite.py`, `validate_migration_fidelity.py`, `FIREBIRD_INTERNALS.md`), and database filenames (`TB6DATENBANK.FDB`, `TB6.sqlite`) intentionally retain *Tourenbuch VI / 6* (`TB6`) for technical accuracy.
- **TB6/TB7 domain findings & enhancement backlog (#27–#38)**: Exploring `TB6.sqlite` and Iven Eissner's TB6/TB7 documentation (`gipfelbuch.de`) established several key data facts for upcoming work:
  - *Alpine multi-pitch (`MSL` vs. `WEGE.TYP`, #31)*: 77 of 87 `MSL` rows carry `WEGE.TYP = 0` (*Kletterweg*) rather than `10` (*Alpine Kletterroute*), and 16 of 26 `WEGE.TYP = 10` routes have no `MSL` row — multi-pitch UI/logic must check `MSL` presence **or** `WEGE.TYP = 10`, not `WEGE.TYP` alone.
  - *Summit types (`GIPFELTYPEN`, #29)*: `GIPFEL.TYP` already distinguishes 7 summit types (`Gipfel` tower, `alpiner Gipfel`, `Block`, `Massiv`, `nicht anerkannter Gipfel`, `Steinbruch`, `Höhle`) plus `NULL` fallback; country markers must use inline SVG or `LAND.NKZ` badges (never Unicode flag emoji, which Windows does not render).
  - *Detail parity & TB7 UX*: missing populated `WEGE` (`GRDSP`, `SI`, Heini/KKF guidebooks, `AUSRICHTUNG`, `VAR_ZU`, `VL`/`VE`/`VI`, `NOTIZ`, #30) and `GIPFEL` (`NAME2`, `QG`, `KINDF`, `STATUS`/`SPERRDAT*`, `B`, #38) metadata, plus TB7-inspired `Schnellsuche` (#27), cross-view filters (#28), `Personen` tab (#33), multi-year difficulty spectrum (#35), CSV/Gipfellisten/Tagesplanung (#36), and `KEY_TT` research links (#37).

## Localization

Translate the project glossary consistently: Gebiet = area, Gipfel = summit, Weg = route, Begehung = ascent, Seilschaft = rope team, Versuch = attempt, Sicherung = protection. "Erste Begehung" in the statistics is the owner's *earliest* ascent; English avoids "first ascent", which means a route's historical first ascent.

Adding a message:

1. Add the key and German text to `frontend/src/i18n/de.ts`. Keys are dotted (`area.thing`); use `{name}` placeholders for values.
2. Add the English text under the same key to `frontend/src/i18n/en.ts`.
3. Use it with `const { t } = useI18n()` and `t('area.thing', { name })`. Counts that need singular/plural get `<key>.one` and `<key>.other` and are rendered with `tn('<key>', count)`, which also formats the number for the locale.
4. Run `npm run typecheck`: it fails if either catalog is missing the key.

Pure helpers in `frontend/src/domain/` take the locale or `t` as a parameter instead of calling the hook. Tests render German by default (`renderApp(url)`); pass `{ lang: 'en' }` for English.

## Core Features

- Firebird 2.1 backup restore (`fdb_restore.py`) and migration to SQLite with fidelity gate, delta gate and local-write conflict detection.
- Write API for Gipfel, Wege, Begehungen (with Seilschaft), two-step FK-checked deletes.
- Web UI: unified master-detail geographic hierarchy explorer (`Land → Region → Gebiet → [Gipfelgruppe] → Gipfel → Weg`) with tree & paginated flat list toggle, interactive filter breadcrumb, cascading country/region/area filters, owner-only route filter, ascent list, and statistics — all deep-linkable, with browser history support and offline-capable assets.
- Owner-scoped views: statistics, ascent list and ascent counts show only the logbook owner's climbing; attempts are listed but not counted.
- German and English UI: language from the browser (German fallback), switchable at runtime in the header and remembered; numbers and charts follow the language.

## React UI port: comparison with the legacy UI (react-ui-foundation, task 6.1)

Compared side by side on the same `TB6.sqlite` (231 areas, 16,261 routes, 3,279 ascents): area card count, first rows and totals of the route and ascent lists, all six summary figures, chart data, and the text of the summit, route and ascent detail panels are identical.

Intentional deviations:

- **Number formatting** is always German (`16.261 Einträge`, chart ticks); the legacy UI used the browser locale. *Superseded by add-ui-i18n: numbers now follow the UI language.*
- **Horizontal charts** (*Top Seilpartner*, *Meistbesuchte Gebiete*) now show their bars. The legacy UI rendered empty axes because its shared scale options conflicted with `indexAxis: 'y'`.
- **Failed API requests** show an error message with a retry button instead of a blank or stuck view.
- **Browser history**: Back/forward step through tabs, drill-down steps and detail panels; filters are restored from the URL.
- **Keyboard access**: area cards are buttons, table rows are focusable and open with Enter/Space, detail panels close with Escape.
