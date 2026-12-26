# Tasks

## 1. Branch Alignment (PR #50 / `alert-autofix-1`)

- [x] 1.1 Check out the existing `alert-autofix-1` branch tracking `origin/alert-autofix-1` (PR #50), verify `.github/workflows/ci.yml` has top-level `permissions: contents: read`, and confirm `git status` shows only the expected branch state and OpenSpec change files.

## 2. Harden Frontend Static-File Path Resolution (`app.py`)

- [x] 2.1 Update `frontend()` in `app.py` to reject embedded null bytes (`"\x00"`), validate lexical containment with `os.path.normpath(os.path.join(root, full_path))` against `root + os.sep` before any filesystem call, re-validate canonical containment after `os.path.realpath(candidate)`, and check missing assets against the normalized `assets/` prefix; verify existing SPA and API tests pass via `pytest test_app_api.py -v`.
- [x] 2.2 Add unit tests in `test_app_api.py` covering leading-slash absolute paths (`//etc/passwd`), sibling-prefix traversal (`../dist-secret/...`), embedded null bytes (`%00`), escaping symlinks inside `dist` (skipping symlink creation only if unprivileged OS raises `OSError`), and normalized missing asset paths (`/foo/../assets/missing.js`); verify the full test suite passes via `pytest -v`.
- [x] 2.3 Update `CHANGELOG.md` under `## [Unreleased]` -> `### Fixed` with a concise human-readable entry describing the static-file path hardening and CI workflow token permissions fix; verify `CHANGELOG.md` follows Keep a Changelog formatting.

## 3. Rebase, Push to PR #50, and Verify CodeQL Baseline

- [x] 3.1 Rebase `alert-autofix-1` linearly onto the latest `origin/main` (eliminating the merge commit `bf7649b`), run `pytest -v` to confirm all tests pass after rebase, push to `origin/alert-autofix-1` with `--force-with-lease`, and update PR #50 title/description to cover all 5 code-scanning alerts.
- [x] 3.2 Wait for PR #50 CI and GitHub CodeQL checks (`Analyze (actions)`, `Analyze (python)`, `Analyze (javascript-typescript)`, `CodeQL`, `test`, `frontend`) to complete via `gh pr checks 50 -R xtough/tblight` and confirm all checks pass with 0 findings.

## Workflow follow-up

- Archive the `fix-code-scanning-alerts` change (and sync the `web-ui` delta spec) after PR #50 review/CI passes, or before final merge per project workflow.
- Confirm all 5 alerts on `https://github.com/xtough/tblight/security/code-scanning` close to 0 open alerts once PR #50 is merged to `main`.
