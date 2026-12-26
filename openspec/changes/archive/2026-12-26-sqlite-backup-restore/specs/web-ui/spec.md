# Spec Delta

## ADDED Requirements

### Requirement: Database backup and restore view
The UI SHALL provide a dedicated Database view at `/datenbank`, reachable from a top-level navigation tab in the main header in both German (*Datenbank*) and English (*Database*). The view SHALL display active database status (including rolling rollback availability), allow downloading a full online backup as `.sqlite.zip` or `.sqlite`, and allow restoring a full database backup with explicit replacement confirmation.

#### Scenario: Navigate to the Database view in German and English
- **WHEN** a user clicks the *Datenbank* tab in German (or *Database* in English) or opens `/datenbank` directly
- **THEN** the UI navigates to `/datenbank`, marks the Database tab as active, and displays the current database metadata, backup download controls, and restore section in the active UI language

#### Scenario: Download a full database backup from the UI
- **WHEN** a user triggers a backup download in `.sqlite.zip` or `.sqlite` format from `/datenbank`
- **THEN** the UI initiates a download from the backend backup endpoint in the selected format without navigating away from the view

#### Scenario: Require explicit confirmation before full-database restore
- **WHEN** a user selects a `.sqlite` or `.sqlite.zip` file to restore in `/datenbank`
- **THEN** the UI SHALL NOT upload or replace the database until the user explicitly confirms in a warning step stating that the entire database (catalog and all personal ascents, rope teams, persons, and notes) will be replaced and the previous database saved as `.previous`

#### Scenario: Successful restore refreshes application data
- **WHEN** a user confirms restoring a valid backup file and the backend succeeds
- **THEN** the UI displays a confirmation summary of the restored database and invalidates cached logbook queries so all other views reflect the restored data immediately

#### Scenario: Failed restore shows backend validation error clearly
- **WHEN** a user confirms restoring an invalid or corrupted backup file and the backend returns an error detail
- **THEN** the UI displays an error message in the active UI language containing the backend's validation detail unchanged and keeps the restore workflow recoverable
