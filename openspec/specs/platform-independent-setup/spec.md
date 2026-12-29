# platform-independent-setup

## Purpose
Define a platform-independent setup contract so repository workflows execute consistently across supported operating systems.

## Requirements

### Requirement: Cross-Platform Setup Contract
The system MUST provide a documented setup contract that supports repository workflows on Windows, macOS, and Linux without relying on machine-specific absolute paths.

#### Scenario: Fresh environment setup
- **WHEN** a contributor follows the documented setup steps in a clean environment
- **THEN** the required workflows MUST be executable using repository-local commands and documented environment variables only

### Requirement: Deterministic Path Resolution
The system MUST resolve project paths relative to repository context or explicit environment configuration, not hardcoded host paths.

#### Scenario: Repository relocation
- **WHEN** the repository is cloned to a different filesystem location on a supported platform
- **THEN** setup and workflow commands MUST resolve paths correctly without code edits

### Requirement: Setup Dependency Diagnostics
The system MUST provide preflight diagnostics that identify missing runtime dependencies and report actionable remediation guidance.

#### Scenario: Missing external dependency
- **WHEN** a required tool is unavailable in the current environment
- **THEN** the setup workflow MUST fail with a clear error message including the missing dependency and required configuration

#### Scenario: Missing or outdated Node.js
- **WHEN** the setup workflow runs and Node.js is not available or is older than the documented minimum version
- **THEN** the setup workflow MUST fail before installing frontend dependencies, naming Node.js, the detected version (if any), and the documented minimum version

### Requirement: Canonical Workflow Entry Points
The system MUST expose canonical commands for setup, migration, and validation that behave consistently across supported platforms.

#### Scenario: Command parity across platforms
- **WHEN** contributors run documented canonical commands on different supported operating systems
- **THEN** command outcomes and expected side effects MUST be equivalent for the same project state

### Requirement: Backward-Safe Transition
The system MUST define transition guidance so existing contributor workflows are not abruptly broken during setup standardization.

#### Scenario: Existing contributor update
- **WHEN** a contributor updates to the standardized setup workflow
- **THEN** migration guidance MUST describe compatibility behavior and required updates from previous setup expectations

### Requirement: Python Virtual Environment Bootstrap
The setup workflow MUST define a repository-local Python virtual environment bootstrap process that uses a documented environment name of `tb` and works consistently on Windows, macOS, and Linux.

#### Scenario: Create environment in fresh clone
- **WHEN** a contributor follows the documented setup steps in a fresh clone
- **THEN** a local Python virtual environment named `tb` MUST be created successfully using only documented commands

### Requirement: Runtime Dependency Installation Contract
The setup workflow MUST install all Python modules required for web app startup and import resolution, install all frontend dependencies, and produce the frontend build before runtime commands are executed.

#### Scenario: Missing dependency prevention
- **WHEN** a contributor completes the documented dependency installation steps
- **THEN** running the documented app startup command MUST NOT fail due to missing Python import modules

#### Scenario: UI available after setup
- **WHEN** a contributor completes the documented setup steps in a fresh clone and runs the documented app startup command
- **THEN** the web UI MUST be served without any additional manual build step

### Requirement: Requirements Freeze Reproducibility
The repository MUST provide a `requirements.txt` dependency snapshot generated from the prepared environment using `pip freeze` so setup can be reproduced on clean machines.

#### Scenario: Recreate environment from requirements
- **WHEN** a contributor creates a clean environment and installs dependencies from `requirements.txt`
- **THEN** the app startup dependency set MUST be reproducible without manual package discovery

### Requirement: Frontend Dependency Reproducibility
The repository MUST provide a committed frontend dependency lockfile. The setup workflow MUST install frontend dependencies strictly from it, failing if the lockfile and the dependency manifest disagree.

#### Scenario: Recreate frontend dependencies from lockfile
- **WHEN** a contributor runs the documented setup in a clean environment
- **THEN** the installed frontend dependency versions MUST match the committed lockfile exactly

#### Scenario: Lockfile out of sync
- **WHEN** the dependency manifest lists a dependency that the committed lockfile does not resolve
- **THEN** the setup workflow MUST fail with an error instead of silently updating the lockfile

### Requirement: Generated Build Output Excluded From Version Control
The repository MUST NOT contain generated frontend build output or installed frontend dependencies. The documented setup workflow MUST produce them locally.

#### Scenario: Clean working tree after build
- **WHEN** a contributor runs the documented setup and frontend build in a clean clone
- **THEN** the version control status MUST show no new untracked or modified files from build output or installed dependencies

### Requirement: Optional Firebird 2.1 prerequisite is scoped to Tourenbuch VI migration
Application setup (`SETUP.md`) SHALL require only Python 3.11+ and Node.js 24 LTS+ for source builds and runtime operation, and SHALL scope Firebird 2.1 client tools (`gbak`, `isql`) and `TB6DATENBANK.FDB` exclusively to the optional Tourenbuch VI migration workflow documented in `MIGRATION.md`.

#### Scenario: Source setup succeeds without Firebird installed
- **WHEN** a contributor sets up the project from source on a machine without Firebird 2.1 installed and initializes a fresh canonical database (`init_db.py`) or restores a SQLite backup
- **THEN** setup, tests, and local application startup complete without requiring Firebird tools or Firebird environment variables

#### Scenario: Migration documentation specifies Firebird 2.1 only
- **WHEN** a user or contributor consults `MIGRATION.md` to migrate a Tourenbuch VI backup
- **THEN** Firebird 2.1 prerequisites (`gbak`, `isql`), Firebird environment variables, and candidate-to-promotion commands are documented there rather than as mandatory steps in `SETUP.md`
