# Proposal

## Why

Restoring a Tourenbuch VI backup unexpectedly prompts for a password on an unchanged Firebird installation, although the subsequent migration already defaults to `SYSDBA/masterkey`. The migration guides also omit packaged macOS/Linux steps and conflate the original Firebird 1.5 backend with the tested Firebird 2.1 migration path.

## What Changes

- Default `restore-fdb` to `SYSDBA/masterkey` without a password prompt when neither existing password environment override has a nonempty value; preserve override precedence and existing backup-selection/overwrite prompts.
- Document defaults, explicit changed-password configuration for both restore and migration, and what to enter if an older release prompts.
- Add step-by-step packaged macOS/Linux migration instructions alongside Windows instructions in both end-user languages, with corresponding source-checkout commands in the technical guide.
- Clearly label Firebird migration on macOS/Linux as untested and invite confirmations/contributions; keep Firebird 2.1.7 as the tested version rather than implying platform validation from launcher tests.
- Cite Tourenbuch VI's original Firebird Embedded 1.5 backend, distinguish possible original-backup restoration from full migration, and explain the current `TRIM()`/database-format compatibility limits instead of claiming Firebird 1.5 full migration might work unchanged.
- Correct database-location guidance: packaged migration writes to the resolved active database location by default, not necessarily beside the launcher.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `fdb-restore`: Replace the no-override secure-password prompt with the vanilla-installation default while retaining environment overrides.
- `documentation`: Require bilingual Windows/macOS/Linux migration walkthroughs with accurate credential, compatibility, testing-status, and output-location guidance.

## Impact

- Implementation: `fdb_restore.py` and `test_fdb_restore.py`; no runtime/backend coupling, new dependencies, schema changes, SQL compatibility backend, or fidelity-gate changes.
- Documentation: `docs/en/migration.md`, `docs/de/migration.md`, `MIGRATION.md`, a user-facing changelog entry, and a development-journal decision recording the intentional credential default and compatibility boundary.
- Existing `ISC_PASSWORD` then `ISQL_PASSWORD` precedence remains intact; migration/validation retain `TB_FIREBIRD_PASS` and their existing defaults. Scripts requiring nondefault credentials must configure both stages explicitly.
- Delivery after separate apply authorization: focused implementation commits, PR CI, reviewed spec sync/archive, another passing PR CI run, and merge. Planning alone does not execute these later phases.
