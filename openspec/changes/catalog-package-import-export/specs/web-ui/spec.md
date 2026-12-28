# Spec Delta

## ADDED Requirements

### Requirement: Database view provides additive catalog package import
The Database view (`/datenbank`) SHALL include a dedicated Catalog Import section clearly separated from full-database SQLite Restore, explaining that import merges catalog data without replacing personal ascents or notes. Users SHALL select a `.tblight.json` or `.tblight.zip` file, pick a conflict mode (`add-only`, `fill-missing` default, `update-metadata`), run a dry-run preview before applying, and view localized DE/EN results.

#### Scenario: Preview before apply is enforced on the Database view
- **WHEN** a user selects a `.tblight.zip` or `.tblight.json` file in the Catalog Import section on `/datenbank`
- **THEN** the UI allows running a dry-run preview (`POST /api/catalog/import/preview`) and SHALL NOT apply changes to the database until a preview for the current file and conflict mode succeeds and the user explicitly confirms applying the import

#### Scenario: Changing file or conflict mode clears stale preview
- **WHEN** a user has previewed a catalog package and then selects a different file or changes the conflict mode
- **THEN** the UI clears the previous preview summary and requires a fresh preview before enabling the apply action

#### Scenario: Successful catalog import displays summary and refreshes views
- **WHEN** a user confirms applying a previewed catalog package and the backend returns HTTP 200
- **THEN** the UI displays the applied per-entity counts (and rolling `.previous` backup notice), resets the pending selection, and invalidates cached queries so hierarchy, route, statistics, and database status views reflect the imported catalog immediately

#### Scenario: Catalog import error preserves backend detail in active UI language
- **WHEN** preview or apply fails with an API validation, size, conflict, or schema error
- **THEN** the UI displays an accessible error alert in the active UI language (German or English) containing the backend error detail unchanged and keeps the workflow recoverable
