# Tasks

## 1. Area Search Placeholder Update

- [ ] 1.1 Update `gebiete.searchPlaceholder` in `frontend/src/i18n/de.ts` to `'Gebiet…'` and in `frontend/src/i18n/en.ts` to `'Area…'`; verify with `npm run typecheck` and `npm run lint` in `frontend/`.
- [ ] 1.2 Update `frontend/src/views/GebieteView.test.tsx` to assert the `'Gebiet…'` placeholder in German and `'Area…'` in English, then run `npm run test` and `npm run build` in `frontend/` and verify all tests pass and the build succeeds.
- [ ] 1.3 Remove the resolved `#15` legacy quirk entry from `.github/development-journal.md` and add a concise user-facing entry under `## [Unreleased]` in `CHANGELOG.md`; verify `git diff` reflects only the intended documentation updates.
