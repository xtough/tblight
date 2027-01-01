# Spec Delta

## ADDED Requirements

### Requirement: Migration guides document default and custom credentials
Both end-user migration guides and the technical migration guide SHALL document `SYSDBA/masterkey` for unchanged installations, explicit overrides for changed passwords in restore and migration/validation, and credential guidance for readers prompted by older releases.

#### Scenario: Unchanged installation or older release
- **WHEN** a reader follows a migration guide on an unchanged Firebird installation
- **THEN** the guide states that restoration and migration use `SYSDBA/masterkey` by default and that a password prompt in an older release expects `masterkey` unless the installation password was changed

#### Scenario: Nondefault password
- **WHEN** a reader has changed the Firebird SYSDBA password
- **THEN** the guide explains restore's `ISC_PASSWORD` then `ISQL_PASSWORD` overrides and migration/validation's `TB_FIREBIRD_PASS` override with shell-appropriate examples using placeholders rather than real secrets

### Requirement: Migration guides provide platform-specific walkthroughs
Both end-user migration guides SHALL provide step-by-step packaged Windows and POSIX (macOS/Linux) workflows covering prerequisites, Firebird executable discovery, restoration, gated migration, optional cleanup, and resolved database locations. The technical guide SHALL provide usable Windows and POSIX source-checkout commands.

#### Scenario: Packaged POSIX migration
- **WHEN** a macOS or Linux reader opens either end-user migration guide
- **THEN** it supplies terminal commands using `tblight` or `./tblight`, explains a running Firebird 2.1 server plus `gbak` and Firebird `isql`, and warns about server filesystem permissions and explicit tool paths where required

#### Scenario: Packaged database output
- **WHEN** a reader follows packaged migration commands
- **THEN** the guide explains that migration writes to the resolved active database location, lists Windows/macOS/Linux default paths and portable/explicit overrides, and does not require copying a database from the release directory when migration already targeted the active location

#### Scenario: POSIX source checkout
- **WHEN** a contributor follows the technical guide on macOS or Linux
- **THEN** its source-checkout examples use `python` in the activated virtual environment or `python3` as appropriate rather than requiring the Windows `py` launcher

### Requirement: Migration compatibility claims distinguish history from tested support
Migration guides SHALL identify Firebird 2.1.7 on Windows as the tested path, label Firebird migration on macOS/Linux untested with confirmations/contributions welcome, cite Tourenbuch VI's original Firebird Embedded 1.5 backend, and explain current full-migration limitations without recommending unsupported Firebird versions.

#### Scenario: Reader considers Firebird 1.5
- **WHEN** a reader consults migration compatibility guidance
- **THEN** the guide links the original Tourenbuch VI technical-foundations page, states that original-backup restoration with Firebird 1.5 might be possible but is untested, and explains that the current full migration uses SQL unavailable in 1.5 and that 1.5 cannot open a restored ODS 11.1 database

#### Scenario: Reader considers POSIX Firebird
- **WHEN** a reader considers running Firebird migration on macOS or Linux
- **THEN** the guide describes it as potentially workable but untested, invites migration confirmations/contributions, and distinguishes normal packaged-app support from Firebird migration validation

#### Scenario: Reader selects migration tooling
- **WHEN** a reader follows the recommended migration workflow
- **THEN** the guide recommends Firebird 2.1.7 full server tooling and retains the current incompatibility warning for Firebird 3, 4, and 5 with ODS 11.x inputs
