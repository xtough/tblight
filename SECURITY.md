# Security Policy

## Supported Versions

**Tourenbuch light** is currently in pre-1.0 development. Security fixes are applied to the `main` branch.

## Reporting a Vulnerability

Please **do not** report security vulnerabilities through public GitHub issues.

Instead, use GitHub's [Private Vulnerability Reporting](https://github.com/xtough/tblight/security/advisories/new) for this repository.

Please include as much of the following as possible:

- A description of the vulnerability and its potential impact.
- Steps to reproduce or a minimal proof of concept.
- Relevant environment details (OS, Python version, Node.js version).

**Privacy reminder:** Never include personal `TB6.sqlite` databases, Firebird backups, or private logbook data in a report.

## Scope Notes

- **Tourenbuch light** is designed as a single-user local web application (`localhost:8000`).
- Reports concerning local file handling, path traversal, archive extraction (`.sqlite.zip`, `.tblight.zip`, `.fbk.zip`), SQL injection, XSS, or unsafe deserialization are explicitly in scope.
