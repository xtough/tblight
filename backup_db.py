"""
Tourenbuch light — Atomic SQLite Backup & Safe Validated Restore

Provides corruption-safe online backups of the entire SQLite runtime database
(.sqlite or .sqlite.zip with manifest.json and SHA-256 checksum) and validated
full-database replacement following the stage -> validate -> .previous -> promote
safety discipline.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Callable, Optional

ROOT = Path(__file__).parent
DEFAULT_DB = ROOT / "TB6.sqlite"
CORE_WRITABLE_TABLES = ("GIPFEL", "WEGE", "BEGEHUNGEN", "SEILSCHAFT")
SQLITE_MAGIC = b"SQLite format 3\x00"
BACKUP_MANIFEST_NAME = "manifest.json"
BACKUP_FORMAT_VERSION = 1
APP_IDENTIFIER = "tourenbuch-light"
DEFAULT_MAX_BACKUP_BYTES = 256 * 1024 * 1024  # 256 MiB
MAX_MANIFEST_BYTES = 1024 * 1024  # 1 MiB
STREAM_CHUNK_SIZE = 65536  # 64 KiB
_SUMMARY_TABLES = (
    ("gebiete", "GEBIETE"),
    ("gipfel", "GIPFEL"),
    ("wege", "WEGE"),
    ("begehungen", "BEGEHUNGEN"),
)


class BackupValidationError(ValueError):
    """Raised when a restore archive or SQLite candidate fails validation."""


class BackupSizeError(BackupValidationError):
    """Raised when a restore upload or extracted SQLite candidate exceeds size limits."""


def default_db_path() -> Path:
    env_path = os.getenv("TB_DB_PATH")
    if env_path:
        return Path(env_path)
    return DEFAULT_DB


def max_backup_bytes() -> int:
    raw = os.getenv("TB_MAX_BACKUP_BYTES")
    if not raw:
        return DEFAULT_MAX_BACKUP_BYTES
    try:
        value = int(raw)
    except ValueError:
        return DEFAULT_MAX_BACKUP_BYTES
    return value if value > 0 else DEFAULT_MAX_BACKUP_BYTES


def previous_backup_path(db_path: Path | str) -> Path:
    target = Path(db_path)
    return target.with_name(f"{target.name}.previous")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _utc_timestamp_slug() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def _mtime_utc_iso(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def _open_readonly(db_path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)
    con.execute("PRAGMA busy_timeout = 5000")
    con.execute("PRAGMA query_only = ON")
    return con


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(STREAM_CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def _replace_with_retry(
    src: Path, dst: Path, *, attempts: int = 10, delay_sec: float = 0.05
) -> None:
    """Atomically replace dst with src, retrying briefly on transient Windows lock errors."""
    for attempt in range(attempts):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if attempt + 1 >= attempts:
                raise
            time.sleep(delay_sec)


def _atomic_raw_copy(src_path: Path, dst_path: Path) -> None:
    """Fallback atomic byte copy used only when snapshotting a corrupted DB to .previous."""
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{dst_path.name}.",
        suffix=".tmp",
        dir=str(dst_path.parent),
    )
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        shutil.copyfile(src_path, tmp_path)
        _replace_with_retry(tmp_path, dst_path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def inspect_schema_integrity(db_path: Path | str) -> tuple[bool, list[str]]:
    """Inspect SQLite PRAGMA metadata to verify PK and FK constraints exist on core tables."""
    target = Path(db_path)
    if not target.exists():
        return False, [f"Database file not found: {target}"]

    con = sqlite3.connect(f"{target.resolve().as_uri()}?mode=ro", uri=True)
    missing: list[str] = []
    try:
        for table in CORE_WRITABLE_TABLES:
            cols = con.execute(f'PRAGMA table_info("{table}")').fetchall()
            if not cols:
                missing.append(f"{table}: table missing")
                continue
            if not any(col[5] > 0 for col in cols):
                missing.append(f"{table}: missing PRIMARY KEY")
            fks = con.execute(f'PRAGMA foreign_key_list("{table}")').fetchall()
            if not fks:
                missing.append(f"{table}: missing FOREIGN KEY")
    finally:
        con.close()

    return (len(missing) == 0), missing


def _collect_db_summary(con: sqlite3.Connection) -> tuple[int, dict[str, int]]:
    existing = {
        row[0]
        for row in con.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    }
    counts: dict[str, int] = {}
    for key, table in _SUMMARY_TABLES:
        if table in existing:
            counts[key] = int(con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])
        else:
            counts[key] = 0
    return len(existing), counts


def database_status(db_path: Path | str) -> dict:
    """Inspect active database and rolling .previous metadata without creating missing files."""
    target = Path(db_path)
    prev = previous_backup_path(target)

    previous_info: dict = {
        "exists": False,
        "filename": prev.name,
        "size_bytes": None,
        "modified_at": None,
    }
    if prev.is_file():
        previous_info["exists"] = True
        previous_info["size_bytes"] = prev.stat().st_size
        previous_info["modified_at"] = _mtime_utc_iso(prev)

    if not target.is_file():
        return {
            "exists": False,
            "filename": target.name,
            "size_bytes": None,
            "modified_at": None,
            "tables": None,
            "counts": None,
            "writable_schema": None,
            "previous": previous_info,
        }

    stat = target.stat()
    tables: Optional[int] = None
    counts: Optional[dict[str, int]] = None
    writable_schema: Optional[bool] = None
    try:
        con = _open_readonly(target)
        try:
            tables, counts = _collect_db_summary(con)
        finally:
            con.close()
        writable_schema, _ = inspect_schema_integrity(target)
    except sqlite3.DatabaseError:
        writable_schema = False

    return {
        "exists": True,
        "filename": target.name,
        "size_bytes": stat.st_size,
        "modified_at": _mtime_utc_iso(target),
        "tables": tables,
        "counts": counts,
        "writable_schema": writable_schema,
        "previous": previous_info,
    }


def atomic_sqlite_snapshot(src_path: Path | str, dst_path: Path | str) -> None:
    """Atomically write an online SQLite snapshot of src_path to dst_path."""
    src = Path(src_path)
    dst = Path(dst_path)
    if not src.is_file():
        raise FileNotFoundError(f"Database file not found: {src}")

    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{dst.name}.",
        suffix=".tmp",
        dir=str(dst.parent),
    )
    os.close(fd)
    tmp_path = Path(tmp_name)

    src_con: Optional[sqlite3.Connection] = None
    dst_con: Optional[sqlite3.Connection] = None
    try:
        src_con = _open_readonly(src)
        dst_con = sqlite3.connect(tmp_path)
        src_con.backup(dst_con)
        dst_con.commit()
        dst_con.close()
        dst_con = None
        src_con.close()
        src_con = None
        _replace_with_retry(tmp_path, dst)
    except Exception:
        if dst_con is not None:
            dst_con.close()
        if src_con is not None:
            src_con.close()
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def default_backup_filename(db_path: Path | str, fmt: str = "zip") -> str:
    stem = Path(db_path).stem or "TB6"
    slug = _utc_timestamp_slug()
    ext = ".sqlite.zip" if fmt == "zip" else ".sqlite"
    return f"{stem}-backup-{slug}{ext}"


def create_backup(
    db_path: Path | str,
    output_path: Path | str,
    *,
    fmt: str = "zip",
    force: bool = False,
) -> dict:
    """Create an atomic online SQLite backup in 'zip' (.sqlite.zip) or 'sqlite' (.sqlite) format."""
    if fmt not in ("zip", "sqlite"):
        raise ValueError(f"Unsupported backup format '{fmt}'. Expected 'zip' or 'sqlite'.")

    src = Path(db_path)
    if not src.is_file():
        raise FileNotFoundError(f"Database file not found: {src}")

    dst = Path(output_path)
    if dst.exists():
        if dst.resolve() == src.resolve():
            raise ValueError("Backup output path must not point to the active source database.")
        if not force:
            raise FileExistsError(
                f"Backup output already exists: {dst}. Pass --force to overwrite."
            )

    dst.parent.mkdir(parents=True, exist_ok=True)

    # Snapshot to a staging file in dst.parent so final promotion is always atomic.
    fd, snap_name = tempfile.mkstemp(
        prefix=f".{dst.name}.snap.",
        suffix=".sqlite",
        dir=str(dst.parent),
    )
    os.close(fd)
    snap_path = Path(snap_name)

    zip_tmp_path: Optional[Path] = None
    try:
        atomic_sqlite_snapshot(src, snap_path)
        con = _open_readonly(snap_path)
        try:
            tables, counts = _collect_db_summary(con)
        finally:
            con.close()

        sha256 = _sha256_file(snap_path)
        snap_size = snap_path.stat().st_size

        if fmt == "sqlite":
            _replace_with_retry(snap_path, dst)
            return {
                "output_path": str(dst),
                "format": "sqlite",
                "size_bytes": snap_size,
                "sha256": sha256,
                "tables": tables,
                "counts": counts,
                "manifest": None,
            }

        db_entry_name = src.name if src.name.lower().endswith(".sqlite") else f"{src.stem}.sqlite"
        manifest = {
            "format_version": BACKUP_FORMAT_VERSION,
            "app": APP_IDENTIFIER,
            "created_at": _utc_now_iso(),
            "database_file": db_entry_name,
            "sha256": sha256,
            "size_bytes": snap_size,
            "tables": tables,
            "sqlite_version": sqlite3.sqlite_version,
            "counts": counts,
        }

        zfd, zip_tmp_name = tempfile.mkstemp(
            prefix=f".{dst.name}.",
            suffix=".tmp",
            dir=str(dst.parent),
        )
        os.close(zfd)
        zip_tmp_path = Path(zip_tmp_name)

        with zipfile.ZipFile(
            zip_tmp_path, mode="w", compression=zipfile.ZIP_DEFLATED
        ) as zf:
            zf.write(snap_path, arcname=db_entry_name)
            zf.writestr(
                BACKUP_MANIFEST_NAME,
                json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            )

        _replace_with_retry(zip_tmp_path, dst)
        zip_tmp_path = None
        return {
            "output_path": str(dst),
            "format": "zip",
            "size_bytes": dst.stat().st_size,
            "sha256": sha256,
            "tables": tables,
            "counts": counts,
            "manifest": manifest,
        }
    finally:
        if snap_path.exists():
            snap_path.unlink(missing_ok=True)
        if zip_tmp_path is not None and zip_tmp_path.exists():
            zip_tmp_path.unlink(missing_ok=True)


def _is_safe_zip_member(name: str) -> bool:
    if not name or name.startswith(("/", "\\")):
        return False
    posix = PurePosixPath(name)
    win = PureWindowsPath(name)
    if posix.is_absolute() or win.is_absolute() or win.drive:
        return False
    if ".." in posix.parts or ".." in win.parts:
        return False
    return True


def _stage_restore_candidate(
    input_path: Path, stage_dir: Path, max_bytes: int
) -> tuple[Path, str, Optional[dict]]:
    if not input_path.is_file():
        raise FileNotFoundError(f"Backup input file not found: {input_path}")

    input_size = input_path.stat().st_size
    if input_size == 0:
        raise BackupValidationError("Backup file is empty.")

    with input_path.open("rb") as fh:
        header = fh.read(len(SQLITE_MAGIC))

    candidate_path = stage_dir / "candidate.sqlite"

    if header == SQLITE_MAGIC:
        if input_size > max_bytes:
            raise BackupSizeError(
                f"Backup file exceeds maximum allowed size of {max_bytes} bytes."
            )
        shutil.copyfile(input_path, candidate_path)
        return candidate_path, "sqlite", None

    if not zipfile.is_zipfile(input_path):
        raise BackupValidationError(
            "Unsupported backup format: expected a SQLite 3 database (.sqlite) or ZIP archive (.sqlite.zip)."
        )

    try:
        with zipfile.ZipFile(input_path, "r") as zf:
            infos = zf.infolist()
            file_infos: list[zipfile.ZipInfo] = []
            for info in infos:
                if not _is_safe_zip_member(info.filename):
                    raise BackupValidationError(
                        f"Unsafe path in ZIP archive: {info.filename!r}"
                    )
                if not info.is_dir():
                    file_infos.append(info)

            by_name = {info.filename: info for info in file_infos}
            manifest: Optional[dict] = None
            manifest_info = by_name.get(BACKUP_MANIFEST_NAME)
            if manifest_info is not None:
                if manifest_info.file_size > MAX_MANIFEST_BYTES:
                    raise BackupValidationError("manifest.json in ZIP archive is too large.")
                raw_manifest = zf.read(manifest_info)
                try:
                    parsed = json.loads(raw_manifest.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise BackupValidationError(
                        f"Invalid JSON in {BACKUP_MANIFEST_NAME}: {exc}"
                    ) from exc
                if not isinstance(parsed, dict):
                    raise BackupValidationError(
                        f"{BACKUP_MANIFEST_NAME} must contain a JSON object."
                    )
                manifest = parsed

            sqlite_infos = [
                info for info in file_infos if info.filename.lower().endswith(".sqlite")
            ]
            if len(sqlite_infos) == 0:
                raise BackupValidationError(
                    "ZIP archive does not contain a .sqlite database file."
                )
            if len(sqlite_infos) > 1:
                raise BackupValidationError(
                    f"ZIP archive contains multiple .sqlite files ({len(sqlite_infos)}); expected exactly one."
                )

            db_info = sqlite_infos[0]
            if manifest is not None and "database_file" in manifest:
                expected_name = manifest["database_file"]
                if not isinstance(expected_name, str) or expected_name != db_info.filename:
                    raise BackupValidationError(
                        f"manifest.json references '{expected_name}', but archive contains '{db_info.filename}'."
                    )

            digest = hashlib.sha256()
            written = 0
            with zf.open(db_info, "r") as src_stream, candidate_path.open("wb") as dst_stream:
                while True:
                    chunk = src_stream.read(STREAM_CHUNK_SIZE)
                    if not chunk:
                        break
                    written += len(chunk)
                    if written > max_bytes:
                        raise BackupSizeError(
                            f"Extracted SQLite database exceeds maximum allowed size of {max_bytes} bytes."
                        )
                    digest.update(chunk)
                    dst_stream.write(chunk)

            actual_sha256 = digest.hexdigest()
            if manifest is not None and "sha256" in manifest:
                expected_sha256 = manifest["sha256"]
                if not isinstance(expected_sha256, str) or len(expected_sha256.strip()) != 64:
                    raise BackupValidationError("manifest.json contains an invalid sha256 value.")
                if actual_sha256.lower() != expected_sha256.strip().lower():
                    raise BackupValidationError(
                        "SHA-256 checksum mismatch between manifest.json and archived SQLite database."
                    )

            return candidate_path, "zip", manifest
    except zipfile.BadZipFile as exc:
        raise BackupValidationError(f"Corrupted ZIP archive: {exc}") from exc


def validate_sqlite_candidate(candidate_path: Path | str) -> dict:
    """Validate SQLite header, integrity_check, foreign_key_check, and core PK/FK schema."""
    candidate = Path(candidate_path)
    if not candidate.is_file():
        raise BackupValidationError(f"Staged candidate file not found: {candidate}")

    with candidate.open("rb") as fh:
        header = fh.read(len(SQLITE_MAGIC))
    if header != SQLITE_MAGIC:
        raise BackupValidationError("Candidate file is not a valid SQLite 3 database.")

    con: Optional[sqlite3.Connection] = None
    try:
        con = _open_readonly(candidate)
        integrity = con.execute("PRAGMA integrity_check").fetchall()
        if integrity != [("ok",)]:
            sample = "; ".join(str(row[0]) for row in integrity[:5])
            raise BackupValidationError(f"SQLite integrity_check failed: {sample}")

        fk_violations = con.execute("PRAGMA foreign_key_check").fetchall()
        if fk_violations:
            raise BackupValidationError(
                f"SQLite foreign_key_check failed with {len(fk_violations)} violation(s): {fk_violations[:5]}"
            )

        tables, counts = _collect_db_summary(con)
    except sqlite3.DatabaseError as exc:
        raise BackupValidationError(f"SQLite database validation failed: {exc}") from exc
    finally:
        if con is not None:
            con.close()

    ok, missing = inspect_schema_integrity(candidate)
    if not ok:
        details = "; ".join(missing)
        raise BackupValidationError(
            f"Database lacks required Tourenbuch schema integrity constraints ({details})."
        )

    return {"tables": tables, "counts": counts}


def _cleanup_wal_sidecars(db_path: Path) -> None:
    for suffix in ("-wal", "-shm"):
        sidecar = Path(f"{db_path}{suffix}")
        if sidecar.exists():
            try:
                sidecar.unlink()
            except OSError:
                pass


def restore_database(
    input_path: Path | str,
    db_path: Path | str,
    *,
    max_bytes: Optional[int] = None,
) -> dict:
    """Validate and atomically restore a .sqlite or .sqlite.zip backup to db_path.

    Follows stage -> validate -> .previous -> promote. Never modifies db_path or
    <db_path>.previous if staging or validation fails.
    """
    src_input = Path(input_path)
    target = Path(db_path)
    limit = max_bytes if max_bytes is not None else max_backup_bytes()

    target.parent.mkdir(parents=True, exist_ok=True)
    stage_dir = Path(
        tempfile.mkdtemp(
            prefix=f".{target.name}.restore.",
            dir=str(target.parent),
        )
    )
    try:
        candidate_path, input_format, manifest = _stage_restore_candidate(
            src_input, stage_dir, limit
        )
        validation = validate_sqlite_candidate(candidate_path)

        prev_path = previous_backup_path(target)
        previous_created = False
        if target.is_file():
            try:
                atomic_sqlite_snapshot(target, prev_path)
            except sqlite3.DatabaseError:
                _atomic_raw_copy(target, prev_path)
            previous_created = True

        _cleanup_wal_sidecars(target)
        _replace_with_retry(candidate_path, target)

        return {
            "db_path": str(target),
            "input_format": input_format,
            "previous_backup_created": previous_created,
            "previous_backup_path": str(prev_path) if previous_created else None,
            "tables": validation["tables"],
            "counts": validation["counts"],
            "manifest_verified": bool(manifest and manifest.get("sha256")),
        }
    finally:
        shutil.rmtree(stage_dir, ignore_errors=True)


def _infer_backup_format(explicit_format: Optional[str], output: Optional[str]) -> str:
    if explicit_format is not None:
        return explicit_format
    if output and output.lower().endswith(".sqlite") and not output.lower().endswith(".sqlite.zip"):
        return "sqlite"
    return "zip"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="backup_db.py",
        description=(
            "Create atomic online SQLite backups (.sqlite / .sqlite.zip) and perform "
            "safe validated full-database restores for Tourenbuch light."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Environment variables:\n"
            "  TB_DB_PATH           Default SQLite database path when --db is omitted "
            f"(default: {DEFAULT_DB.name})\n"
            "  TB_MAX_BACKUP_BYTES  Maximum restore file/extracted size in bytes "
            f"(default: {DEFAULT_MAX_BACKUP_BYTES})\n\n"
            "Examples:\n"
            "  py backup_db.py backup --output ./TB6-backup.sqlite.zip\n"
            "  py backup_db.py backup --format sqlite --output ./TB6-backup.sqlite\n"
            "  py backup_db.py restore --input ./TB6-backup.sqlite.zip --yes"
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    backup_p = subparsers.add_parser(
        "backup",
        help="Create an atomic online backup of the SQLite database",
        description=(
            "Create a consistent online backup of the entire SQLite database using "
            "SQLite's online backup API (.sqlite.zip with manifest.json or raw .sqlite)."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Environment variables:\n"
            f"  TB_DB_PATH   Default source SQLite path when --db is omitted (default: {DEFAULT_DB.name})\n\n"
            "Examples:\n"
            "  py backup_db.py backup\n"
            "  py backup_db.py backup --db ./TB6.sqlite --output ./backup.sqlite.zip\n"
            "  py backup_db.py backup --db ./TB6.sqlite --output ./backup.sqlite --format sqlite --force"
        ),
    )
    backup_p.add_argument(
        "--db",
        default=None,
        help="Source SQLite database path (default: TB_DB_PATH env var or ./TB6.sqlite)",
    )
    backup_p.add_argument(
        "-o",
        "--output",
        default=None,
        metavar="DST",
        help="Destination backup file path (default: timestamped filename next to source DB)",
    )
    backup_p.add_argument(
        "--format",
        choices=("zip", "sqlite"),
        default=None,
        help="Backup format: 'zip' (.sqlite.zip with manifest.json, default) or 'sqlite' (raw .sqlite)",
    )
    backup_p.add_argument(
        "--force",
        action="store_true",
        help="Overwrite the output file if it already exists",
    )

    restore_p = subparsers.add_parser(
        "restore",
        help="Validate and atomically restore a full database backup",
        description=(
            "Stage and validate a .sqlite or .sqlite.zip backup (checksum, integrity_check, "
            "foreign_key_check, core schema constraints), snapshot any existing database to "
            "<db>.previous, and atomically replace the target database."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Environment variables:\n"
            f"  TB_DB_PATH           Default target SQLite path when --db is omitted (default: {DEFAULT_DB.name})\n"
            f"  TB_MAX_BACKUP_BYTES  Maximum backup/extracted size in bytes (default: {DEFAULT_MAX_BACKUP_BYTES})\n\n"
            "Examples:\n"
            "  py backup_db.py restore --input ./backup.sqlite.zip\n"
            "  py backup_db.py restore --db ./TB6.sqlite --input ./backup.sqlite.zip --yes"
        ),
    )
    restore_p.add_argument(
        "--db",
        default=None,
        help="Target SQLite database path (default: TB_DB_PATH env var or ./TB6.sqlite)",
    )
    restore_p.add_argument(
        "-i",
        "--input",
        required=True,
        metavar="SRC",
        help="Path to the .sqlite or .sqlite.zip backup file to restore",
    )
    restore_p.add_argument(
        "-y",
        "--yes",
        action="store_true",
        help="Confirm full database replacement without interactive prompt",
    )

    return parser


def main(
    argv: Optional[list[str]] = None,
    *,
    input_fn: Callable[[str], str] = input,
    is_tty: Optional[bool] = None,
) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    db_target = Path(args.db) if args.db else default_db_path()

    try:
        if args.command == "backup":
            fmt = _infer_backup_format(args.format, args.output)
            if args.output:
                out_path = Path(args.output)
            else:
                out_path = db_target.parent / default_backup_filename(db_target, fmt)
            summary = create_backup(db_target, out_path, fmt=fmt, force=args.force)
            print(
                f"Backup created: {summary['output_path']} "
                f"({summary['format']}, {summary['size_bytes']} bytes, "
                f"{summary['tables']} tables, sha256={summary['sha256'][:12]}...)"
            )
            return 0

        # args.command == "restore"
        if db_target.exists() and not args.yes:
            interactive = sys.stdin.isatty() if is_tty is None else is_tty
            if not interactive:
                print(
                    f"ERROR: Target database '{db_target}' already exists. "
                    "Re-run with --yes to confirm full database replacement.",
                    file=sys.stderr,
                )
                return 1
            prev = previous_backup_path(db_target)
            print(
                f"WARNING: This will REPLACE the entire database '{db_target}' "
                f"(catalog and all personal ascents, rope teams, persons, and notes).\n"
                f"A rollback snapshot of the current database will be saved to '{prev}'."
            )
            try:
                response = input_fn("Type 'replace' to continue [abort]: ").strip().lower()
            except EOFError:
                response = ""
            if response != "replace":
                print("Restore aborted; database unchanged.", file=sys.stderr)
                return 1

        summary = restore_database(args.input, db_target)
        prev_note = (
            f" (previous snapshot saved to {summary['previous_backup_path']})"
            if summary["previous_backup_created"]
            else ""
        )
        counts = summary["counts"]
        print(
            f"Restored {summary['db_path']} from {summary['input_format']} backup: "
            f"{summary['tables']} tables, {counts['gebiete']} areas, "
            f"{counts['gipfel']} summits, {counts['wege']} routes, "
            f"{counts['begehungen']} ascents{prev_note}."
        )
        return 0
    except (
        BackupValidationError,
        ValueError,
        FileExistsError,
        FileNotFoundError,
        RuntimeError,
        OSError,
    ) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
