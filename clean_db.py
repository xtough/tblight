"""
Tourenbuch light — Standalone Canonical SQLite Cleanup CLI

Prunes non-canonical Tourenbuch VI tables (legacy staging, temporary report,
trigger-cache, and TB6 Windows-desktop-only tables) from an existing SQLite
database down to the 47 canonical runtime tables defined in schema/schema.sql.

Operates purely on SQLite with zero Firebird or migration module dependency,
keeping migrate_to_sqlite.py and validate_migration_fidelity.py untouched.
"""

from __future__ import annotations

import argparse
import os
import re
import sqlite3
import sys
import tempfile
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).parent
DEFAULT_DB = ROOT / "TB6.sqlite"
DEFAULT_SCHEMA_PATH = ROOT / "schema" / "schema.sql"
_CREATE_TABLE_RE = re.compile(r'^\s*CREATE\s+TABLE\s+"([^"]+)"', re.IGNORECASE | re.MULTILINE)


def default_db_path() -> Path:
    env_path = os.getenv("TB_DB_PATH")
    if env_path:
        return Path(env_path)
    return DEFAULT_DB


def load_canonical_tables(schema_path: Path = DEFAULT_SCHEMA_PATH) -> frozenset[str]:
    """Parse canonical table names directly from schema/schema.sql."""
    if not schema_path.is_file():
        raise FileNotFoundError(f"Schema SQL file not found: {schema_path}")
    sql = schema_path.read_text(encoding="utf-8")
    tables = frozenset(_CREATE_TABLE_RE.findall(sql))
    if not tables:
        raise ValueError(f"No CREATE TABLE statements found in {schema_path}")
    return tables


def _open_readonly(db_path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(f"{db_path.resolve().as_uri()}?mode=ro", uri=True)
    con.execute("PRAGMA query_only = ON")
    return con


def inspect_non_canonical_tables(
    db_path: Path | str,
    canonical_tables: Optional[frozenset[str]] = None,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
) -> list[tuple[str, int]]:
    """Return sorted (table_name, row_count) pairs for non-canonical tables in db_path."""
    src = Path(db_path)
    if not src.is_file():
        raise FileNotFoundError(f"Database file not found: {src}")

    allowed = canonical_tables if canonical_tables is not None else load_canonical_tables(schema_path)
    con = _open_readonly(src)
    try:
        user_tables = [
            r[0]
            for r in con.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
                "ORDER BY name"
            ).fetchall()
        ]
        result: list[tuple[str, int]] = []
        for table in user_tables:
            if table not in allowed:
                cnt = con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
                result.append((table, cnt))
        return result
    finally:
        con.close()


def _atomic_sqlite_backup(src_path: Path, dst_path: Path) -> None:
    """Atomically write an online SQLite snapshot of src_path to dst_path."""
    dst_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{dst_path.name}.",
        suffix=".tmp",
        dir=str(dst_path.parent),
    )
    os.close(fd)
    tmp_path = Path(tmp_name)

    src_con: Optional[sqlite3.Connection] = None
    dst_con: Optional[sqlite3.Connection] = None
    try:
        src_con = _open_readonly(src_path)
        dst_con = sqlite3.connect(tmp_path)
        src_con.backup(dst_con)
        dst_con.commit()
        dst_con.close()
        dst_con = None
        src_con.close()
        src_con = None
        os.replace(tmp_path, dst_path)
    except Exception:
        if dst_con is not None:
            dst_con.close()
        if src_con is not None:
            src_con.close()
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def clean_database(
    db_path: Path | str,
    *,
    output_path: Optional[Path | str] = None,
    in_place: bool = False,
    force: bool = False,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
) -> dict:
    """Prune non-canonical tables from db_path into output_path or atomically in-place."""
    if bool(output_path) == bool(in_place):
        raise ValueError("Specify exactly one of output_path or in_place=True.")

    src = Path(db_path)
    if not src.is_file():
        raise FileNotFoundError(f"Database file not found: {src}")

    canonical = load_canonical_tables(schema_path)

    if in_place:
        target = src
    else:
        target = Path(output_path)  # type: ignore[arg-type]
        if target.exists() and target.resolve() == src.resolve():
            raise ValueError(
                "Output path points to the source database; use --in-place instead."
            )
        if target.exists() and not force:
            raise FileExistsError(
                f"Output database already exists: {target}. Pass --force to overwrite."
            )

    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target.name}.",
        suffix=".tmp",
        dir=str(target.parent),
    )
    os.close(fd)
    tmp_path = Path(tmp_name)

    src_con: Optional[sqlite3.Connection] = None
    dst_con: Optional[sqlite3.Connection] = None
    try:
        src_con = _open_readonly(src)
        dst_con = sqlite3.connect(tmp_path)
        src_con.backup(dst_con)
        src_con.close()
        src_con = None

        user_tables = [
            r[0]
            for r in dst_con.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
                "ORDER BY name"
            ).fetchall()
        ]
        dropped: list[tuple[str, int]] = []
        dst_con.execute("PRAGMA foreign_keys = OFF")
        for table in user_tables:
            if table not in canonical:
                cnt = dst_con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
                dst_con.execute(f'DROP TABLE "{table}"')
                dropped.append((table, cnt))
        dst_con.commit()

        dst_con.execute("PRAGMA foreign_keys = ON")
        fk_violations = dst_con.execute("PRAGMA foreign_key_check").fetchall()
        if fk_violations:
            raise RuntimeError(
                f"Foreign key check failed after pruning with {len(fk_violations)} violation(s): "
                f"{fk_violations[:5]}"
            )

        integrity = dst_con.execute("PRAGMA integrity_check").fetchall()
        if integrity != [("ok",)]:
            raise RuntimeError(f"SQLite integrity_check failed: {integrity[:5]}")

        dst_con.execute("VACUUM")
        dst_con.execute("ANALYZE")
        dst_con.commit()

        remaining_tables = dst_con.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchone()[0]
        dst_con.close()
        dst_con = None

        backup_path: Optional[Path] = None
        if in_place:
            backup_path = src.with_name(f"{src.name}.previous")
            _atomic_sqlite_backup(src, backup_path)

        os.replace(tmp_path, target)
        return {
            "source_path": str(src),
            "target_path": str(target),
            "backup_path": str(backup_path) if backup_path else None,
            "dropped_tables": dropped,
            "dropped_rows": sum(cnt for _, cnt in dropped),
            "remaining_tables": remaining_tables,
        }
    except Exception:
        if dst_con is not None:
            dst_con.close()
        if src_con is not None:
            src_con.close()
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="clean_db.py",
        description=(
            "Prune non-canonical Tourenbuch VI tables from an existing SQLite database "
            "down to the 47 canonical runtime tables defined in schema/schema.sql."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Environment variables:\n"
            "  TB_DB_PATH   Default source SQLite path when --db is omitted "
            f"(default: {DEFAULT_DB.name})\n\n"
            "Notes:\n"
            "  - --in-place always writes a backup to <db>.previous before replacing.\n"
            "  - validate_migration_fidelity.py validates full uncleaned Firebird migrations;\n"
            "    keep <db>.previous if you later want to re-run Firebird fidelity validation.\n\n"
            "Examples:\n"
            "  py clean_db.py --dry-run\n"
            "  py clean_db.py --db ./TB6.sqlite --output ./TB6_clean.sqlite\n"
            "  py clean_db.py --db ./TB6.sqlite --in-place"
        ),
    )
    parser.add_argument(
        "--db",
        default=None,
        help="Source SQLite database path (default: TB_DB_PATH env var or ./TB6.sqlite)",
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="List non-canonical tables and row counts without modifying any files",
    )
    mode.add_argument(
        "--output",
        default=None,
        metavar="DST",
        help="Write the cleaned database atomically to DST without modifying the source",
    )
    mode.add_argument(
        "--in-place",
        action="store_true",
        help="Back up source to <db>.previous and atomically replace it with the cleaned database",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Allow --output to overwrite an existing destination file",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    src = Path(args.db) if args.db else default_db_path()

    try:
        if args.dry_run:
            non_canonical = inspect_non_canonical_tables(src)
            total_rows = sum(cnt for _, cnt in non_canonical)
            if not non_canonical:
                print(f"{src}: already canonical (0 non-canonical tables).")
                return 0
            print(
                f"{src}: {len(non_canonical)} non-canonical table(s), "
                f"{total_rows} row(s) would be removed:"
            )
            for table, cnt in non_canonical:
                print(f"  - {table}: {cnt} row(s)")
            return 0

        summary = clean_database(
            src,
            output_path=args.output,
            in_place=args.in_place,
            force=args.force,
        )
    except (ValueError, FileExistsError, FileNotFoundError, RuntimeError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    backup_note = f" (backup saved to {summary['backup_path']})" if summary["backup_path"] else ""
    print(
        f"Cleaned {summary['target_path']}: dropped {len(summary['dropped_tables'])} "
        f"non-canonical table(s) ({summary['dropped_rows']} row(s)), "
        f"{summary['remaining_tables']} canonical table(s) kept{backup_note}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
