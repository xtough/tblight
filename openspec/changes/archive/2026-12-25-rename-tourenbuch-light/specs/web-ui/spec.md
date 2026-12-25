# Spec Delta

## ADDED Requirements

### Requirement: Application branding identifies the app as Tourenbuch light
The web UI and backend API metadata SHALL identify the application as `Tourenbuch light` in the browser document title, the main header brand heading across all UI languages, and the backend OpenAPI specification title.

#### Scenario: Browser tab and header show Tourenbuch light in German
- **WHEN** a user opens the application with the German UI active
- **THEN** the HTML document title is `Tourenbuch light` and the main header heading displays `Tourenbuch light` followed by the German subtitle `Klettertagebuch`

#### Scenario: Header keeps brand name in English
- **WHEN** a user switches the UI language to English
- **THEN** the main header heading displays `Tourenbuch light` followed by the English subtitle `Climbing logbook`

#### Scenario: Backend OpenAPI metadata reports Tourenbuch light
- **WHEN** a client requests `/openapi.json` from the backend
- **THEN** the returned OpenAPI document's `info.title` is `Tourenbuch light`
