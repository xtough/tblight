# Spec Delta

## MODIFIED Requirements

### Requirement: Thin subcommand CLI for maintenance and Firebird 2.1 migration
The launcher SHALL expose self-describing `--help` documentation and subcommands (`serve`, `init`, `backup`, `catalog`, `bdb`, `clean`, `restore-fdb`, `migrate`, `validate`) that run the corresponding maintenance or Firebird 2.1 migration tools using the bundled Python runtime without coupling the web backend to migration code.

#### Scenario: Top-level and subcommand help output
- **WHEN** a user runs `tblight --help` or `tblight <subcommand> --help`
- **THEN** the CLI SHALL print usage and option descriptions, exit with status 0, and modify no files

#### Scenario: Maintenance subcommands inherit resolved database path
- **WHEN** a user runs `tblight init`, `tblight backup`, `tblight catalog`, `tblight bdb`, or `tblight clean` without specifying `--db` or `TB_DB_PATH`
- **THEN** the dispatched tool SHALL receive the launcher's resolved database path and return the tool's exact exit code

#### Scenario: Firebird 2.1 migration subcommands work with bundled Python only
- **WHEN** a user with Firebird 2.1 installed runs `tblight restore-fdb`, `tblight migrate`, or `tblight validate` from a packaged release without any separate system Python installed
- **THEN** the CLI SHALL execute the corresponding migration tool using the bundled Python runtime in an isolated subprocess, forwarding arguments and exit status while `app.py` remains strictly decoupled from migration modules

## ADDED Requirements

### Requirement: Bundled Brutscher DB connector across release targets
Every prebuilt Windows, Linux, and macOS release SHALL include the Brutscher DB connector and expose it through the existing launcher without requiring a separate system Python installation.

#### Scenario: Connector help works in an isolated release runtime
- **WHEN** the native release smoke checks run `tblight bdb --help` using the bundled runtime
- **THEN** the launcher prints connector usage, exits with status 0, and modifies no database or cache files
