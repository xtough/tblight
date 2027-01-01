# Design

## Context

See `proposal.md` for motivation. `fdb_restore.py` currently resolves nonempty `ISC_PASSWORD`, then `ISQL_PASSWORD`, then calls `getpass`. `test_fdb_restore.py` explicitly tests this prompt. By contrast, `migrate_to_sqlite.py` and its validator already default to `SYSDBA/masterkey` through `TB_FIREBIRD_PASS`.

The packaged POSIX launcher already dispatches the same scripts with its bundled interpreter. `tblight.py` resolves the migration destination through explicit configuration, portable mode, and platform-specific user-data directories. Existing end-user migration pages are Windows-only and incorrectly assume the destination is in the release folder.

The linked original Tourenbuch VI page states Firebird Embedded 1.5. The current exporter and validator use `TRIM()`, introduced after 1.5; restored ODS 11.1 inputs also cannot be opened by 1.5. Historical origin is not evidence that the current migration pipeline works on that version.

## Goals / Non-Goals

**Goals:**

- Make the vanilla restore path noninteractive with respect to password entry while retaining established explicit override semantics.
- Keep the code change independent of runtime application modules and Firebird export/fidelity logic.
- Make platform examples match the existing packaged launcher and database-resolution behavior.

**Non-Goals:**

- Supporting Firebird 1.5 or newer Firebird SQL/ODS variants, adding a compatibility exporter, or weakening validation.
- Unifying all credential environment variables across existing scripts, adding automatic authentication retries, or introducing a new CLI password option.
- Certifying Firebird on modern macOS/Linux or ARM64 without real migration evidence, modifying installation/release infrastructure, or operating on a user's real database during tests.

## Decisions

### 1. Replace only the final password fallback

Keep the current two-variable resolution loop and return a locally defined `masterkey` default instead of calling `getpass`. Remove the unused import. Do not import migration modules merely to share a public default: the small constant is preferable to introducing coupling and import-time runtime configuration.

Empty strings continue to mean "no override"; nonempty passwords are not stripped or normalized. Keep existing gbak failure handling; authentication errors fail visibly without retry or a second prompt. Alternative: retaining an interactive default-aware prompt would still block the unchanged-installation workflow and does not satisfy the requested no-prompt default.

### 2. Preserve separate restore and export credential contracts

Restoration still uses `ISC_PASSWORD` then `ISQL_PASSWORD`. Export and validation still use `TB_FIREBIRD_PASS` or their existing CLI override. Document how to configure both stages with the same changed password using placeholder examples for PowerShell and bash/zsh. Do not silently add a third restore override or change precedence; that would enlarge compatibility scope.

### 3. Extend the existing guides instead of adding parallel manuals

Update `docs/en/migration.md`, `docs/de/migration.md`, and `MIGRATION.md`. Include numbered packaged POSIX steps, Firebird 2.1 full-server requirements, `TB_GBAK_PATH` and `TB_ISQL_PATH`, and explicit warnings to select Firebird's `isql` rather than an unrelated ODBC executable of the same name.

Explain that Firebird server access needs permission to traverse the source directory and read/write its database; do not recommend running the application as root or broadly relaxing home-directory permissions. Historical Firebird binaries may require a compatible OS/architecture; platform examples are conditional, not tested installation recipes. Use `tblight` for installed packages or `./tblight` in extracted packages, and `python` in an activated source virtual environment rather than `py` in POSIX examples.

List default database locations: Windows `%LOCALAPPDATA%\\TourenbuchLight`, macOS `~/Library/Application Support/TourenbuchLight`, Linux `${XDG_DATA_HOME:-$HOME/.local/share}/tourenbuch-light`. Explain portable precedence and `TB_DB_PATH`; no manual copy is needed when migration already targeted the active database. Validate before optional cleanup, since full-source fidelity checks expect legacy tables.

### 4. Separate tested support, plausible platform operation, and historical origin

Keep Firebird 2.1.7 on Windows as the tested migration recommendation. State that Firebird on macOS/Linux might work but has not been migration-tested, with confirmations/contributions welcome; successful app/launcher CI does not validate Firebird.

Cite `http://www.gipfelbuch.de/tourenbuch/` and its "Technische Grundlagen" section for Embedded 1.5. Say original-backup restoration using 1.5 might be possible but is untested; immediately explain that current full migration requires SQL not available in 1.5 and that 1.5 cannot open a database restored as ODS 11.1. Do not imply every original Tourenbuch VI database was already ODS 11.1. Do not recommend 1.5 tooling or alter `openspec/config.yaml`'s supported-version constraint. Supporting 1.5 end-to-end would be a separate change.

## Risks / Trade-offs

- [Nondefault installation now fails rather than prompting] -> Document both override contracts and preserve gbak's visible error/nonzero exit. Test no-prompt behavior explicitly.
- [Default password is insecure for exposed servers] -> Describe it as the unchanged-installation migration default only, not as advice to reset a secured server; supplied secrets are never written into examples or logs by this change.
- [POSIX walkthrough mistaken for certification] -> Place the untested warning beside prerequisites and commands, mention binary/permission limitations, and invite real migration confirmations.
- [Historical 1.5 statement mistaken for full compatibility] -> Keep the `TRIM()` and ODS limitations adjacent to the historical citation; do not add alternate-version commands.
- [Unit tests accidentally use real Firebird/database files] -> Use mocked password/input and gbak subprocess boundaries with temporary fixtures; report actual Firebird end-to-end testing as unavailable unless separately performed.

## Migration Plan

No database/schema migration or data changes are required. Implement and test the focused credential change, update the three guides plus changelog/journal, then verify documentation lint, links, build, and OpenSpec validation before PR publication. Review passing PR CI before syncing and archiving the completed change; push the archive commit and require passing checks for the new PR head before merging.

Rollback is a focused revert of this change's code/documentation commits, restoring the previous prompt contract if needed; no database rollback is involved. The existing candidate/fidelity/previous-database safeguards remain unchanged.
