# Spec Delta

## MODIFIED Requirements

### Requirement: SYSDBA credentials handling
The script SHALL use SYSDBA credentials without writing supplied passwords to plaintext files. It SHALL prefer nonempty `ISC_PASSWORD`, then nonempty `ISQL_PASSWORD`, and otherwise use `masterkey` without prompting for a password.

#### Scenario: Credentials in environment
- **WHEN** the environment variable `ISC_PASSWORD` (or `ISQL_PASSWORD`) has a nonempty value
- **THEN** the script SHALL use that value as the SYSDBA password without prompting

#### Scenario: Both password overrides provided
- **WHEN** `ISC_PASSWORD` and `ISQL_PASSWORD` both have nonempty values
- **THEN** the script SHALL use `ISC_PASSWORD` without prompting

#### Scenario: Credentials not in environment
- **WHEN** neither password environment variable has a nonempty value
- **THEN** the script SHALL use `SYSDBA/masterkey` without prompting for a password

#### Scenario: Empty primary override with nonempty fallback
- **WHEN** `ISC_PASSWORD` is empty and `ISQL_PASSWORD` has a nonempty value
- **THEN** the script SHALL use `ISQL_PASSWORD` without prompting

#### Scenario: Default credentials do not authenticate
- **WHEN** the default credentials are used and Firebird rejects the restore or backup operation
- **THEN** the script SHALL surface the existing gbak error output and exit with a non-zero status without retrying or prompting for another password
