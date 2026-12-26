# Design

## Context

See `proposal.md` for motivation and the 5-alert CodeQL baseline on `main`.

The backend serves the Vite-built React SPA from a single catch-all route `frontend(full_path: str)` in `app.py` (`GET /{full_path:path}`). Several constraints shape the handler:
- `get_frontend_dist()` resolves the frontend build directory dynamically per request so unit tests can point `app.state.frontend_dist` at temporary directories and missing builds return HTTP `503` with build instructions rather than crashing at import/mount time.
- Files under `<dist>/assets/` receive `Cache-Control: public, max-age=31536000, immutable`; root-level static files (e.g. `favicon.svg`) and `index.html` receive `Cache-Control: no-cache`.
- Non-existent paths under `/assets/` and any out-of-root path must return HTTP `404`, while client-side routes (e.g. `/wege`, `/datenbank`) fall back to `index.html`.
- In the current implementation, `(root / full_path).resolve()` executes a filesystem syscall before containment is verified (allowing leading-slash paths like `//etc/passwd` to discard `root` during `Path.__truediv__`), and CodeQL's `py/path-injection` query does not treat `Path.is_relative_to()` as a sanitizer barrier, producing alerts on `.resolve()`, `.is_file()`, and `FileResponse(...)`.
- In `.github/workflows/ci.yml`, PR #50 (`alert-autofix-1`, commit `cc47a29`) already adds top-level `permissions: contents: read`, which clears both `actions/missing-workflow-permissions` alerts.

## Goals / Non-Goals

**Goals:**
- Reduce GitHub CodeQL code-scanning alerts on `main` from 5 to 0 (`actions` + `python` + `javascript-typescript`).
- Validate and lexically contain untrusted request paths before any filesystem access (`realpath`, `isfile`, `FileResponse`).
- Defend against lexical traversal (`..`), leading-slash absolute paths (`//...`), sibling-directory prefix collisions (`/dist-secret`), escaping symlinks, and embedded null bytes (`%00`) with HTTP `404`.
- Keep per-request overhead O(1) with no directory walking or extra in-memory caches.

**Non-Goals:**
- Replacing the catch-all SPA handler with a separate reverse proxy or static-file server.
- Adding ETag/304 negotiation or changing `Cache-Control` policies.
- Changing any `/api/*` endpoint, migration module, or database schema.

## Decisions

### Decision 1: Two-stage `os.path.normpath` + `startswith(root + os.sep)` guard followed by `os.path.realpath` check

Validate `full_path` in `frontend()` using pure lexical normalization first, then canonical symlink verification:

1. Reject `"\x00" in full_path` immediately with HTTP `404`.
2. Compute `root = os.path.realpath(dist)` and `root_prefix = root + os.sep`.
3. Compute `candidate = os.path.normpath(os.path.join(root, full_path))` (pure string operation, no filesystem I/O).
   - If `full_path` starts with `/` (e.g. `//etc/passwd` -> `full_path = "/etc/passwd"`), `os.path.join` yields `"/etc/passwd"`, which fails `candidate.startswith(root_prefix)` and returns `404`.
   - Appending `os.sep` to `root` prevents sibling-prefix bypasses (e.g. `/tmp/dist-secret/x` does not start with `/tmp/dist/`).
   - This `os.path.normpath(...)` + `.startswith(root_prefix)` check is CodeQL's recognized `py/path-injection` sanitizer barrier, so `candidate` is untainted for all downstream operations.
4. Compute `resolved = os.path.realpath(candidate)` and verify `resolved.startswith(root_prefix)` (returns `404` on failure). This blocks symlinks placed inside `dist` that point outside `dist`.
5. Compute `assets_prefix = os.path.join(root, "assets") + os.sep`:
   - If `os.path.isfile(resolved)`: return `FileResponse(resolved, headers=IMMUTABLE_CACHE if resolved.startswith(assets_prefix) else NO_CACHE)`.
   - If `resolved.startswith(assets_prefix)`: raise HTTP `404` (covers both `/assets/missing.js` and normalized paths such as `/foo/../assets/missing.js`).
   - Otherwise fall through and serve `FileResponse(os.path.join(root, "index.html"), headers=NO_CACHE)`.

**Alternatives considered:**
- *Starlette `StaticFiles` (`starlette.staticfiles.StaticFiles`)*: Already in `requirements.txt`, handles null bytes and `follow_symlink=False`, but does not natively support dynamic `app.state.frontend_dist`, HTTP `503` missing-build responses, per-subdirectory `Cache-Control` headers, or SPA `index.html` fallback. Wrapping it would add indirection without removing the custom route logic.
- *Directory-walk allowlist (`{rel_posix: Path}`)*: Eliminates user strings from all path APIs, but still needs lexical path normalization to distinguish traversal (`404`) from client-side SPA routes (`200 index.html`), and requires either per-request directory walking or cache invalidation when `dist` changes.

### Decision 2: Keep top-level `permissions: contents: read` in `.github/workflows/ci.yml`

Both `test` and `frontend` jobs only need repository read access (`actions/checkout@v7`, dependency install, lint/test/build, `git status`). Setting `permissions: contents: read` at the workflow root applies least privilege uniformly across all jobs and already passes `Analyze (actions)` with 0 alerts on PR #50.

### Decision 3: Consolidate on `alert-autofix-1` (PR #50) and rebase linearly onto `main`

Add the `app.py`, `test_app_api.py`, and `CHANGELOG.md` commits on `alert-autofix-1`, rebase the branch onto `origin/main` to remove the intermediate merge commit `bf7649b`, push with `--force-with-lease`, and verify that all PR #50 CI and CodeQL checks (`actions`, `python`, `javascript-typescript`) pass with 0 findings.

## Risks / Trade-offs

- **Risk**: `full_path = "."` normalizes to `root` itself (without trailing `os.sep`), so `candidate.startswith(root_prefix)` returns `False` and yields HTTP `404` instead of falling back to `index.html`. -> **Mitigation**: No valid SPA route is `/.`, and returning `404` for a dot-segment root probe is safer and consistent with rejecting dot-segment traversal.
- **Risk**: Symlink test in `test_app_api.py` on Windows without Developer Mode / symlink privilege may raise `OSError`. -> **Mitigation**: Follow pytest best practice and `pytest.skip` the symlink creation test only if `os.symlink` raises `OSError` on unprivileged Windows environments, while running unconditionally on Linux CI (`ubuntu-latest`).
- **Risk**: Rewriting `alert-autofix-1` history via rebase requires `git push --force-with-lease`. -> **Mitigation**: PR #50 is a single-author draft/autofix branch with no external reviewers' commits; `--force-with-lease` guards against unexpected remote updates.
