# Proposal

## Why

In the *Gebiete & Gipfel* view, the search field placeholder currently says *"Gebiet oder Gipfel…"* (*"Area or summit…"*), promising summit search even though `filterGebiete()` matches area names only (a legacy quirk tracked in [#15](https://github.com/xtough/tblight/issues/15)). Updating the placeholder to match the actual area-only search removes the misleading UI cue while keeping instant client-side filtering and zero extra backend/network overhead (summit search is already available in the *Wege* view).

## What Changes

- Change the German area search placeholder (`gebiete.searchPlaceholder` in `frontend/src/i18n/de.ts`) from `'Gebiet oder Gipfel…'` to `'Gebiet…'`.
- Change the English area search placeholder (`gebiete.searchPlaceholder` in `frontend/src/i18n/en.ts`) from `'Area or summit…'` to `'Area…'`.
- Update frontend tests in `frontend/src/views/GebieteView.test.tsx` to verify the updated placeholder in both German and English.
- Remove the resolved [#15](https://github.com/xtough/tblight/issues/15) legacy quirk entry from `.github/development-journal.md` and record the fix in `CHANGELOG.md`.

## Capabilities

### New Capabilities

<!-- None -->

### Modified Capabilities

- `web-ui`: Clarify the `Area and summit browsing view` requirement so the area search field's placeholder reflects area-name-only filtering (matching its actual behavior) in all supported UI languages.

## Impact

- Affected frontend files: `frontend/src/i18n/de.ts`, `frontend/src/i18n/en.ts`, `frontend/src/views/GebieteView.test.tsx`.
- Affected docs: `.github/development-journal.md`, `CHANGELOG.md`.
- No backend, API, URL/router, or database changes.
