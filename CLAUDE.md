# CLAUDE.md

## Project Purpose

**Tourenbuch light** is a standalone, offline-ready, SQLite-backed web climbing logbook inspired by *Tourenbuch VI* (2012) by Iven Eissner. Users start fresh on a canonical 47-table SQLite database (`TB6.sqlite`) — either via the prebuilt Windows 11 release (`tblight.cmd`) or from source (`init_db.py`) — optionally import sanitized `.tblight.zip` area catalog packages (such as *Sächsische Schweiz*), and back up/restore directly in the web UI. Migrating legacy Tourenbuch VI Firebird 2.1 backups is supported through a strictly decoupled optional migration pipeline.

## Repository Structure

| Path | Responsibility |
| --- | --- |
| `app.py`, `api_models.py` | FastAPI backend (read/write `/api/*`, OpenAPI source of truth, SPA static serving) |
| `tblight.py` | Unified subcommand CLI (`serve`, `init`, `backup`, `catalog`, `bdb`, `clean`, migration wrappers) |
| `init_db.py`, `clean_db.py`, `backup_db.py` | Canonical SQLite bootstrap, legacy-table pruning, atomic online backup & validated restore |
| `catalog_pkg.py`, `starter_pkg.py` | Versioned `.tblight.json`/`.tblight.zip` catalog export/import and starter-package builder |
| `bdb_klf.py` | Shared offline Brutscher DB Format 2 parser/mapper, conditional KLF cache, `tblight bdb` CLI; primary source for starter enrichment and direct `--from-bdb` bundles |
| `fdb_restore.py`, `migrate_to_sqlite.py`, `validate_migration_fidelity.py` | Optional Tourenbuch VI Firebird 2.1 -> SQLite migration & fidelity gate (decoupled from `app.py`) |
| `schema/` | Canonical 47-table `schema.sql` and 27-table `seed_reference.sql` |
| `frontend/` | React 19 + TypeScript 7 + Vite 8 SPA (`openapi-typekit` contract codegen, TanStack Router/Query, React Aria) |
| `docs/` | Isolated VitePress 2 + `markdownlint-cli2` bilingual end-user manual (`docs/en/`, `docs/de/`, `docs/assets/`) published to GitHub Pages |
| `scripts/` | Build/dev helpers (`export_openapi.py`, `build_windows_release.py`, `capture_doc_screenshots.py`, `setup_env.*`) |
| `.github/workflows/` | CI (`ci.yml`), Docs & GitHub Pages (`docs.yml`), Windows release (`release.yml`) |
| `openspec/` | OpenSpec config, active/archived changes, and durable capability specs |

## Change Process

All new capabilities and significant changes go through OpenSpec before implementation:

```text
/opsx:propose   -> creates change + proposal
/opsx:apply     -> implements tasks from the change
/opsx:archive   -> archives the completed change
```

Active changes live in `openspec/changes/`. Archived changes are in `openspec/changes/archive/`.

## Authoritative Documentation

| Topic | Location |
| --- | --- |
| Architectural constraints, domain glossary, workflow rules | `openspec/config.yaml` |
| Project overview and documentation map | `README.md` |
| Bilingual end-user manual (GitHub Pages) | `docs/en/`, `docs/de/` |
| Contributor source setup | `SETUP.md` |
| Local dev loop, `TB_DB_PATH`, test suites, OpenAPI codegen, docs checks | `DEVELOPMENT.md` |
| Optional Tourenbuch VI Firebird 2.1 migration | `MIGRATION.md`, `MIGRATION_FIDELITY.md`, `FIREBIRD_INTERNALS.md` |
| Software stack & key architectural decisions | `.github/development-journal.md` |
| Feature requirements | `openspec/specs/<capability>/spec.md` |
| Design decisions and rationale | `openspec/changes/archive/<change>/design.md` |
