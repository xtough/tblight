# Spec Delta

## MODIFIED Requirements

### Requirement: Setup Dependency Diagnostics
The system MUST provide preflight diagnostics that identify missing runtime dependencies and report actionable remediation guidance.

#### Scenario: Missing external dependency
- **WHEN** a required tool is unavailable in the current environment
- **THEN** the setup workflow MUST fail with a clear error message including the missing dependency and required configuration

#### Scenario: Missing or outdated Node.js
- **WHEN** the setup workflow runs and Node.js is not available or is older than the documented minimum version
- **THEN** the setup workflow MUST fail before installing frontend dependencies, naming Node.js, the detected version (if any), and the documented minimum version

### Requirement: Runtime Dependency Installation Contract
The setup workflow MUST install all Python modules required for web app startup and import resolution, install all frontend dependencies, and produce the frontend build before runtime commands are executed.

#### Scenario: Missing dependency prevention
- **WHEN** a contributor completes the documented dependency installation steps
- **THEN** running the documented app startup command MUST NOT fail due to missing Python import modules

#### Scenario: UI available after setup
- **WHEN** a contributor completes the documented setup steps in a fresh clone and runs the documented app startup command
- **THEN** the web UI MUST be served without any additional manual build step

## ADDED Requirements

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
