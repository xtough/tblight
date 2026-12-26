# Spec Delta

## MODIFIED Requirements

### Requirement: Client-side routes resolve on direct access
The backend SHALL answer any `GET` request for a valid path outside `/api` within the frontend build directory that does not match a static asset with the UI application shell, so client-side routes can be opened directly. Out-of-root paths, paths with null bytes, and missing files under the static asset path SHALL receive HTTP 404.

#### Scenario: Deep link opened in a new tab
- **WHEN** a user opens a UI route such as `/wege?gebiet=12&page=3` directly in a new browser tab
- **THEN** the backend responds with the UI application shell and the UI renders that route with the encoded state

#### Scenario: Unknown API path is not masked
- **WHEN** a client requests a path under `/api` that does not exist
- **THEN** the backend responds with HTTP 404 in the API's JSON error format, not with the UI application shell

#### Scenario: Missing static asset is not masked
- **WHEN** a client requests a non-existent file under the static asset path, including via a normalized relative path such as `/foo/../assets/missing.js`
- **THEN** the backend responds with HTTP 404 instead of the UI application shell

#### Scenario: Path traversal and out-of-root static requests are rejected
- **WHEN** a client requests a path that escapes the frontend build directory (such as `/..%2F..%2Fapp.py`, a leading-slash path like `//etc/passwd`, a sibling-prefix directory outside the build root, or a symlink pointing outside the build root)
- **THEN** the backend responds with HTTP 404 without reading or serving files outside the frontend build directory

#### Scenario: Malformed static request with null byte is rejected cleanly
- **WHEN** a client requests a UI or static path containing an embedded null byte (`%00`)
- **THEN** the backend responds with HTTP 404 rather than HTTP 500
