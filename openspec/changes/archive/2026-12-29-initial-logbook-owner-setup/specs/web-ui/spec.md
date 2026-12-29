# Spec Delta

## ADDED Requirements

### Requirement: Initial logbook owner setup in the Persons view
When no logbook owner is resolved, `/personen` SHALL show an inline setup notice, a *"Set as logbook owner"* action in person detail to promote an existing person, and a *"Set as logbook owner"* checkbox in the `+ Person` form (checked by default only when no persons exist yet) that creates and promotes the person. Establishing the owner SHALL refresh all owner-scoped views without a page reload and hide setup controls once an owner exists.

#### Scenario: Promote an existing person to logbook owner
- **WHEN** a database has no logbook owner, a user selects an existing person on `/personen`, and clicks *"Set as logbook owner"*
- **THEN** the UI calls `POST /api/nutzer` with that person's ID, refreshes owner and logbook data without reloading, marks the person as the active owner and logbook user, enables owner-scoped controls, and hides the owner-setup notice and promote action

#### Scenario: Create and promote the first person in one step
- **WHEN** a database has zero persons and no logbook owner, a user opens `+ Person` on `/personen`, enters their name (leaving the pre-checked *"Set as logbook owner"* option enabled), and saves
- **THEN** the UI creates the person via `POST /api/personen`, promotes them via `POST /api/nutzer`, selects the new owner in the detail pane, and refreshes owner-scoped views

#### Scenario: Create a non-owner person when persons already exist in an ownerless database
- **WHEN** a database has existing persons but no logbook owner and a user opens `+ Person`
- **THEN** the *"Set as logbook owner"* checkbox defaults to unchecked, allowing the user to create a regular person without promoting them unless they opt in

#### Scenario: Handle promotion failure clearly without losing a created person
- **WHEN** promoting a person via `POST /api/nutzer` returns an error (such as HTTP 409 or 503)
- **THEN** the UI displays a localized error message containing the backend reason, keeps any newly created person saved, and does not leave the UI in a broken state

### Requirement: First-run ownerless discoverability across views and Database status
When the owner query succeeds with no resolved logbook owner, the application shell SHALL show a compact, non-blocking, session-dismissible notice linking to `/personen` on views other than `/personen`; it SHALL NOT appear while loading, on request errors, or once an owner exists. The Database view (`/datenbank`) status card SHALL display the active logbook owner's name or an unset indicator linking to `/personen`, localized in German and English.

#### Scenario: Show and dismiss ownerless notice outside the Persons view
- **WHEN** a user opens `/wege` (or another non-`/personen` tab) on a database with no logbook owner
- **THEN** the application shell displays a compact notice with a link to `/personen` and a dismiss button; dismissing hides the notice for the remainder of the SPA session, and navigating directly to `/personen` suppresses the global banner in favor of the view's inline notice

#### Scenario: Do not flash ownerless notice during loading, errors, or when an owner exists
- **WHEN** the owner endpoint is still loading, fails with an error, or returns a resolved owner
- **THEN** the global ownerless notice is not rendered

#### Scenario: Display active owner or setup link in Database status
- **WHEN** a user views the Database status card on `/datenbank` for an existing database
- **THEN** the status card displays the active logbook owner's name when an owner is resolved, or a localized unset status with a link to `/personen` when no owner exists
