# Design

## Context

- UI text is inline German in components and views (`Layout.tsx` tabs and
  `aria-label`, `StateViews.tsx` messages, `QUALITY_LABELS` in `domain/format.ts`,
  filter labels and table headers in each view).
- The locale is pinned to `de-DE` in three places: `<I18nProvider locale="de-DE">` in
  `App.tsx`, `formatCount()` in `domain/format.ts`, and `locale` in `BarChart.tsx`.
  `index.html` declares `lang="de"`.
- React Aria Components is already the widget library. It provides `I18nProvider`,
  `useLocale`, `ToggleButtonGroup`/`ToggleButton`, and localizes its own built-in strings.
- Tests query elements by German text and accessible names.
- Requirements: see `specs/ui-localization/spec.md`.

## Goals / Non-Goals

**Goals:**
- One place that owns the active language and feeds both our messages and React Aria.
- Compile-time guarantee that every language has every message.
- Zero new runtime dependencies, synchronous rendering (no loading step for text).

**Non-Goals:**
- More than two languages, right-to-left support, or translator tooling (PO/XLIFF files).
- Translating database content or backend error details; translating route paths.
- Changing date display: dates are shown as ISO `YYYY-MM-DD`, which is
  language-neutral, and stay that way in this change.
- Backend `Accept-Language` handling; the backend stays language-agnostic.

## Decisions

### D1: Typed TypeScript catalogs instead of an i18n library

`src/i18n/de.ts` is the source catalog, a flat object of dotted keys
(`'nav.wege': 'Wege'`, `'error.retry': 'Erneut versuchen'`) declared `as const`.
`src/i18n/en.ts` is typed `Record<MessageKey, string>` with
`type MessageKey = keyof typeof de`, so `tsc` (already run as `npm run typecheck` and in CI)
fails on missing, extra or misspelled keys.

Interpolation is a minimal `{name}` placeholder replacement in `t(key, vars)`. Plurals, if a
message needs them, use separate keys selected via `Intl.PluralRules` in the caller; no
ICU MessageFormat parser.

Alternatives considered:
- **react-i18next / i18next**: de-facto standard, but ~15 kB plus a language-detector
  plugin, runtime key lookup without types unless extra setup, and async init we do not
  need for two bundled languages.
- **react-intl (FormatJS)**: full ICU MessageFormat; larger runtime and unnecessary for
  our messages.
- **Lingui**: tiny runtime with compile-time macros, but adds a Babel macro and an
  extraction CLI to the build. Worth reconsidering only if we grow beyond a few languages
  or need translator workflows; the dotted keys make such a migration mechanical.
- **`@internationalized/string`** (already a transitive dependency of React Aria): would
  work, but it is not a direct dependency and its API adds little over a typed object
  lookup for our needs.

### D2: Both catalogs bundled statically

Both catalogs are imported eagerly. Their combined size is a few kB, so lazy loading would
add an async state and a flash of untranslated text for no measurable gain. This also
keeps the offline requirement trivially satisfied.

### D3: A single `LocaleProvider` owns the language

```
LocaleProvider (state: 'de' | 'en')
   |-- React context: { lang, locale, setLang, t }   (default: German, no-op setLang)
   |-- <I18nProvider locale={lang === 'de' ? 'de-DE' : 'en-US'}>   (React Aria widgets)
   |-- effect: document.documentElement.lang = lang
   +-- setLang: writes localStorage, updates state
```

- Components call `useI18n()` for `t` and `locale`. The context default is German, so
  components rendered without the provider (isolated component tests) behave as before.
  React Aria's `useLocale()` is not used for this, because without a provider it falls
  back to the browser locale instead of German.
- Formatting helpers that need a locale take it as a parameter (`formatCount(n, locale)`),
  so `domain/format.ts` stays pure and unit-testable.
- `BarChart` reads the locale via `useI18n()` and includes it in its effect dependencies,
  so the chart is rebuilt with the new locale on switch.
- Value-label maps defined in the UI (e.g. route quality) become catalog keys
  (`'quality.2': 'sehr gut'`); unknown values still fall back to the raw value.

Alternative: storing the language in the router search params. Rejected because the spec
keeps URLs language-independent, and it would add a parameter to every link.

### D4: Initial language resolution is a pure function

```
resolveInitialLang(stored: string | null, preferred: readonly string[]): 'de' | 'en'
  stored is 'de' | 'en'                  --> stored
  first p in preferred with primary
  subtag 'de' or 'en' (case-insensitive) --> that
  otherwise                              --> 'de'
```

Called once at provider initialization with `localStorage.getItem('tb.lang')` (guarded
against storage exceptions) and `navigator.languages`. Being pure, it is covered by unit
tests for all spec scenarios without a DOM.

The provider does not follow later `languagechange` events of the browser; the language
only changes through the switch. This avoids the UI changing language under the user.

### D5: Language switch as text buttons, not flags

A `ToggleButtonGroup` with `selectionMode="single"` and `disallowEmptySelection` in the
header, containing `DE` and `EN` toggle buttons. React Aria exposes it as a radio group,
so the active language is announced as checked. Each button carries `lang` and an
accessible name in its own language ("Deutsch", "English"); the group has a translated
accessible name. Detail panels are modal, so the switch is only reachable on the main
screen; this is intended.

Flags were rejected: Windows does not render flag emoji (shows letter pairs instead),
SVG flags would need bundling, and flags denote countries, not languages (German is spoken
in DE/AT/CH; English has no single flag).

### D6: Tests pin German by default

The test render helper (`renderApp`) passes an initial language of `de` to the provider
(`App` prop `lang`, forwarded as `initialLang`), and the test setup clears `localStorage`
after each test, so existing German text queries stay unchanged. New tests render with `en` or exercise the switch.

## Risks / Trade-offs

- [Hard-coded strings slip through during extraction] → Extraction is done view by view
  with the English test for that view asserting English accessible names; review for
  remaining German literals in `.tsx` files as part of each task.
- [English UI mixes in German database content] → Accepted and specified
  (`Database content is not translated`); column labels make the context clear.
- [Custom solution lacks features of a library (ICU plurals, extraction)] → Acceptable for
  two languages and a few hundred messages; keys are library-compatible for a later
  migration.
- [Domain term translations are inconsistent] → English catalog follows the project
  glossary (Gebiet = area, Gipfel = summit, Weg = route, Begehung = ascent,
  Seilschaft = rope team).

## Migration Plan

Frontend-only change, shipped with the next build. No data, schema or API migration. A
stored language value from a later version that is not recognized falls back to browser
detection, so rollback is safe.
