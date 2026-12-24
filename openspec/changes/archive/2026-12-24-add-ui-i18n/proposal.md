# Proposal

## Why

All UI text is hard-coded in German in the React components, and the locale for number
formatting and React Aria widgets is pinned to `de-DE`. Adding a language later means
touching every view again, so the string extraction should happen now, while the UI is
still small (about 15 view and component files), and before write features add many more
labels and validation messages.

## What Changes

- The UI offers German and English for all of its own text: navigation, labels, buttons,
  headings, empty/loading/error messages, accessible names, and frontend-defined value
  labels (such as route quality).
- On first visit the UI language follows the browser's preferred languages; German is the
  fallback when neither German nor English is preferred, matching the original Tourenbuch 6
  audience.
- A language switch (`DE | EN` text buttons) in the header changes the language
  immediately, without a reload and without losing the current view, filters, page, or open
  detail panel.
- An explicit choice is remembered in the browser and takes precedence over the browser
  language on later visits.
- Locale-dependent number formatting (counts, chart axes) and the document language
  attribute follow the active UI language.
- Database contents (area, summit, route and person names, tag abbreviations, grades,
  styles, notes) and backend error details are shown unchanged in either language.
- URLs, including route paths such as `/gebiete` and `/wege`, stay language-independent;
  the language is not part of the URL.

## Capabilities

### New Capabilities

- `ui-localization`: Language selection, detection, persistence, and the boundary between
  translated UI text and untranslated database content.

### Modified Capabilities

None. The `web-ui` requirements stay valid in both languages; URL addressability is
unchanged because language is deliberately kept out of the URL.

## Impact

- Frontend only (`frontend/src`): new `i18n` module with German and English message
  catalogs and a locale provider; all components and views read their text from it;
  header gains the language switch; `App.tsx`, `domain/format.ts` and `BarChart.tsx` stop
  pinning `de-DE`.
- No new runtime dependencies: React Aria (`I18nProvider`, `useLocale`,
  `ToggleButtonGroup`) and the browser `Intl` APIs are already available.
- Tests: the shared render helper pins German so existing text-based queries keep working;
  new tests cover detection, persistence, and runtime switching.
- Backend, API, migration, and database: no changes.
