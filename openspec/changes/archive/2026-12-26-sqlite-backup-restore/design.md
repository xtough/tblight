# Design

## Context

See `proposal.md` for motivation and scope, and `specs/sqlite-backup-restore/spec.md` and `specs/web-ui/spec.md` for normative behavior contracts.

Key constraints from the current codebase:
- `app.py` opens per-request connections (`db()` via `?mode=ro` URI, `write_db()` with `BEGIN IMMEDIATE`) and caches `inspect_schema_integrity(target)` per resolved DB path in `app.state._integrity_cache`.
- `TB6.sqlite` can be either a 47-table canonical database (`init_db.py`, `clean_db.py`) or a 109-table migrated Firebird database (`migrate_to_sqlite.py`); both satisfy `inspect_schema_integrity()`.
- `clean_db.py` and `migrate_to_sqlite.py` already establish `<db>.previous` as the rolling rollback convention and `sqlite3.Connection.backup()` + `tempfile.mkstemp(dir=target.parent)` + `os.replace()` for atomic SQLite file operations.
- `requirements.txt` intentionally keeps runtime dependencies minimal (FastAPI, Starlette, Pydantic, Uvicorn — no `python-multipart`).
- The frontend uses React 19, TypeScript, TanStack Router (code-based routes in `frontend/src/router.tsx`), TanStack Query, React Aria Components, CSS Modules, and typed `de.ts` / `en.ts` i18n catalogs.

## Goals / Non-Goals

**Goals:**
- Provide a single, stdlib-only Python engine (`backup_db.py`) reused by the standalone CLI, FastAPI endpoints, and future internal callers (such as #44's pre-import automatic backup).
- Guarantee corruption-safe online backups even while `app.py` serves concurrent requests or SQLite uses journals/WAL.
- Enforce strict `stage -> validate -> .previous -> promote` safety so an invalid, corrupted, tampered, or unconstrained upload can never overwrite the active database or clobber `<db>.previous`.
- Deliver a clean, accessible, bilingual `/datenbank` screen in the SPA with explicit full-replacement confirmation and immediate TanStack Query cache refresh.

**Non-Goals:**
- Additive catalog import/export or partial area merging (tracked separately in #44).
- Multi-generation backup rotation, cloud/remote backup storage, or scheduled automatic backups.
- One-click restore *from* `<db>.previous` inside the UI (users can inspect `.previous` status in `/datenbank` and restore it via CLI or by uploading it, keeping the initial surface minimal).
- Authentication / authorization for destructive endpoints (tracked under multi-user / auth evolution in #34).

## Decisions

### 1. Single shared `backup_db.py` module and single source of truth for `inspect_schema_integrity`
- **Decision**: Implement backup, staging, validation, and restore primitives in `backup_db.py` alongside its `argparse` CLI (`backup` and `restore` subcommands). Move `CORE_WRITABLE_TABLES` and `inspect_schema_integrity(db_path)` into `backup_db.py` and re-export them from `app.py`.
- **Rationale**: `app.py` imports `backup_db.py` for `/api/backup/*`, while `backup_db.py` can run standalone as a CLI without importing FastAPI/Uvicorn. Keeping `inspect_schema_integrity` in `backup_db.py` and importing it into `app.py` guarantees identical schema validation in CLI and API with zero circular imports and preserves `app.inspect_schema_integrity` for existing callers/tests.
- **Alternatives considered**: Duplicating the integrity check in `backup_db.py` (risks drift) or injecting `app.inspect_schema_integrity` at call sites only (leaves CLI needing a second copy).

### 2. Online snapshots via `sqlite3.Connection.backup()`
- **Decision**: Use `sqlite3.Connection.backup()` from a read-only URI connection (`?mode=ro`, `busy_timeout = 5000`) into a temporary file created in the destination's parent directory, followed by `os.replace()`.
- **Rationale**: Safe while `app.py` has open connections or active journals/WAL; works on read-only source files without requiring a source write lock (unlike `VACUUM INTO`); already proven in `clean_db.py`.
- **Pre-restore fallback for corrupted active DB**: When snapshotting an existing `<target>` to `<target>.previous` before restore, use online `sqlite3.Connection.backup()` first. If `<target>` is itself corrupted and raises `sqlite3.DatabaseError`, fall back to an atomic byte copy into `<target>.previous` so the user can still recover a broken database while preserving the pre-restore file.

### 3. Archive format (`.sqlite.zip`) and `manifest.json`
- **Decision**: Default backup format is `.sqlite.zip` (`ZIP_DEFLATED`) containing two top-level entries: `<db_filename>` (e.g. `TB6.sqlite`) and `manifest.json`. Raw `.sqlite` is supported as an explicit `--format sqlite` / `?format=sqlite` option.
- **Manifest fields**:
  ```json
  {
    "format_version": 1,
    "app": "tourenbuch-light",
    "created_at": "2026-12-26T12:00:00Z",
    "database_file": "TB6.sqlite",
    "sha256": "<lowercase hex>",
    "size_bytes": 123456,
    "tables": 47,
    "sqlite_version": "3.x.y",
    "counts": {
      "gebiete": 0,
      "gipfel": 0,
      "wege": 0,
      "begehungen": 0
    }
  }
  ```
- **Format detection & ZIP hardening on restore**:
  - Detect raw SQLite vs ZIP by inspecting magic bytes (`b"SQLite format 3\x00"` vs `zipfile.is_zipfile`) rather than trusting filename extensions.
  - Reject ZIP members with absolute paths, drive letters, or `..` segments.
  - Stream extraction in chunks while computing SHA-256 and enforcing an uncompressed byte limit (`DEFAULT_MAX_BACKUP_BYTES = 256 * 1024 * 1024`, overridable via `TB_MAX_BACKUP_BYTES`) to prevent zip bombs.
  - If `manifest.json` is present, validate JSON structure, resolve `database_file` if specified, and require exact `sha256` match (case-insensitive hex). If `manifest.json` is absent (e.g., user-zipped `.sqlite`), require exactly one `.sqlite` member in the archive.

### 4. Streamed raw HTTP body for `POST /api/backup/restore` (zero new dependencies)
- **Decision**: Accept the uploaded `.sqlite` or `.sqlite.zip` file as the raw HTTP request body via `async for chunk in request.stream()` written directly to a staged temporary file, enforcing `TB_MAX_BACKUP_BYTES` during streaming (`HTTP 413` on overflow, `HTTP 400` on empty body).
- **Rationale**: Requires zero new Python packages (`python-multipart` is not in `requirements.txt`), avoids buffering large backups in RAM, and works directly with browser `fetch('/api/backup/restore', { method: 'POST', body: file })` and `curl --data-binary @backup.sqlite.zip`.
- **Alternatives considered**: `UploadFile = File(...)` with `multipart/form-data`. Rejected because it adds `python-multipart` purely for one endpoint and adds multipart framing overhead with no benefit when no extra form fields are needed.

### 5. Download streaming and cleanup via `FileResponse` + `BackgroundTask`
- **Decision**: `GET /api/backup` generates the online backup into a temporary file inside a dedicated `tempfile.mkdtemp()` directory and returns `FileResponse(path, media_type=..., filename=..., headers={"Cache-Control": "no-store"}, background=BackgroundTask(shutil.rmtree, tmp_dir, True))`.
- **Rationale**: Guarantees the temporary snapshot is deleted after the full response is sent without hitting Windows file-locking errors on open files.

### 6. Restore concurrency, Windows file replacement, and cache invalidation
- **Decision**:
  - Guard `POST /api/backup/restore` in `app.py` with a module-level `threading.Lock` so concurrent restores cannot race on staging, `.previous`, or promotion (`HTTP 409` if a restore is already in progress, or serialize cleanly — using non-blocking acquire with `HTTP 409` prevents duplicate UI double-submits from running two restores back-to-back).
  - After closing all validation/snapshot connections, remove any stale `<target>-wal` / `<target>-shm` sidecars if present and promote with `os.replace(candidate, target)` (with brief retry on Windows transient `PermissionError` in case a short-lived read handler is closing its connection).
  - Provide `invalidate_integrity_cache(db_path)` in `app.py` and call it unconditionally right after promotion so `ensure_writable_schema()` re-evaluates the restored database on the next write.
  - Note that `POST /api/backup/restore` intentionally does **not** call `ensure_writable_schema()` on the *outgoing* database so users can replace a missing or unconstrained database with a valid backup; instead, strict validation runs on the *incoming* candidate.

### 7. Frontend `/datenbank` route, download UX, and confirmation dialog
- **Decision**:
  - Add `/datenbank` in `frontend/src/router.tsx` (matching existing German URLs `/wege`, `/begehungen`, `/statistik`) and add a 4th tab (*Datenbank* / *Database*) to `Layout.tsx`.
  - Import `DatenbankView.tsx` directly (like `WegeView` and `BegehungenView`) because it adds no heavy third-party dependencies (unlike `StatistikView`'s Chart.js), keeping routing instant and tests simple.
  - Trigger downloads via `fetch('/api/backup?format=...')` -> `Blob` -> temporary `<a download>` click so the button can display an in-progress state and surface backend errors (e.g. HTTP 503) cleanly inside the UI instead of navigating to a raw error response.
  - Require explicit confirmation for restore via a React Aria `ModalOverlay` + `Modal` + `Dialog role="alertdialog"` displaying the chosen file name, size, a clear full-replacement warning (distinguishing full DB replacement from additive import and noting `.previous`), and *Cancel* / *Replace database* actions.
  - On successful restore, call `queryClient.invalidateQueries()` (all queries) so navigating to `/wege`, `/begehungen`, or `/statistik` immediately loads data from the restored database.

## Risks / Trade-offs

- **Windows open-handle contention during `os.replace()`** → Mitigated by short-lived per-request SQLite connections in `app.py`, non-blocking restore lock (`409` on concurrent restore), and a bounded retry loop around `os.replace()` before failing cleanly with no data loss (leaving `<target>` untouched if replacement cannot complete).
- **Large uploaded archives / zip bombs** → Mitigated by streaming uploads to disk in chunks with an early abort at `TB_MAX_BACKUP_BYTES` (default 256 MiB, `HTTP 413`), and enforcing the same limit during ZIP decompression before any SQLite connection is opened.
- **Unauthenticated destructive endpoint on `0.0.0.0:8000`** → Consistent with existing write/delete endpoints (`POST`/`PUT`/`DELETE /api/*`); mitigated operationally by strict candidate validation, explicit UI confirmation, and automatic rolling `<db>.previous` rollback. Authentication remains tracked in #34.
- **Stale SQLite WAL/SHM files left next to replaced DB** → Mitigated by reading source via online backup (which checkpoints/reads cleanly without touching sidecars) and removing `<target>-wal` / `<target>-shm` if present during promotion so the newly promoted standalone `.sqlite` file is never replayed against old WAL frames.
