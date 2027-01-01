# Tasks

## 1. Default restoration credentials

- [x] 1.1 Replace the final password prompt in `fdb_restore.py` with the `masterkey` default and remove the unused `getpass` import, preserving nonempty `ISC_PASSWORD` then `ISQL_PASSWORD` precedence and all unrelated prompts; verify absent/empty overrides, each override, both overrides, and unchanged nonempty password values with `test_fdb_restore.py` unit tests that fail on unexpected input.
- [x] 1.2 Add mocked restore/backup subprocess tests proving the resolved default reaches gbak and authentication failures preserve error output/nonzero exit without retry or password prompting; verify the focused restore suite passes using temporary fixtures without real Firebird/database access.
- [x] 1.3 Update credential sections in `docs/en/migration.md`, `docs/de/migration.md`, and `MIGRATION.md` for `SYSDBA/masterkey`, older-release prompts, and custom-password configuration for both restore and migration/validation; verify examples match existing variable contracts and pass documentation Markdown linting.
- [x] 1.4 Add the user-facing credential-fix changelog entry and record the intentional no-prompt default, preserved override contracts, and compatibility limits in `.github/development-journal.md`; verify the entries describe observable behavior and no unrelated code, schema, or runtime coupling changed.

## 2. Platform and compatibility migration guidance

- [ ] 2.1 Extend both end-user migration pages with Windows and numbered POSIX packaged steps, required running Firebird 2.1 server/tools, explicit `TB_GBAK_PATH`/`TB_ISQL_PATH` discovery, Firebird-versus-ODBC `isql` clarification, server filesystem permissions, and correct active/portable/explicit database locations; verify both languages cover every platform-walkthrough scenario and pass `npm run lint`, `npm run check-links`, and `npm run build` from `docs/`.
- [ ] 2.2 Update `MIGRATION.md` with shell-specific Windows/POSIX source commands using the appropriate interpreter and consistent packaged output-location guidance; verify examples preserve restore -> migrate/fidelity validation -> optional cleanup order and pass the documentation checks.
- [ ] 2.3 Add consistent compatibility notes to all three migration guides: tested Firebird 2.1.7 on Windows, untested macOS/Linux Firebird with confirmations/contributions welcome, original Embedded 1.5 citation and possible untested original-backup restoration, and current `TRIM()`/ODS limitations excluding full 1.5 migration; verify no unsupported-version commands or certification claims are introduced and document the expanded guides in the changelog.

## 3. Integrated verification

- [ ] 3.1 Run the full isolated Python test suite, documentation lint/link/build checks, `openspec validate fix-restore-fdb-default-password --strict`, and `git diff --check`; verify all required local checks pass, record any real-Firebird testing limitations, and confirm no real database or generated artifacts enter the commits.

## Workflow follow-up

- After the proposal is presented, wait for a separate apply request before implementation.
- Commit logical implementation steps separately, rebase onto latest `origin/main`, push the feature branch, and create the PR as `xtough` with a clear test summary and Firebird verification limits.
- Wait for all applicable PR checks to pass for the implementation head before invoking archive with spec sync; follow the archive workflow's required sync assessment/confirmation.
- Sync both delta capabilities, validate the main specs while preserving unrelated requirements and existing Purpose sections, and archive the completed change.
- Commit and push the synced archive, require passing checks for the new PR head, then merge the PR as authorized; do not bypass failed or pending checks.
