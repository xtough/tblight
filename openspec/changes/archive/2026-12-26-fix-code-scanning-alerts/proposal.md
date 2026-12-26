# Proposal

## Why

GitHub CodeQL currently reports 5 open code-scanning alerts on `main`: 2 medium-severity workflow permission alerts in `.github/workflows/ci.yml` (already addressed on PR #50 / `alert-autofix-1`) and 3 high-severity `py/path-injection` alerts in `app.py`'s SPA static-file handler (`frontend()`). Resolving the remaining path-handling alerts on the same branch reduces the repository's code-scanning baseline to 0 findings and hardens static-file serving against absolute-path, sibling-prefix, symlink-escape, and null-byte edge cases.

## What Changes

- Harden the backend SPA/static file route (`GET /{full_path:path}` in `app.py`) so untrusted request paths are lexically normalized and verified to remain strictly inside the resolved frontend build root before any filesystem access (`realpath`, `isfile`, or `FileResponse`), followed by a post-`realpath` containment check to block escaping symlinks.
- Reject embedded null bytes (`%00`) and any out-of-root path (traversal segments, leading slashes such as `//etc/passwd`, sibling directory prefixes, or escaping symlinks) with HTTP `404` instead of probing host paths or raising HTTP `500`.
- Evaluate the missing-asset `404` rule against the normalized path under `assets/` rather than only the raw `full_path` prefix.
- Retain and consolidate the least-privilege top-level `permissions: contents: read` fix in `.github/workflows/ci.yml` already present on `alert-autofix-1` (PR #50), rebase the branch linearly onto `main`, and update PR #50 metadata to cover all 5 alerts.
- Add unit tests in `test_app_api.py` covering double-slash absolute paths, sibling-prefix paths, embedded null bytes, escaping symlinks, and normalized missing asset paths.

## Capabilities

### New Capabilities

<!-- None -->

### Modified Capabilities

- `web-ui`: Clarify and harden observable HTTP `404` rejection rules for static-file requests that attempt to escape the frontend build directory, contain null bytes, or resolve to a missing file under the static asset path.

## Impact

- **Backend**: `app.py` (`frontend()` catch-all route) — no change to valid SPA routes, existing static assets, cache headers (`immutable` under `assets/`, `no-cache` elsewhere), or `/api` routing.
- **CI**: `.github/workflows/ci.yml` (already updated on `alert-autofix-1` with top-level `permissions: contents: read`).
- **Tests**: `test_app_api.py` — expanded static-serving security edge-case tests.
- **Docs**: `CHANGELOG.md` entry under `Fixed`.
- **Dependencies / Database**: None.
