# Contributing to Tourenbuch light

Thank you for your interest in contributing to **Tourenbuch light**. These guidelines help keep issues, discussions, and pull requests clear, focused, and easy to review.

## Ways to Contribute

- **Report bugs** with clear reproduction steps.
- **Suggest enhancements** or discuss architectural ideas before writing code.
- **Improve documentation** and test coverage.
- **Submit pull requests** for bug fixes, features, or maintenance tasks.

## Reporting Bugs

Before opening a new issue, please search existing issues to check whether the problem has already been reported.

When creating a bug report, include:

- A concise title and clear description of the problem.
- Steps to reproduce the issue, including expected vs. actual behavior.
- Environment details: Tourenbuch light version (`v1.x.y` prebuilt release or source checkout), operating system, Python/Node.js versions (if running from source), and whether you are running against a fresh database (`tblight.cmd` / `init_db.py`) or a migrated Tourenbuch VI database.
- Relevant error messages, logs, or API responses.

**Privacy note:** Do not attach personal `TB6.sqlite` files, Firebird `.FDB`/`.fbk` backups, or exports containing private climbing notes or personal data to public issues.

## Suggesting Enhancements

For new features or non-trivial changes, please open an issue first to discuss the motivation, scope, and design.

- **Tourenbuch light** values simplicity, low latency, and clean architecture over feature bloat.
- Significant changes and new capabilities follow the spec-driven OpenSpec workflow under `openspec/` before implementation.

## Pull Request Process

1. **Fork and create a branch** from `main` with a descriptive name (for example `fix/...`, `feat/...`, or `docs/...`).
2. **Set up your development environment** following [SETUP.md](SETUP.md) (Python 3.11+ and Node.js 24 LTS or newer; Firebird 2.1 client tools are only required for migration work).
3. **Develop against a disposable database** using `TB_DB_PATH` as described in [DEVELOPMENT.md](DEVELOPMENT.md). Never commit local database files (`TB6.sqlite`, `TB6DATENBANK.FDB`, backups) or generated artifacts (`frontend/dist/`, `frontend/src/api/openapi.generated.json`, `frontend/src/api/schema.generated.ts`).
4. **Respect project boundaries and conventions**:
   - Keep `TB6.sqlite` as the sole contract between the Firebird migration scripts and the runtime API/UI.
   - Keep code simple, readable, and consistent with the surrounding codebase, and add unit tests covering new behavior and edge cases.
   - Migration tooling must target Firebird 2.1 only and satisfy the fidelity gate in [MIGRATION_FIDELITY.md](MIGRATION_FIDELITY.md).
   - If you change API models or endpoints in `app.py` / `api_models.py`, regenerate and verify the frontend TypeScript contract via `npm run codegen` and `npm run typecheck`.
5. **Run all tests and checks locally** (the same checks run in `.github/workflows/ci.yml`):

   Backend (with the `tb` virtual environment activated):

   ```bash
   py -m pytest -v
   ```

   If you modified anything under `schema/`, also verify canonical schema and index parity:

   ```bash
   py -m pytest test_init_db.py -v
   ```

   Frontend (from `frontend/`):

   ```bash
   npm run codegen
   npm run typecheck
   npm run lint
   npm run test
   npm run build
   ```

   Confirm `git status` shows no untracked generated files.

6. **Update documentation** when changing user-facing behavior or developer workflows (`README.md`, `SETUP.md`, `DEVELOPMENT.md`, and `CHANGELOG.md` under `[Unreleased]`).
7. **Keep commits clean and open your pull request**:
   - Commit each logical step separately rather than batching unrelated changes.
   - Rebase your branch onto the latest `main`.
   - Explain what changed, why, and how it was tested, and reference any related issues (for example `Closes #123`).

## Community Expectations

Please be respectful, constructive, and direct in issues, pull requests, and reviews. Keep feedback focused on technical correctness, simplicity, and maintainability. All participation is governed by our [Code of Conduct](CODE_OF_CONDUCT.md).

## Documentation

- [README.md](README.md) — project overview, CLI reference, and feature documentation
- [SETUP.md](SETUP.md) — cross-platform environment setup and prerequisites
- [DEVELOPMENT.md](DEVELOPMENT.md) — local workflows, `TB_DB_PATH` testing, tests, and schema maintenance
- [MIGRATION_FIDELITY.md](MIGRATION_FIDELITY.md) — migration fidelity gate and validation checks
- [SECURITY.md](SECURITY.md) — private vulnerability reporting policy

## License

**Tourenbuch light** is licensed under the [BSD 3-Clause License](LICENSE). By submitting a contribution to this repository, you agree that your contribution will be licensed under the same [LICENSE](LICENSE).
