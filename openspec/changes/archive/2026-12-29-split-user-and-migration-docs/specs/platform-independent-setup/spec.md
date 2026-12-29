# Spec Delta

## ADDED Requirements

### Requirement: Optional Firebird 2.1 prerequisite is scoped to Tourenbuch VI migration
Application setup (`SETUP.md`) SHALL require only Python 3.11+ and Node.js 24 LTS+ for source builds and runtime operation, and SHALL scope Firebird 2.1 client tools (`gbak`, `isql`) and `TB6DATENBANK.FDB` exclusively to the optional Tourenbuch VI migration workflow documented in `MIGRATION.md`.

#### Scenario: Source setup succeeds without Firebird installed
- **WHEN** a contributor sets up the project from source on a machine without Firebird 2.1 installed and initializes a fresh canonical database (`init_db.py`) or restores a SQLite backup
- **THEN** setup, tests, and local application startup complete without requiring Firebird tools or Firebird environment variables

#### Scenario: Migration documentation specifies Firebird 2.1 only
- **WHEN** a user or contributor consults `MIGRATION.md` to migrate a Tourenbuch VI backup
- **THEN** Firebird 2.1 prerequisites (`gbak`, `isql`), Firebird environment variables, and candidate-to-promotion commands are documented there rather than as mandatory steps in `SETUP.md`
