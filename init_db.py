"""
Tourenbuch light — Empty SQLite Database Bootstrap CLI

Creates a fresh, schema-valid canonical SQLite database (47 runtime tables,
27 pre-seeded reference lookup tables, secondary indexes, and ANALYZE planner
statistics) with zero Firebird dependency.
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).parent
DEFAULT_DB = ROOT / "TB6.sqlite"
DEFAULT_SCHEMA_PATH = ROOT / "schema" / "schema.sql"
DEFAULT_SEED_PATH = ROOT / "schema" / "seed_reference.sql"


def default_db_path() -> Path:
    env_path = os.getenv("TB_DB_PATH")
    if env_path:
        return Path(env_path)
    return DEFAULT_DB


def validate_owner_args(
    first_name: Optional[str],
    last_name: Optional[str],
    nickname: Optional[str] = None,
) -> Optional[tuple[str, str, Optional[str]]]:
    """Validate optional owner CLI arguments.

    Returns None when no owner flags were given, or (first_name, last_name, nickname)
    when valid. Raises ValueError on incomplete or blank owner inputs.
    """
    if first_name is None and last_name is None and nickname is None:
        return None

    clean_first = (first_name or "").strip()
    clean_last = (last_name or "").strip()
    clean_nick = (nickname or "").strip() or None

    if not clean_first or not clean_last:
        raise ValueError(
            "Both --owner-first-name and --owner-last-name must be provided and non-empty "
            "when initializing a logbook owner."
        )

    return clean_first, clean_last, clean_nick


def init_database(
    db_path: Path | str,
    *,
    force: bool = False,
    owner: Optional[tuple[str, str, Optional[str]]] = None,
    schema_path: Path = DEFAULT_SCHEMA_PATH,
    seed_path: Path = DEFAULT_SEED_PATH,
) -> dict:
    """Atomically initialize a fresh canonical SQLite database at db_path."""
    target = Path(db_path)

    if target.exists() and not force:
        raise FileExistsError(
            f"Database already exists: {target}. Pass --force to overwrite."
        )

    if not schema_path.is_file():
        raise FileNotFoundError(f"Schema SQL file not found: {schema_path}")
    if not seed_path.is_file():
        raise FileNotFoundError(f"Reference seed SQL file not found: {seed_path}")

    schema_sql = schema_path.read_text(encoding="utf-8")
    seed_sql = seed_path.read_text(encoding="utf-8")

    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{target.name}.",
        suffix=".tmp",
        dir=str(target.parent),
    )
    os.close(fd)
    tmp_path = Path(tmp_name)

    con: Optional[sqlite3.Connection] = None
    try:
        con = sqlite3.connect(tmp_path)
        con.execute("PRAGMA foreign_keys = ON")
        con.executescript(schema_sql)
        con.execute("PRAGMA foreign_keys = ON")
        con.executescript(seed_sql)
        con.execute("PRAGMA foreign_keys = ON")

        if owner is not None:
            first_name, last_name, nickname = owner
            con.execute(
                'INSERT INTO "PERSONEN" ("ID", "PERS_GUID", "VORNAME", "NAME", "SPITZNAME", "X") '
                "VALUES (1, ?, ?, ?, ?, 'F')",
                (str(uuid.uuid4()), first_name, last_name, nickname),
            )
            con.execute(
                'INSERT INTO "NUTZER" ("ID", "PERSON", "AVATAR") VALUES (1, 1, \'F\')'
            )
            con.commit()

        violations = con.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise RuntimeError(
                f"Foreign key check failed with {len(violations)} violation(s): {violations[:5]}"
            )

        con.execute("ANALYZE")
        con.commit()

        table_count = con.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchone()[0]
        index_count = con.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'index' AND sql IS NOT NULL"
        ).fetchone()[0]
        con.close()
        con = None

        os.replace(tmp_path, target)
        return {
            "db_path": str(target),
            "tables": table_count,
            "indexes": index_count,
            "owner_created": owner is not None,
        }
    except Exception:
        if con is not None:
            con.close()
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="init_db.py",
        description=(
            "Initialize a fresh canonical SQLite database for Tourenbuch light "
            "without Firebird tooling."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Environment variables:\n"
            "  TB_DB_PATH   Default target SQLite path when --db is omitted "
            f"(default: {DEFAULT_DB.name})\n\n"
            "Examples:\n"
            "  py init_db.py\n"
            "  py init_db.py --db ./TB6_fresh.sqlite --owner-first-name Ada --owner-last-name Lovelace\n"
            "  py init_db.py --db ./TB6_fresh.sqlite --force"
        ),
    )
    parser.add_argument(
        "--db",
        default=None,
        help="Target SQLite database path (default: TB_DB_PATH env var or ./TB6.sqlite)",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite the target database file if it already exists",
    )
    parser.add_argument(
        "--owner-first-name",
        default=None,
        help="First name (VORNAME) for an optional initial logbook owner (requires --owner-last-name)",
    )
    parser.add_argument(
        "--owner-last-name",
        default=None,
        help="Last name (NAME) for an optional initial logbook owner (requires --owner-first-name)",
    )
    parser.add_argument(
        "--owner-nickname",
        default=None,
        help="Optional nickname (SPITZNAME) for the initial logbook owner",
    )
    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    target = Path(args.db) if args.db else default_db_path()

    try:
        owner = validate_owner_args(
            args.owner_first_name,
            args.owner_last_name,
            args.owner_nickname,
        )
        summary = init_database(target, force=args.force, owner=owner)
    except (ValueError, FileExistsError, FileNotFoundError, RuntimeError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    owner_note = " (with initial owner)" if summary["owner_created"] else ""
    print(
        f"Initialized {summary['db_path']}: "
        f"{summary['tables']} tables, {summary['indexes']} secondary indexes{owner_note}."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
