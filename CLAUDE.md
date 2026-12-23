# CLAUDE.md

## Change Process

All new capabilities and significant changes go through OpenSpec before implementation:

```
/opsx:propose   → creates change + proposal
/opsx:apply     → implements tasks from the change
/opsx:archive   → archives the completed change
```

Active changes live in `openspec/changes/`. Archived changes are in `openspec/changes/archive/`.

## Git and GitHub Identity

This is a private project. Never use the SAP identity for it.

- Commits: author and committer `xtough@gmx.net` (set in this repo's `.git/config`; the global
  config holds the SAP address, so don't override the local one).
- GitHub CLI: the active github.com account may be `christophpohlSAP`. Run every `gh` command
  for this repo as `xtough`, for example with
  `$env:GH_TOKEN = (gh auth token -h github.com -u xtough)` in the same shell session.
- Push: Git Credential Manager's stored github.com account is `xtough`.

## Authoritative Documentation

| Topic | Location |
|---|---|
| Tech stack, domain, migration pipeline | `openspec/config.yaml` (context field) |
| Setup and usage | `README.md`, `SETUP.md` |
| Fidelity gate and blocking checks | `MIGRATION_FIDELITY.md` |
| Feature requirements | `openspec/specs/<capability>/spec.md` |
| Design decisions and rationale | `openspec/changes/archive/<change>/design.md` |
