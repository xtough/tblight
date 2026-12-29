# Security Policy

## Supported Versions

**Tourenbuch light** follows [Semantic Versioning](https://semver.org/). Security fixes are applied to `main` and shipped in patch releases on the latest `1.x` release line.

| Version | Supported |
| --- | --- |
| `1.x` (latest release) | Yes |
| `< 1.0` (pre-release) | No |

## Reporting a Vulnerability

Please **do not** report security vulnerabilities through public GitHub issues.

Instead, use GitHub's [Private Vulnerability Reporting](https://github.com/xtough/tblight/security/advisories/new) for this repository.

Please include as much of the following as possible:

- A description of the vulnerability and its potential impact.
- Steps to reproduce or a minimal proof of concept.
- Relevant environment details (Tourenbuch light release version or source checkout, OS, and Python / Node.js versions if running from source).

**Privacy reminder:** Never include personal `TB6.sqlite` databases, Firebird backups, or private logbook data in a report.

## Scope Notes

- **Tourenbuch light** is designed as a single-user local web application (`127.0.0.1:8000` / `localhost:8000`).
- Reports concerning local file handling, path traversal, archive extraction (`.sqlite.zip`, `.tblight.zip`, `.fbk.zip`), packaged runtime isolation, SQL injection, XSS, or unsafe deserialization are explicitly in scope.
