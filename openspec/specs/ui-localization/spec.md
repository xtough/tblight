# ui-localization Specification

## Purpose

Lets users read the browser UI in German or English, chosen automatically from the browser
or switched at runtime, while database content is always shown as stored.

## Requirements

### Requirement: UI text is available in German and English
The UI SHALL present all of its own text in the active language, either German or English.
This covers navigation, headings, labels, buttons, placeholders, empty, loading and error
messages, accessible names, and value labels defined by the UI itself.

#### Scenario: English UI
- **WHEN** the active language is English and a user opens each view and a detail panel of each kind
- **THEN** all UI-defined text, including accessible names of navigation, tables and dialogs, is English

#### Scenario: German UI
- **WHEN** the active language is German and a user opens each view and a detail panel of each kind
- **THEN** all UI-defined text, including accessible names of navigation, tables and dialogs, is German

### Requirement: Initial language follows the browser
Without a remembered choice, the UI SHALL pick the first of the browser's preferred
languages that is German or English, matching by primary language subtag. If none matches,
the UI SHALL use German.

#### Scenario: English browser
- **WHEN** a user without a remembered choice opens the UI with preferred languages `en-US, de`
- **THEN** the UI is shown in English

#### Scenario: Regional German variant
- **WHEN** a user without a remembered choice opens the UI with preferred languages `de-AT`
- **THEN** the UI is shown in German

#### Scenario: Unsupported browser language
- **WHEN** a user without a remembered choice opens the UI with preferred languages `fr-FR, it`
- **THEN** the UI is shown in German

#### Scenario: Later supported preference wins over fallback
- **WHEN** a user without a remembered choice opens the UI with preferred languages `fr-FR, en`
- **THEN** the UI is shown in English

### Requirement: Language can be switched at runtime
The UI SHALL offer a language switch in the header of the main screen, visible in every
view, with one text button per language. Selecting a language SHALL change all UI text
immediately without a page reload and without changing the URL, filters, or pagination.
The language then applies to all further navigation. Modal dialogs do not offer a switch.

#### Scenario: Switch on a filtered, paginated list
- **WHEN** a user on page 3 of a route list filtered by area selects English in the language switch
- **THEN** the UI text changes to English, the URL is unchanged, and the same filters and page remain shown

#### Scenario: Language applies to further navigation
- **WHEN** a user selects English and then navigates to another view and opens a detail dialog
- **THEN** the other view and the dialog are shown in English

#### Scenario: Active language is indicated
- **WHEN** the UI is shown in German
- **THEN** the German button of the language switch is marked as selected, also for assistive technology

### Requirement: Language choice is remembered
The UI SHALL remember a language selected through the switch in the browser and use it on
later visits in that browser, taking precedence over the browser's preferred languages.

#### Scenario: Choice survives reload
- **WHEN** a user with German browser preferences selects English and reloads the page
- **THEN** the UI is shown in English

#### Scenario: Unreadable stored value
- **WHEN** the remembered value is missing or not a supported language
- **THEN** the UI picks the language from the browser preferences as if no choice had been made

### Requirement: Locale-dependent formatting follows the UI language
The UI SHALL format numbers, including counts and chart axis values, according to the
active language, and SHALL declare the active language as the document language.

#### Scenario: Number formatting
- **WHEN** the statistics view shows an ascent count of 2769
- **THEN** it is shown as `2.769` in German and as `2,769` in English

#### Scenario: Document language
- **WHEN** a user switches from German to English
- **THEN** the document language attribute changes from `de` to `en`

### Requirement: Database content is not translated
The UI SHALL show values that come from the database, such as names, tag abbreviations,
grades, styles, and notes, exactly as stored in either language. Error details returned by
the backend SHALL be shown unchanged inside a UI-language message.

#### Scenario: Names and tags unchanged in English
- **WHEN** the active language is English and a route with the character tag `Riss` is shown
- **THEN** the tag reads `Riss`, while its column label is English

#### Scenario: Backend error detail
- **WHEN** an API request fails and the backend returns an error detail
- **THEN** the UI shows a message in the active language that contains the backend's detail text unchanged

### Requirement: URLs are language-independent
The UI SHALL NOT encode the language in the URL. The same URL SHALL show the same view
and state in either language.

#### Scenario: Shared link keeps the recipient's language
- **WHEN** a user with English active copies the URL of a route detail and a user with German active opens it
- **THEN** the second user sees the same route detail in German
