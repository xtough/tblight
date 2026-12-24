# Tasks

## 1. Localization infrastructure

- [x] 1.1 Add `src/i18n/de.ts` (source catalog, `MessageKey` type) and `src/i18n/en.ts` typed `Record<MessageKey, string>`, starting with the header and state-view messages; verify `npm run typecheck` fails when a key is removed from `en.ts` and passes when restored
- [x] 1.2 Implement pure `resolveInitialLang(stored, preferred)` and `t` placeholder interpolation; verify unit tests cover stored value, `en-US`, `de-AT`, `fr-FR, it` fallback to German, `fr-FR, en`, invalid stored value, and `{name}` replacement
- [x] 1.3 Implement `LocaleProvider` and `useI18n()` (context, React Aria `I18nProvider` with `de-DE`/`en-US`, `document.documentElement.lang` sync, guarded `localStorage` read/write under `tb.lang`) and replace the fixed `I18nProvider` in `App.tsx`; verify a unit test that switching updates `<html lang>` and persists the choice
- [x] 1.4 Extend `renderApp` with an optional language (default `de`) and clear `localStorage` between tests; verify the full existing test suite passes unchanged

## 2. Header and language switch

- [x] 2.1 Move `Layout.tsx` texts (brand subtitle, tab labels, navigation `aria-label`) to the catalogs; verify a test renders the app in English and finds the navigation and tabs by English accessible names
- [x] 2.2 Add the `DE | EN` `ToggleButtonGroup` to the header with per-button `lang` and accessible names and a translated group name; verify tests that the active language is marked selected, that switching on a filtered, paginated route list changes the text to English while the URL stays identical, and that the language persists across navigation into another view and a detail dialog
- [x] 2.3 Style the switch in `Layout.module.css` consistent with the header tabs; verify visually in `npm run dev` in both languages

## 3. Shared components and formatting

- [x] 3.1 Move texts of `StateViews.tsx` (loading, empty, error wrapper, retry), `Paginator.tsx`, `DetailPanel.tsx`, `DataTable.tsx` and `Badges.tsx` to the catalogs; verify component tests in English, including that a backend error detail appears unchanged inside the English error message
- [x] 3.2 Make `formatCount` take a locale and move `QUALITY_LABELS` to catalog keys with raw-value fallback; verify `format.test.ts` covers `2.769` (de) and `2,769` (en) and unknown quality values
- [x] 3.3 Pass the active locale to `BarChart` and rebuild the chart when it changes; verify a test that the chart is recreated with the new locale after switching

## 4. Views

- [x] 4.1 Extract texts of `GebieteView`, `GipfelListView` and `GipfelDetailPanel`; verify an English test for the area/summit drill-down, and that area and summit names from fixtures are unchanged
- [x] 4.2 Extract texts of `WegeView` and `WegDetailPanel`; verify an English test for filters, table headers and route detail, and that tags such as `Riss` stay untranslated
- [x] 4.3 Extract texts of `BegehungenView` and `BegehungDetailPanel`; verify an English test for filters, the attempt marker and the rope-team table accessible name
- [x] 4.4 Extract texts of `StatistikView`, including chart accessible names and summary labels; verify an English test of summary labels and localized counts
- [x] 4.5 Check that no German UI literals remain in `frontend/src/**/*.tsx` outside the catalogs and test fixtures (grep for umlauts and known German words); verify `npm run lint`, `npm run typecheck` and `npm test` pass

## 5. Documentation and integration

- [x] 5.1 Add an English glossary note and the "add a message" workflow (edit `de.ts`, then `en.ts`, typecheck) to `.github/development-journal.md`, and record D1/D5 as key decisions; verify the journal entries exist
- [x] 5.2 Add an `Added` entry for German/English UI with browser detection and runtime language switch to `CHANGELOG.md` under `Unreleased`; verify the entry is present
- [x] 5.3 Mention the language switch in `README.md` usage section; verify the text matches the implemented header
- [ ] 5.4 Manual check with `npm run build` and the backend serving the build: browser set to English, French and German; switch, reload, deep link in a new tab; verify behavior matches every scenario in `specs/ui-localization/spec.md`

## Workflow follow-up

- Archive the change with `/opsx:archive` after review and merge.
- Verify `openspec/specs/ui-localization/spec.md` exists after archive.
