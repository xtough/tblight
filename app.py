"""
Tourenbuch light — Web Frontend Backend
FastAPI + SQLite (read & write)
"""

import argparse
import math
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import threading
import uuid
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from contextlib import asynccontextmanager, contextmanager
from typing import Literal, Optional

import anyio
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field, StrictInt, StrictStr, field_validator, model_validator
from starlette.background import BackgroundTask

from api_models import (
    AnforderungLookup,
    AusrichtungLookup,
    BackupFormat,
    BackupRestoreResult,
    BackupStatus,
    BegartLookup,
    BegehungDetail,
    BegehungListItem,
    BegehungenDayDetail,
    BegehungenMonthDetail,
    BegehungenTreeLevel,
    BegehungenTreeResponse,
    BegehungenYearDetail,
    BegstilLookup,
    CharakterLookup,
    DeleteResult,
    EignungLookup,
    Gebiet,
    GebietDetail,
    GesteinLookup,
    GipfelDetail,
    GipfelListItem,
    GipfeltypLookup,
    Grade,
    GradeUiaaLookup,
    GrdsprungLookup,
    GruppeDetail,
    GruppeLookup,
    InfoLookup,
    LageLookup,
    Land,
    LandDetail,
    NeigungLookup,
    Nutzer,
    OwnerResponse,
    PageResponse,
    Person,
    PersonDetail,
    QualityLookup,
    Region,
    RegionDetail,
    ReorderResult,
    SicherungLookup,
    SiLookup,
    SkalaLookup,
    StatusLookup,
    Stats,
    SummitMapResponse,
    Tagesnotiz,
    WegDetail,
    WegListItem,
    WegeTreeLevel,
    WegeTreeResponse,
    WegetypLookup,
    WertungHeiniLookup,
    WertungKkfLookup,
    CatalogImportMode,
    CatalogImportPreview,
    CatalogImportResult,
)

from backup_db import (
    BackupSizeError,
    BackupValidationError,
    CORE_WRITABLE_TABLES,
    create_backup,
    database_status,
    default_backup_filename,
    inspect_schema_integrity,
    max_backup_bytes,
    restore_database,
)
from catalog_pkg import (
    CatalogSchemaError,
    CatalogSizeError,
    CatalogValidationError,
    import_catalog,
    preview_catalog_import,
)

DEFAULT_DB = Path(__file__).parent / "TB6.sqlite"
DB = Path(os.getenv("TB_DB_PATH", str(DEFAULT_DB)))
DEFAULT_FRONTEND_DIST = Path(__file__).parent / "frontend" / "dist"
FRONTEND_BUILD_HINT = (
    "Run ./scripts/setup_env.ps1 (PowerShell) or ./scripts/setup_env.sh (bash/zsh), "
    "or build manually with 'npm ci && npm run build' in frontend/."
)
DATABASE_MISSING_HINT = (
    "Run 'py init_db.py' to create an empty database, restore a SQLite backup, "
    "or migrate a Tourenbuch VI backup with 'py migrate_to_sqlite.py'."
)


def get_frontend_dist() -> Path:
    configured = getattr(app.state, "frontend_dist", None)
    return Path(configured) if configured is not None else DEFAULT_FRONTEND_DIST


def frontend_build_problem(dist: Path) -> Optional[str]:
    """Return a human-readable problem description if the frontend build is missing."""
    index = dist / "index.html"
    if index.is_file():
        return None
    return f"Frontend build not found: {index}. {FRONTEND_BUILD_HINT}"


def database_missing_problem(db_path: Path) -> Optional[str]:
    """Return a human-readable problem description if the SQLite database file is missing."""
    if db_path.is_file():
        return None
    return f"Database file not found: {db_path}. {DATABASE_MISSING_HINT}"


def get_db_path() -> Path:
    configured = getattr(app.state, "db_path", None)
    if configured is not None:
        return Path(configured)
    env_path = os.getenv("TB_DB_PATH")
    if env_path:
        return Path(env_path)
    return Path(DB)


_MAINTENANCE_LOCK = threading.Lock()
_RESTORE_LOCK = _MAINTENANCE_LOCK


def invalidate_integrity_cache(db_path: Optional[Path] = None) -> None:
    """Clear cached schema-integrity results for db_path (or all paths when omitted)."""
    cache = getattr(app.state, "_integrity_cache", None)
    if not isinstance(cache, dict):
        return
    if db_path is None:
        cache.clear()
    else:
        cache.pop(str(Path(db_path).resolve()), None)


def ensure_writable_schema(db_path: Optional[Path] = None) -> None:
    """Verify (once per DB path) that SQLite PK/FK constraints exist before allowing writes."""
    target = Path(db_path) if db_path is not None else get_db_path()
    missing_problem = database_missing_problem(target)
    if missing_problem:
        raise HTTPException(status_code=503, detail=missing_problem)

    key = str(target.resolve())
    cache = getattr(app.state, "_integrity_cache", None)
    if cache is None:
        cache = {}
        app.state._integrity_cache = cache

    if key not in cache:
        cache[key] = inspect_schema_integrity(target)

    ok, missing = cache[key]
    if not ok:
        details = "; ".join(missing)
        raise HTTPException(
            status_code=503,
            detail=(
                f"Database lacks required integrity constraints ({details}). "
                "Initialize a canonical database with 'py init_db.py' or re-run migration "
                "('py migrate_to_sqlite.py') to rebuild TB6.sqlite before writing."
            ),
        )


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _app.state._integrity_cache = {}
    target = get_db_path()
    if target.is_file():
        key = str(target.resolve())
        _app.state._integrity_cache[key] = inspect_schema_integrity(target)
    yield


app = FastAPI(title="Tourenbuch light", lifespan=lifespan)


@contextmanager
def db():
    target = get_db_path()
    problem = database_missing_problem(target)
    if problem:
        raise HTTPException(status_code=503, detail=problem)
    con = sqlite3.connect(f"{target.resolve().as_uri()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only = ON")
    try:
        yield con
    finally:
        con.close()


@contextmanager
def write_db():
    target = get_db_path()
    ensure_writable_schema(target)
    con = sqlite3.connect(target, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA busy_timeout = 5000")
    con.execute("BEGIN IMMEDIATE")
    try:
        yield con
        con.execute("COMMIT")
    except Exception:
        if con.in_transaction:
            con.execute("ROLLBACK")
        raise
    finally:
        con.close()


def rows(con, sql, params=()):
    return [dict(r) for r in con.execute(sql, params).fetchall()]


def one(con, sql, params=()):
    r = con.execute(sql, params).fetchone()
    return dict(r) if r else None


def _has_table(con: sqlite3.Connection, table_name: str) -> bool:
    return (
        con.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table_name,),
        ).fetchone()
        is not None
    )


def _has_column(con: sqlite3.Connection, table_name: str, column_name: str) -> bool:
    return any(
        r[1] == column_name
        for r in con.execute(f'PRAGMA table_info("{table_name}")').fetchall()
    )


def _owner_nutzer_id(con: sqlite3.Connection) -> Optional[int]:
    """Return the lowest NUTZER.ID (used as FK by TAGESNOTIZ), or None."""
    if not _has_table(con, "NUTZER"):
        return None
    row = con.execute("SELECT ID FROM NUTZER ORDER BY ID LIMIT 1").fetchone()
    return int(row[0]) if row and row[0] is not None else None


def resolve_owner(con: sqlite3.Connection) -> Optional[dict]:
    """Logbook owner: the person of the NUTZER record with the lowest ID, or None."""
    if not _has_table(con, "NUTZER"):
        return None
    owner = one(con, """
        SELECT p.ID, p.VORNAME, p.NAME, p.SPITZNAME
        FROM NUTZER n LEFT JOIN PERSONEN p ON p.ID = n.PERSON
        ORDER BY n.ID LIMIT 1
    """)
    return owner if owner and owner["ID"] is not None else None


def owner_role_cte(owner_id: Optional[int]) -> tuple[str, list]:
    """CTE classifying each BEGEHUNG_ID for the active owner via SEILSCHAFT + BEGART.V.

    Produces columns (BEGEHUNG_ID, is_attempt, is_lead) with at most one row per ascent:
    - Absent from CTE -> non-owner / foreign ('other')
    - is_attempt = 1  -> owner attempt ('attempt')
    - is_lead = 1     -> successful owner lead (BEGART.V = 'T', 'lead')
    - otherwise       -> successful owner follow (BEGART.V = 'F', 'follow')
    """
    if owner_id is None:
        return (
            "owner_roles AS ("
            "SELECT NULL AS BEGEHUNG_ID, 0 AS is_attempt, 0 AS is_lead WHERE 1 = 0"
            ")",
            [],
        )
    return (
        """owner_roles AS (
            SELECT s.BEGEHUNG_ID,
                   MIN(CASE WHEN s.VERSUCH = 'F' THEN 0 ELSE 1 END) AS is_attempt,
                   MAX(CASE WHEN s.VERSUCH = 'F' AND ba.V = 'T' THEN 1 ELSE 0 END) AS is_lead
            FROM SEILSCHAFT s
            LEFT JOIN BEGART ba ON ba.ID = s.ART
            WHERE s.PERSON_ID = ?
            GROUP BY s.BEGEHUNG_ID
        )""",
        [owner_id],
    )


OWNER_ROLE_CASE = """CASE
    WHEN o.BEGEHUNG_ID IS NULL THEN 'other'
    WHEN o.is_attempt = 1 THEN 'attempt'
    WHEN o.is_lead = 1 THEN 'lead'
    ELSE 'follow'
END"""

OWNER_ROLE_COUNT_COLS = """
    COUNT(*) AS N_TOTAL,
    COALESCE(SUM(CASE WHEN o.BEGEHUNG_ID IS NOT NULL AND o.is_attempt = 0 AND o.is_lead = 1 THEN 1 ELSE 0 END), 0) AS N_LEAD,
    COALESCE(SUM(CASE WHEN o.BEGEHUNG_ID IS NOT NULL AND o.is_attempt = 0 AND o.is_lead = 0 THEN 1 ELSE 0 END), 0) AS N_FOLLOW,
    COALESCE(SUM(CASE WHEN o.BEGEHUNG_ID IS NOT NULL AND o.is_attempt = 1 THEN 1 ELSE 0 END), 0) AS N_ATTEMPTS,
    COALESCE(SUM(CASE WHEN o.BEGEHUNG_ID IS NULL THEN 1 ELSE 0 END), 0) AS N_OTHER
"""


def owner_ascent_filter(
    owner_id: Optional[int], id_column: str = "b.ID", successful_only: bool = False
) -> tuple[str, list]:
    """SQL condition (and params) restricting the BEGEHUNGEN id in `id_column` to owner ascents.

    With successful_only, ascents where the owner's own entry is an attempt are excluded.
    """
    if owner_id is None:
        return "1 = 1", []
    versuch = " AND VERSUCH = 'F'" if successful_only else ""
    return (
        f"{id_column} IN (SELECT BEGEHUNG_ID FROM SEILSCHAFT WHERE PERSON_ID = ?{versuch})",
        [owner_id],
    )


def owner_attempt_filter(owner_id: Optional[int], id_column: str = "b.ID") -> tuple[str, list]:
    """SQL condition (and params): the owner's own entry on that ascent is an attempt.

    Never true without an owner.
    """
    if owner_id is None:
        return "1 = 0", []
    return (
        f"{id_column} IN (SELECT BEGEHUNG_ID FROM SEILSCHAFT WHERE PERSON_ID = ? AND VERSUCH = 'T')",
        [owner_id],
    )


def _owner_id(con: sqlite3.Connection) -> Optional[int]:
    owner = resolve_owner(con)
    return owner["ID"] if owner else None


OWNER_HISTORY_ORDER = "DATUM, POSNR IS NULL, POSNR, ID"


def _owner_success_history_cte(con, owner_id: int) -> tuple[str, list]:
    """One live row per successful owner ascent, with a separately dated history."""
    role_cte, params = owner_role_cte(owner_id)
    posnr = "b.POSNR" if _has_column(con, "BEGEHUNGEN", "POSNR") else "NULL"
    return f"""{role_cte}, owner_success AS (
        SELECT b.ID, b.DATUM, {posnr} AS POSNR, w.GIPFEL_ID, o.is_lead
        FROM BEGEHUNGEN b
        JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
        JOIN WEGE w ON w.ID = b.WEG_ID
        WHERE o.is_attempt = 0
    ), owner_dated AS (
        SELECT * FROM owner_success
        WHERE DATUM GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
          AND DATUM >= '0001-01-01' AND date(DATUM, '+0 days') = DATUM
    )""", params


def _owner_ascent_counters(con, owner_id: Optional[int], beg_id: int) -> dict:
    empty = {"OWNER_BEG_NR": None, "OWNER_VORSTIEG_NR": None}
    if owner_id is None:
        return empty
    history, params = _owner_success_history_cte(con, owner_id)
    return one(con, f"""
        WITH {history}, numbered AS (
            SELECT ID, ROW_NUMBER() OVER (ORDER BY {OWNER_HISTORY_ORDER}) AS OWNER_BEG_NR,
                   SUM(is_lead) OVER (
                       ORDER BY {OWNER_HISTORY_ORDER} ROWS UNBOUNDED PRECEDING
                   ) AS OWNER_VORSTIEG_NR
            FROM owner_dated
        )
        SELECT OWNER_BEG_NR, OWNER_VORSTIEG_NR FROM numbered WHERE ID = ?
    """, params + [beg_id]) or empty


def _owner_summit_progress(con, owner_id: Optional[int], gipfel_id: int) -> dict:
    if owner_id is None:
        return {"OWNER_GIPFEL_NR": None, "OWNER_N_BEGEHUNGEN": None}
    history, params = _owner_success_history_cte(con, owner_id)
    return one(con, f"""
        WITH {history}, first_successes AS (
            SELECT *, ROW_NUMBER() OVER (
                PARTITION BY GIPFEL_ID ORDER BY {OWNER_HISTORY_ORDER}
            ) AS summit_ascent_nr FROM owner_dated
        ), summit_ordinals AS (
            SELECT GIPFEL_ID, ROW_NUMBER() OVER (
                ORDER BY {OWNER_HISTORY_ORDER}
            ) AS nr FROM first_successes WHERE summit_ascent_nr = 1
        )
        SELECT (SELECT nr FROM summit_ordinals WHERE GIPFEL_ID = ?) AS OWNER_GIPFEL_NR,
               (SELECT COUNT(*) FROM owner_success WHERE GIPFEL_ID = ?) AS OWNER_N_BEGEHUNGEN
    """, params + [gipfel_id, gipfel_id])


def _now_tb_timestamp() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S.0000")


def _new_guid() -> str:
    return uuid.uuid4().hex.upper()


def _validate_flag(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    val = v.strip().upper()
    if val not in ("F", "T"):
        raise ValueError("Flag must be 'F' or 'T'")
    return val


def _validate_non_empty(v: str) -> str:
    cleaned = v.strip()
    if not cleaned:
        raise ValueError("Value must not be empty")
    return cleaned


def _validate_iso_date(v: str) -> str:
    cleaned = v.strip()
    if len(cleaned) != 10:
        raise ValueError("DATUM must be in YYYY-MM-DD format")
    try:
        datetime.strptime(cleaned, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError("DATUM must be a valid YYYY-MM-DD calendar date") from exc
    return cleaned


WEG_CHILD_TABLES = (
    "VC",
    "VS",
    "VA",
    "VN",
    "VE",
    "VI",
    "VL",
    "MSL",
    "WEGE_VERSIONEN",
    "ZETTELWEGE",
)


def _existing_tables(con: sqlite3.Connection) -> set[str]:
    return {
        row[0]
        for row in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
    }


def _in_clause(ids: list[int]) -> str:
    return ", ".join("?" for _ in ids)


def _count_begehung_dependents(con: sqlite3.Connection, beg_id: int) -> dict[str, int]:
    count = con.execute(
        "SELECT COUNT(*) FROM SEILSCHAFT WHERE BEGEHUNG_ID = ?", (beg_id,)
    ).fetchone()[0]
    return {"SEILSCHAFT": count} if count > 0 else {}


def _count_weg_dependents(
    con: sqlite3.Connection, weg_ids: list[int], existing: set[str],
    *, selection_sql: Optional[str] = None, selection_params: Optional[list] = None,
) -> dict[str, int]:
    if not weg_ids and selection_sql is None:
        return {}
    ph = _in_clause(weg_ids) if selection_sql is None else selection_sql
    params = weg_ids if selection_sql is None else selection_params
    dependents: dict[str, int] = {}

    beg_count = con.execute(
        f"SELECT COUNT(*) FROM BEGEHUNGEN WHERE WEG_ID IN ({ph})", params
    ).fetchone()[0]
    if beg_count > 0:
        dependents["BEGEHUNGEN"] = beg_count

    seil_count = con.execute(
        f"SELECT COUNT(*) FROM SEILSCHAFT WHERE BEGEHUNG_ID IN "
        f"(SELECT ID FROM BEGEHUNGEN WHERE WEG_ID IN ({ph}))",
        params,
    ).fetchone()[0]
    if seil_count > 0:
        dependents["SEILSCHAFT"] = seil_count

    for tbl in WEG_CHILD_TABLES:
        if tbl in existing:
            cnt = con.execute(
                f'SELECT COUNT(*) FROM "{tbl}" WHERE WEG_ID IN ({ph})', params
            ).fetchone()[0]
            if cnt > 0:
                dependents[tbl] = cnt

    var_zu_count = con.execute(
        f"SELECT COUNT(*) FROM WEGE WHERE VAR_ZU IN ({ph}) AND ID NOT IN ({ph})",
        params + params,
    ).fetchone()[0]
    if var_zu_count > 0:
        dependents["WEGE_VAR_ZU"] = var_zu_count

    return dependents


def _delete_wege_cascade(
    con: sqlite3.Connection, weg_ids: list[int], existing: set[str],
    *, selection_sql: Optional[str] = None, selection_params: Optional[list] = None,
) -> dict[str, int]:
    if not weg_ids and selection_sql is None:
        return {}
    ph = _in_clause(weg_ids) if selection_sql is None else selection_sql
    params = weg_ids if selection_sql is None else selection_params
    deleted: dict[str, int] = {}

    ext_var_cur = con.execute(
        f"UPDATE WEGE SET VAR_ZU = NULL WHERE VAR_ZU IN ({ph}) AND ID NOT IN ({ph})",
        params + params,
    )
    if ext_var_cur.rowcount > 0:
        deleted["WEGE_VAR_ZU_CLEARED"] = ext_var_cur.rowcount
    # Clear intra-set VAR_ZU links so ON DELETE RESTRICT is unaffected by row delete order
    con.execute(f"UPDATE WEGE SET VAR_ZU = NULL WHERE VAR_ZU IN ({ph})", params)

    seil_cur = con.execute(
        f"DELETE FROM SEILSCHAFT WHERE BEGEHUNG_ID IN "
        f"(SELECT ID FROM BEGEHUNGEN WHERE WEG_ID IN ({ph}))",
        params,
    )
    if seil_cur.rowcount > 0:
        deleted["SEILSCHAFT"] = seil_cur.rowcount

    beg_cur = con.execute(
        f"DELETE FROM BEGEHUNGEN WHERE WEG_ID IN ({ph})", params
    )
    if beg_cur.rowcount > 0:
        deleted["BEGEHUNGEN"] = beg_cur.rowcount

    for tbl in WEG_CHILD_TABLES:
        if tbl in existing:
            cur = con.execute(
                f'DELETE FROM "{tbl}" WHERE WEG_ID IN ({ph})', params
            )
            if cur.rowcount > 0:
                deleted[tbl] = cur.rowcount

    weg_cur = con.execute(f"DELETE FROM WEGE WHERE ID IN ({ph})", params)
    if weg_cur.rowcount > 0:
        deleted["WEGE"] = weg_cur.rowcount

    return deleted


def _hierarchy_subtree(table: str, record_id: int) -> dict[str, tuple[str, list]]:
    """Fixed domain relationships; selections remain bounded by root parameters."""
    selections = {table: (f'SELECT ID FROM "{table}" WHERE ID = ?', [record_id])}
    for parent, child, foreign_key in (
        ("LAND", "REGIONEN", "LAND_ID"),
        ("REGIONEN", "GEBIETE", "REGION_ID"),
        ("GEBIETE", "GIPFELGRUPPEN", "GEBIET_ID"),
    ):
        if parent in selections:
            query, params = selections[parent]
            selections[child] = (f'SELECT ID FROM "{child}" WHERE "{foreign_key}" IN ({query})', params)
    if "GEBIETE" in selections:
        area_query, area_params = selections["GEBIETE"]
        group_query, group_params = selections["GIPFELGRUPPEN"]
        selections["GIPFEL"] = (f'SELECT ID FROM GIPFEL WHERE GEBIET_ID IN ({area_query}) OR GRUPPE_ID IN ({group_query})', area_params + group_params)
    elif "GIPFELGRUPPEN" in selections:
        query, params = selections["GIPFELGRUPPEN"]
        selections["GIPFEL"] = (f'SELECT ID FROM GIPFEL WHERE GRUPPE_ID IN ({query})', params)
    query, params = selections["GIPFEL"]
    selections["WEGE"] = (f'SELECT ID FROM WEGE WHERE GIPFEL_ID IN ({query})', params)
    return selections


def _subtree_dependents(
    con: sqlite3.Connection, selections: dict[str, tuple[str, list]]
) -> dict[str, tuple[str, list]]:
    result = dict(selections)
    weg_query, weg_params = result["WEGE"]
    result["BEGEHUNGEN"] = (f'SELECT ID FROM BEGEHUNGEN WHERE WEG_ID IN ({weg_query})', weg_params)
    beg_query, beg_params = result["BEGEHUNGEN"]
    result["SEILSCHAFT"] = (f'SELECT ID FROM SEILSCHAFT WHERE BEGEHUNG_ID IN ({beg_query})', beg_params)
    if {"ID", "WEG_ID"} <= _table_columns(con, "MSL"):
        result["MSL"] = (f'SELECT ID FROM MSL WHERE WEG_ID IN ({weg_query})', weg_params)
    return result


def _polymorphic_subtree_clause(con, selections: dict[str, tuple[str, list]]) -> tuple[str, list]:
    """Resolve the stored target-type IDs by their explicit TB6 entity meanings."""
    meanings = {"Land": "LAND", "Region": "REGIONEN", "Gebiet": "GEBIETE", "Gruppe": "GIPFELGRUPPEN",
                "Gipfel": "GIPFEL", "Weg": "WEGE", "Begehung": "BEGEHUNGEN", "Seilschaft": "SEILSCHAFT"}
    if not {"ID", "TYP"} <= _table_columns(con, "ZIELTYPEN"):
        raise HTTPException(status_code=503, detail="ZIELTYPEN is required to safely delete target-linked tags/source keys")
    conditions, params = [], []
    for target in rows(con, 'SELECT ID, TYP FROM ZIELTYPEN'):
        table = meanings.get(target["TYP"])
        if table in selections:
            query, root_params = selections[table]
            conditions.append(f'(ZIEL_TYP = ? AND ZIEL_ID IN ({query}))')
            params.extend([target["ID"], *root_params])
    return " OR ".join(conditions) or "0", params


def _quoted_name(value: str) -> str:
    return '"' + value.replace('"', '""') + '"'


def _unsupported_subtree_dependencies(con, selections: dict[str, tuple[str, list]]) -> dict[str, int]:
    supported = {
        ("REGIONEN", "LAND_ID", "LAND"), ("GEBIETE", "REGION_ID", "REGIONEN"),
        ("GIPFELGRUPPEN", "GEBIET_ID", "GEBIETE"), ("GIPFEL", "GEBIET_ID", "GEBIETE"),
        ("GIPFEL", "GRUPPE_ID", "GIPFELGRUPPEN"), ("WEGE", "GIPFEL_ID", "GIPFEL"),
        ("WEGE", "VAR_ZU", "WEGE"), ("BEGEHUNGEN", "WEG_ID", "WEGE"),
        ("SEILSCHAFT", "BEGEHUNG_ID", "BEGEHUNGEN"),
        *((child, "WEG_ID", "WEGE") for child in WEG_CHILD_TABLES),
    }
    blocked = {}
    for child in _existing_tables(con):
        conditions, params = [], []
        for fk in con.execute(f'PRAGMA foreign_key_list({_quoted_name(child)})'):
            parent = fk[2].upper()
            if parent not in selections or (child.upper(), fk[3].upper(), parent) in supported:
                continue
            query, root_params = selections[parent]
            conditions.append(f'{_quoted_name(fk[3])} IN (SELECT {_quoted_name(fk[4] or "ID")} FROM {_quoted_name(parent)} WHERE ID IN ({query}))')
            params.extend(root_params)
        if conditions:
            count = con.execute(f'SELECT COUNT(*) FROM {_quoted_name(child)} WHERE ' + ' OR '.join(conditions), params).fetchone()[0]
            if count:
                blocked[child] = count
    return blocked


def _delete_upper_hierarchy(table: str, record_id: int, force: bool):
    relationships = {
        "LAND": (), "REGIONEN": (("LAND_ID", "LAND", "ID"),),
        "GEBIETE": (("REGION_ID", "REGIONEN", "ID"),),
        "GIPFELGRUPPEN": (("GEBIET_ID", "GEBIETE", "ID"),),
        "GIPFEL": (("GEBIET_ID", "GEBIETE", "ID"), ("GRUPPE_ID", "GIPFELGRUPPEN", "ID")),
        "WEGE": (("GIPFEL_ID", "GIPFEL", "ID"),),
    }
    try:
        with write_db() as con:
            _ensure_table_writable(con, table, ("ID",), relationships[table])
            if not con.execute(f'SELECT 1 FROM "{table}" WHERE ID = ?', (record_id,)).fetchone():
                raise HTTPException(status_code=404, detail=f"{table} {record_id} not found")
            selections = _hierarchy_subtree(table, record_id)
            counts = {}
            for child, (query, params) in selections.items():
                _ensure_table_writable(con, child, tuple(fk[0] for fk in relationships[child]), relationships[child])
                count = con.execute(f'SELECT COUNT(*) FROM ({query})', params).fetchone()[0]
                if child != table and count:
                    counts[child] = count
            existing = _existing_tables(con)
            route_sql, route_params = selections["WEGE"]
            counts.update(_count_weg_dependents(con, [], existing, selection_sql=route_sql, selection_params=route_params))
            for child, key, lookup, _ in ROUTE_ATTRIBUTES.values():
                if counts.get(child):
                    _ensure_table_writable(con, child, ("WEG_ID", key), (("WEG_ID", "WEGE", "ID"), (key, lookup, "ID")))
            if counts.get("MSL"):
                _ensure_table_writable(con, "MSL", ("WEG_ID",), (("WEG_ID", "WEGE", "ID"),))
            dependent_selections = _subtree_dependents(con, selections)
            blocked = _unsupported_subtree_dependencies(con, dependent_selections)
            if blocked:
                raise HTTPException(status_code=409, detail={
                    "message": "Unsupported foreign-key dependents prevent safe deletion, even with force=true.",
                    "dependents": blocked, "blocked": True,
                })
            polymorphic = None
            if {"VTAG", "FKEY"} & existing:
                polymorphic = _polymorphic_subtree_clause(con, dependent_selections)
                clause, params = polymorphic
                for child in ("VTAG", "FKEY"):
                    if child in existing:
                        _ensure_table_writable(con, child, ("ZIEL_TYP", "ZIEL_ID"))
                        count = con.execute(f'SELECT COUNT(*) FROM "{child}" WHERE {clause}', params).fetchone()[0]
                        if count:
                            counts[child] = count
            if counts and not force:
                raise HTTPException(status_code=409, detail={
                    "message": f"{table} {record_id} has dependent records; confirm with force=true to delete its subtree.",
                    "dependents": counts,
                })
            deleted = {}
            if polymorphic:
                clause, params = polymorphic
                for child in ("VTAG", "FKEY"):
                    if child in existing:
                        cursor = con.execute(f'DELETE FROM "{child}" WHERE {clause}', params)
                        if cursor.rowcount:
                            deleted[child] = cursor.rowcount
            deleted.update(_delete_wege_cascade(con, [], existing, selection_sql=route_sql, selection_params=route_params))
            for child in ("GIPFEL", "GIPFELGRUPPEN", "GEBIETE", "REGIONEN", "LAND"):
                if child in selections:
                    query, params = selections[child]
                    cursor = con.execute(f'DELETE FROM "{child}" WHERE ID IN ({query})', params)
                    if cursor.rowcount:
                        deleted[child] = cursor.rowcount
            return {"deleted": deleted}
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=409, detail=f"Cannot delete subtree due to a foreign key constraint: {exc}") from exc


@app.delete("/api/laender/{land_id}", response_model=DeleteResult)
def delete_land(land_id: int, force: bool = Query(False)):
    return _delete_upper_hierarchy("LAND", land_id, force)


@app.delete("/api/regionen/{region_id}", response_model=DeleteResult)
def delete_region(region_id: int, force: bool = Query(False)):
    return _delete_upper_hierarchy("REGIONEN", region_id, force)


@app.delete("/api/gebiete/{gebiet_id}", response_model=DeleteResult)
def delete_gebiet(gebiet_id: int, force: bool = Query(False)):
    return _delete_upper_hierarchy("GEBIETE", gebiet_id, force)


@app.delete("/api/gipfelgruppen/{gruppe_id}", response_model=DeleteResult)
def delete_gruppe(gruppe_id: int, force: bool = Query(False)):
    return _delete_upper_hierarchy("GIPFELGRUPPEN", gruppe_id, force)


def _check_grades_exist(con: sqlite3.Connection, grades: dict[str, Optional[int]]) -> None:
    for field_name, grdx in grades.items():
        if grdx is None:
            continue
        exists = con.execute("SELECT 1 FROM GRADE WHERE GRDX = ?", (grdx,)).fetchone()
        if not exists:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid {field_name}: grade index {grdx} does not exist in GRADE",
            )


class GipfelPayload(BaseModel):
    GIPFEL: str
    GEBIET_ID: int
    NAME2: Optional[str] = None
    H: Optional[int] = None
    GPS_B: Optional[float] = Field(default=None, ge=-90.0, le=90.0, allow_inf_nan=False)
    GPS_L: Optional[float] = Field(default=None, ge=-180.0, le=180.0, allow_inf_nan=False)
    TYP: Optional[int] = None
    QG: Optional[int] = None
    NOTIZ: Optional[str] = None
    PRIVAT: Optional[str] = None
    GRUPPE_ID: Optional[int] = None
    KINDF: Optional[int] = None
    B: Literal["F", "T"] = "F"
    X: Literal["F", "T"] = "F"
    STATUS: Optional[int] = None
    SPERRDATAB: Optional[int] = Field(default=None, ge=0, le=365)
    SPERRDATBIS: Optional[int] = Field(default=None, ge=0, le=365)

    @field_validator("GIPFEL")
    @classmethod
    def check_gipfel_name(cls, v: str) -> str:
        return _validate_non_empty(v)

    @field_validator("PRIVAT")
    @classmethod
    def check_privat(cls, v: Optional[str]) -> Optional[str]:
        return _validate_flag(v)


class WegMslPayload(BaseModel):
    NSL: Optional[StrictInt] = None
    L: Optional[StrictInt] = None
    TZ: Optional[StrictStr] = None
    TK: Optional[StrictStr] = None
    TA: Optional[StrictStr] = None
    EINSTUFUNG: Optional[StrictStr] = None
    GRDXUIAA: Optional[StrictInt] = None
    GRDXAUIAA: Optional[StrictInt] = None
    GRDAUIAA: Optional[StrictInt] = None
    SICHERUNG: Optional[StrictStr] = None
    ABSTIEG: Optional[StrictStr] = None
    ZUSTIEG: Optional[StrictStr] = None
    EINSTIEG: Optional[StrictStr] = None


class WegPayload(BaseModel):
    WEG: str
    GIPFEL_ID: int
    NAME2: Optional[str] = None
    GRDX: Optional[int] = None
    GRDXOU: Optional[int] = None
    GRDXRP: Optional[int] = None
    QW: Optional[int] = None
    TYP: Optional[int] = None
    VAR_ZU: Optional[int] = None
    NOTIZ: Optional[str] = None
    CRUX: Optional[str] = None
    TIPP: Optional[str] = None
    BESCHREIBUNG: Optional[str] = None
    PRIVAT: Optional[str] = None
    GRDSP: Optional[int] = None
    GRDO: Optional[str] = None
    SI: Optional[int] = None
    AUSRICHTUNG: Optional[int] = None
    B: Literal["F", "T"] = "F"
    X: Literal["F", "T"] = "F"
    STATUS: Optional[int] = None
    NR: Optional[int] = None
    EB_TEXT: Optional[str] = None
    EBEG: Optional[int] = None
    A_HEINI: Literal["F", "T"] = "F"
    W_HEINI: Optional[int] = None
    GRDX_HEINI: Optional[int] = None
    GRDXOU_HEINI: Optional[int] = None
    GRDXRP_HEINI: Optional[int] = None
    GRDSP_HEINI: Optional[int] = None
    A_KKF: Literal["F", "T"] = "F"
    W_KKF: Optional[int] = None
    GRDX_KKF: Optional[int] = None
    GRDXOU_KKF: Optional[int] = None
    GRDXRP_KKF: Optional[int] = None
    GRDSP_KKF: Optional[int] = None
    anforderung: Optional[list[int]] = None
    charakter: Optional[list[int]] = None
    eignung: Optional[list[int]] = None
    info: Optional[list[int]] = None
    lage: Optional[list[int]] = None
    neigung: Optional[list[int]] = None
    sicherung: Optional[list[int]] = None
    msl: Optional[WegMslPayload] = None

    @field_validator("WEG")
    @classmethod
    def check_weg_name(cls, v: str) -> str:
        return _validate_non_empty(v)

    @field_validator("PRIVAT")
    @classmethod
    def check_privat(cls, v: Optional[str]) -> Optional[str]:
        return _validate_flag(v)


class SeilschaftEntry(BaseModel):
    PERSON_ID: int
    ART: int
    STIL: Optional[int] = None
    VERSUCH: str = "F"
    V: str = "F"
    GRDXBEG: Optional[int] = None
    POSNR: Optional[int] = None
    NOTIZ: Optional[str] = None

    @field_validator("VERSUCH", "V")
    @classmethod
    def check_flags(cls, v: str) -> str:
        checked = _validate_flag(v)
        assert checked is not None
        return checked


class BegehungPayload(BaseModel):
    WEG_ID: int
    DATUM: str
    NOTIZ: Optional[str] = None
    seilschaft: list[SeilschaftEntry] = Field(default_factory=list)
    GEZ: Optional[int] = Field(default=None, ge=0, le=99)
    POSNR: Optional[int] = None

    @field_validator("DATUM")
    @classmethod
    def check_datum(cls, v: str) -> str:
        return _validate_iso_date(v)


def _normalize_optional_text(v: Optional[str]) -> Optional[str]:
    if v is None:
        return None
    stripped = v.strip()
    return stripped if stripped else None


class TagesnotizCreatePayload(BaseModel):
    DATUM: str
    TITEL: Optional[str] = None
    NOTIZ: Optional[str] = None
    PRIVAT: Optional[str] = None
    DRUCKEN: Optional[str] = None

    @field_validator("DATUM")
    @classmethod
    def check_datum(cls, v: str) -> str:
        return _validate_iso_date(v)

    @field_validator("TITEL", "NOTIZ")
    @classmethod
    def check_text(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(v)

    @field_validator("PRIVAT", "DRUCKEN")
    @classmethod
    def check_flags(cls, v: Optional[str]) -> Optional[str]:
        return _validate_flag(v)

    @model_validator(mode="after")
    def check_has_content(self) -> "TagesnotizCreatePayload":
        if not self.TITEL and not self.NOTIZ:
            raise ValueError("Either TITEL or NOTIZ must be non-empty")
        return self


class TagesnotizUpdatePayload(BaseModel):
    DATUM: Optional[str] = None
    TITEL: Optional[str] = None
    NOTIZ: Optional[str] = None
    PRIVAT: Optional[str] = None
    DRUCKEN: Optional[str] = None

    @field_validator("DATUM")
    @classmethod
    def check_datum(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return _validate_iso_date(v)

    @field_validator("TITEL", "NOTIZ")
    @classmethod
    def check_text(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(v)

    @field_validator("PRIVAT", "DRUCKEN")
    @classmethod
    def check_flags(cls, v: Optional[str]) -> Optional[str]:
        return _validate_flag(v)

    @model_validator(mode="after")
    def check_has_content(self) -> "TagesnotizUpdatePayload":
        if not self.TITEL and not self.NOTIZ:
            raise ValueError("Either TITEL or NOTIZ must be non-empty")
        return self


def _ensure_tagesnotiz_writable(con: sqlite3.Connection) -> None:
    if not _has_table(con, "TAGESNOTIZ"):
        raise HTTPException(
            status_code=503,
            detail="Database lacks TAGESNOTIZ table required for day-note writes.",
        )
    has_pk = any(
        col[5] > 0 for col in con.execute('PRAGMA table_info("TAGESNOTIZ")').fetchall()
    )
    has_nutzer_fk = any(
        fk[2].upper() == "NUTZER"
        for fk in con.execute('PRAGMA foreign_key_list("TAGESNOTIZ")').fetchall()
    )
    if not (has_pk and has_nutzer_fk):
        raise HTTPException(
            status_code=503,
            detail="Database lacks required TAGESNOTIZ primary/foreign key constraints.",
        )


class PersonPayload(BaseModel):
    NAME: Optional[str] = None
    VORNAME: Optional[str] = None
    SPITZNAME: Optional[str] = None
    GEB: Optional[str] = None
    GEST: Optional[str] = None
    NOTIZ: Optional[str] = None
    PRIOR: Optional[int] = None

    @field_validator("NAME", "VORNAME", "SPITZNAME", "NOTIZ")
    @classmethod
    def check_text(cls, v: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(v)

    @field_validator("GEB", "GEST")
    @classmethod
    def check_optional_date(cls, v: Optional[str]) -> Optional[str]:
        cleaned = _normalize_optional_text(v)
        if cleaned is None:
            return None
        return _validate_iso_date(cleaned)

    @model_validator(mode="after")
    def check_has_name(self) -> "PersonPayload":
        if not self.NAME and not self.VORNAME:
            raise ValueError("Either NAME or VORNAME must be non-empty")
        return self


class NutzerCreatePayload(BaseModel):
    PERSON: StrictInt = Field(gt=0)


class HierarchyPayload(BaseModel):
    @field_validator("LAND", "NKZ", "REGION", "GEBIET", "GRUPPE", check_fields=False)
    @classmethod
    def check_name(cls, value: str) -> str:
        return _validate_non_empty(value)

    @field_validator("NAME2", "NOTIZ", check_fields=False)
    @classmethod
    def clean_text(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_optional_text(value)


class LandPayload(HierarchyPayload):
    LAND: str
    NKZ: str
    TYPISCH: Literal["F", "T"] = "F"


class RegionPayload(HierarchyPayload):
    REGION: str
    LAND_ID: Optional[int] = None
    NAME2: Optional[str] = None
    B: Literal["F", "T"] = "F"
    NOTIZ: Optional[str] = None


class GebietPayload(HierarchyPayload):
    GEBIET: str
    REGION_ID: int
    NAME2: Optional[str] = None
    GESTEIN: Optional[int] = None
    SKALA: Optional[int] = None
    Q: Optional[int] = None
    B: Literal["F", "T"] = "F"
    NOTIZ: Optional[str] = None


class GruppePayload(HierarchyPayload):
    GRUPPE: str
    GEBIET_ID: int
    QGR: Optional[int] = None
    KINDFGR: Optional[int] = None
    B: Literal["F", "T"] = "F"
    NOTIZ: Optional[str] = None


class ReorderPayload(BaseModel):
    id: int = Field(gt=0)
    anchor_id: int = Field(gt=0)
    placement: Literal["before", "after"]


class RegionReorderPayload(ReorderPayload):
    parent_id: Optional[int]


class ParentReorderPayload(ReorderPayload):
    parent_id: int = Field(gt=0)


class GipfelReorderPayload(ParentReorderPayload):
    gruppe_id: Optional[int] = None


class DayReorderPayload(ReorderPayload):
    datum: str

    @field_validator("datum")
    @classmethod
    def check_date(cls, value: str) -> str:
        return _validate_iso_date(value)


def _check_reference(con, table: str, value: Optional[int], field: str) -> None:
    if value is None:
        return
    if not _has_column(con, table, "ID"):
        raise HTTPException(status_code=503, detail=f"Required lookup/parent table {table} is unavailable")
    if not con.execute(f'SELECT 1 FROM "{table}" WHERE ID = ?', (value,)).fetchone():
        raise HTTPException(status_code=422, detail=f"Invalid {field}: {value} does not exist in {table}")


def _persist_record(con, table: str, data: dict, record_id: Optional[int] = None) -> int:
    """Persist explicit model fields only; omitted update fields stay untouched."""
    if record_id is None:
        columns = ", ".join(f'"{key}"' for key in data)
        placeholders = ", ".join("?" for _ in data)
        return con.execute(f'INSERT INTO "{table}" ({columns}) VALUES ({placeholders})', tuple(data.values())).lastrowid
    if not con.execute(f'SELECT 1 FROM "{table}" WHERE ID = ?', (record_id,)).fetchone():
        raise HTTPException(status_code=404, detail=f"{table} {record_id} not found")
    if data:
        assignments = ", ".join(f'"{key}" = ?' for key in data)
        con.execute(f'UPDATE "{table}" SET {assignments} WHERE ID = ?', (*data.values(), record_id))
    return record_id


POSITION_SCOPES = {
    "REGIONEN": ("LAND_ID",),
    "GEBIETE": ("REGION_ID",),
    "GIPFEL": ("GEBIET_ID", "GRUPPE_ID"),
    "WEGE": ("GIPFEL_ID",),
    "BEGEHUNGEN": ("DATUM",),
    "SEILSCHAFT": ("BEGEHUNG_ID",),
}


def _position_scope(table: str, record: dict) -> dict:
    return {field: record.get(field) for field in POSITION_SCOPES[table]}


def _position_order_sql(con, table: str, alias: str, fallback: str) -> str:
    if _has_column(con, table, "POSNR"):
        return f"{alias}.POSNR IS NULL, {alias}.POSNR, {alias}.ID"
    return f"{fallback}, {alias}.ID"


def _route_hierarchy_order_sql(con) -> str:
    return ", ".join((
        "l.LAND, l.ID",
        _position_order_sql(con, "REGIONEN", "r", "r.REGION"),
        _position_order_sql(con, "GEBIETE", "ge", "ge.GEBIET"),
        "gp.GRUPPE_ID IS NULL, gg.GRUPPE, gg.ID",
        _position_order_sql(con, "GIPFEL", "gp", "gp.GIPFEL"),
        _position_order_sql(con, "WEGE", "w", "w.GRDX, w.WEG"),
    ))


def _scope_positions(con, table: str, scope: dict, exclude_id: Optional[int] = None) -> list[dict]:
    where = " AND ".join(f'"{field}" IS ?' for field in POSITION_SCOPES[table])
    params = [scope[field] for field in POSITION_SCOPES[table]]
    if exclude_id is not None:
        where += " AND ID != ?"
        params.append(exclude_id)
    return rows(con, f'SELECT ID, POSNR FROM "{table}" WHERE {where} ORDER BY POSNR IS NULL, POSNR, ID', params)


def _store_positions(con, table: str, ids: list[int]) -> None:
    if not con.in_transaction:
        raise RuntimeError("Position updates require a write transaction")
    con.executemany(f'UPDATE "{table}" SET POSNR = ? WHERE ID = ?',
                    [(position, record_id) for position, record_id in enumerate(ids, 1)])


def _append_position(con, table: str, scope: dict, exclude_id: Optional[int] = None) -> int:
    if not con.in_transaction:
        raise RuntimeError("Position allocation requires a write transaction")
    siblings = _scope_positions(con, table, scope, exclude_id)
    if not siblings:
        return 1
    maximum = max((r["POSNR"] for r in siblings if r["POSNR"] is not None), default=0)
    if any(r["POSNR"] is None for r in siblings) or maximum >= 2**63 - 1:
        _store_positions(con, table, [r["ID"] for r in siblings])
        return len(siblings) + 1
    return max(0, maximum) + 1


def _place_record(con, table: str, data: dict, existing: Optional[dict] = None) -> None:
    if table not in POSITION_SCOPES or not _has_column(con, table, "POSNR"):
        return
    destination = _position_scope(table, {**(existing or {}), **data})
    if existing is None or destination != _position_scope(table, existing):
        data["POSNR"] = _append_position(con, table, destination, (existing or {}).get("ID"))
    elif "POSNR" in data and data["POSNR"] != existing.get("POSNR"):
        raise HTTPException(status_code=422, detail="Use the reorder endpoint to change stored position")


def _reorder_records(table: str, entity: str, payload: ReorderPayload, scope: dict):
    fks = {
        "REGIONEN": (("LAND_ID", "LAND", "ID"),),
        "GEBIETE": (("REGION_ID", "REGIONEN", "ID"),),
        "GIPFEL": (("GEBIET_ID", "GEBIETE", "ID"), ("GRUPPE_ID", "GIPFELGRUPPEN", "ID")),
        "WEGE": (("GIPFEL_ID", "GIPFEL", "ID"),),
        "BEGEHUNGEN": (("WEG_ID", "WEGE", "ID"),),
        "SEILSCHAFT": (("BEGEHUNG_ID", "BEGEHUNGEN", "ID"),),
    }[table]
    try:
        with write_db() as con:
            _ensure_table_writable(con, table, ("POSNR", *POSITION_SCOPES[table]), fks)
            if payload.id == payload.anchor_id:
                raise HTTPException(status_code=422, detail="A record cannot be its own reorder anchor")
            existing = {r[0] for r in con.execute(f'SELECT ID FROM "{table}" WHERE ID IN (?, ?)', (payload.id, payload.anchor_id))}
            if existing != {payload.id, payload.anchor_id}:
                raise HTTPException(status_code=404, detail="Moved record or anchor no longer exists")
            ids = [r["ID"] for r in _scope_positions(con, table, scope)]
            if payload.id not in ids or payload.anchor_id not in ids:
                raise HTTPException(status_code=422, detail="Moved record and anchor must belong to the requested scope")
            ids.remove(payload.id)
            index = ids.index(payload.anchor_id) + (1 if payload.placement == "after" else 0)
            ids.insert(index, payload.id)
            _store_positions(con, table, ids)
            return {"entity": entity, "ordered_ids": ids, "parent_id": scope.get(POSITION_SCOPES[table][0]) if table != "BEGEHUNGEN" else None,
                    "gruppe_id": scope.get("GRUPPE_ID"), "datum": scope.get("DATUM")}
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=422, detail=f"Database integrity error: {exc}") from exc


@app.post("/api/regionen/reorder", response_model=ReorderResult)
def reorder_regionen(payload: RegionReorderPayload):
    return _reorder_records("REGIONEN", "regionen", payload, {"LAND_ID": payload.parent_id})


@app.post("/api/gebiete/reorder", response_model=ReorderResult)
def reorder_gebiete(payload: ParentReorderPayload):
    return _reorder_records("GEBIETE", "gebiete", payload, {"REGION_ID": payload.parent_id})


@app.post("/api/gipfel/reorder", response_model=ReorderResult)
def reorder_gipfel(payload: GipfelReorderPayload):
    return _reorder_records("GIPFEL", "gipfel", payload, {"GEBIET_ID": payload.parent_id, "GRUPPE_ID": payload.gruppe_id})


@app.post("/api/wege/reorder", response_model=ReorderResult)
def reorder_wege(payload: ParentReorderPayload):
    return _reorder_records("WEGE", "wege", payload, {"GIPFEL_ID": payload.parent_id})


@app.post("/api/begehungen/reorder", response_model=ReorderResult)
def reorder_begehungen(payload: DayReorderPayload):
    return _reorder_records("BEGEHUNGEN", "begehungen", payload, {"DATUM": payload.datum})


@app.post("/api/seilschaft/reorder", response_model=ReorderResult)
def reorder_seilschaft(payload: ParentReorderPayload):
    return _reorder_records("SEILSCHAFT", "seilschaft", payload, {"BEGEHUNG_ID": payload.parent_id})


def _save_upper_record(table: str, payload: HierarchyPayload, record_id: Optional[int] = None) -> int:
    foreign_keys = {
        "LAND": (),
        "REGIONEN": (("LAND_ID", "LAND", "ID"),),
        "GEBIETE": (("REGION_ID", "REGIONEN", "ID"), ("GESTEIN", "GESTEINE", "ID")),
        "GIPFELGRUPPEN": (("GEBIET_ID", "GEBIETE", "ID"),),
    }[table]
    try:
        with write_db() as con:
            _ensure_table_writable(con, table, tuple(type(payload).model_fields), foreign_keys)
            data = payload.model_dump(exclude_unset=record_id is not None)
            existing = one(con, f'SELECT * FROM "{table}" WHERE ID = ?', (record_id,)) if record_id is not None else None
            if record_id is not None and existing is None:
                raise HTTPException(status_code=404, detail=f"{table} {record_id} not found")
            for field, lookup in {
                "LAND_ID": "LAND", "REGION_ID": "REGIONEN", "GEBIET_ID": "GEBIETE",
                "GESTEIN": "GESTEINE", "SKALA": "SKALEN", "Q": "Q", "QGR": "Q", "KINDFGR": "Q",
            }.items():
                if field in data:
                    _check_reference(con, lookup, data[field], field)
            _place_record(con, table, data, existing)
            saved_id = _persist_record(con, table, data, record_id)
            if table == "GIPFELGRUPPEN" and existing and data.get("GEBIET_ID", existing["GEBIET_ID"]) != existing["GEBIET_ID"]:
                _ensure_table_writable(con, "GIPFEL", ("GEBIET_ID", "GRUPPE_ID"), (
                    ("GEBIET_ID", "GEBIETE", "ID"), ("GRUPPE_ID", "GIPFELGRUPPEN", "ID"),
                ))
                order = "POSNR IS NULL, POSNR, ID" if _has_column(con, "GIPFEL", "POSNR") else "ID"
                members = rows(con, f'SELECT * FROM GIPFEL WHERE GRUPPE_ID = ? ORDER BY {order}', (saved_id,))
                for member in members:
                    moved = {"GEBIET_ID": data["GEBIET_ID"]}
                    _place_record(con, "GIPFEL", moved, member)
                    _persist_record(con, "GIPFEL", moved, member["ID"])
            return saved_id
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=422, detail=f"Database integrity error: {exc}") from exc


def _ensure_personen_writable(con: sqlite3.Connection) -> None:
    if not _has_table(con, "PERSONEN"):
        raise HTTPException(
            status_code=503,
            detail="Database lacks PERSONEN table required for person writes.",
        )
    has_pk = any(
        col[5] > 0 for col in con.execute('PRAGMA table_info("PERSONEN")').fetchall()
    )
    if not has_pk:
        raise HTTPException(
            status_code=503,
            detail="Database lacks required PERSONEN primary key constraint.",
        )


def _ensure_table_writable(
    con: sqlite3.Connection,
    table: str,
    columns: tuple[str, ...],
    foreign_keys: tuple[tuple[str, str, str], ...] = (),
) -> None:
    """Validate affected static schema names without altering the shared core guard."""
    info = con.execute(f'PRAGMA table_info("{table}")').fetchall()
    present = {r[1] for r in info}
    has_id_pk = any(r[1] == "ID" and r[5] > 0 for r in info)
    actual_fks = {
        (r[3], r[2], r[4])
        for r in con.execute(f'PRAGMA foreign_key_list("{table}")').fetchall()
    }
    if not has_id_pk or not set(columns) <= present or not set(foreign_keys) <= actual_fks:
        raise HTTPException(
            status_code=503,
            detail=f"Database lacks required {table} columns or PK/FK constraints. "
                   "Use a canonical database initialized with 'py init_db.py'.",
        )


# ── Lookups ─────────────────────────────────────────────────────────────────

@app.get("/api/owner", response_model=OwnerResponse)
def get_owner():
    with db() as con:
        return {"owner": resolve_owner(con)}


@app.post("/api/nutzer", status_code=201, response_model=Nutzer)
def create_nutzer(payload: NutzerCreatePayload):
    try:
        with write_db() as con:
            _ensure_personen_writable(con)
            _ensure_table_writable(
                con, "NUTZER", ("PERSON",), (("PERSON", "PERSONEN", "ID"),)
            )
            existing_count = con.execute("SELECT COUNT(*) FROM NUTZER").fetchone()[0]
            if existing_count > 0:
                raise HTTPException(
                    status_code=409,
                    detail="A logbook owner (NUTZER) already exists.",
                )
            person = one(
                con,
                "SELECT ID, NAME, VORNAME, SPITZNAME FROM PERSONEN WHERE ID = ?",
                (payload.PERSON,),
            )
            if not person:
                raise HTTPException(
                    status_code=404,
                    detail=f"Person {payload.PERSON} not found",
                )
            if _has_column(con, "NUTZER", "AVATAR"):
                cur = con.execute(
                    'INSERT INTO "NUTZER" ("PERSON", "AVATAR") VALUES (?, ?)',
                    (payload.PERSON, "F"),
                )
            else:
                cur = con.execute(
                    'INSERT INTO "NUTZER" ("PERSON") VALUES (?)',
                    (payload.PERSON,),
                )
            return {
                "ID": int(cur.lastrowid),
                "PERSON": person["ID"],
                "NAME": person["NAME"],
                "VORNAME": person["VORNAME"],
                "SPITZNAME": person["SPITZNAME"],
                "IS_OWNER": True,
            }
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=422, detail=f"Database integrity error: {exc}") from exc


@app.get("/api/laender", response_model=list[Land])
def get_laender():
    with db() as con:
        return rows(con, """
            SELECT l.ID, l.LAND, l.NKZ
            FROM LAND l
            ORDER BY l.LAND, l.ID
        """)


@app.get("/api/laender/{land_id}", response_model=LandDetail)
def get_land_detail(land_id: int):
    with db() as con:
        optional = _optional_columns_sql(con, "LAND", "l", ("TYPISCH",))
        land = one(con, f"SELECT l.ID, l.LAND, l.NKZ, {optional} FROM LAND l WHERE l.ID = ?", (land_id,))
        if not land:
            return JSONResponse({})
        owner_id = _owner_id(con)
        own, own_params = owner_ascent_filter(owner_id, "b.ID", successful_only=True)
        land["N_REGIONEN"] = con.execute(
            "SELECT COUNT(*) FROM REGIONEN WHERE LAND_ID = ?", (land_id,)
        ).fetchone()[0]
        land["N_GEBIETE"] = con.execute(
            "SELECT COUNT(*) FROM GEBIETE g JOIN REGIONEN r ON r.ID = g.REGION_ID WHERE r.LAND_ID = ?",
            (land_id,),
        ).fetchone()[0]
        land["N_GIPFEL"] = con.execute(
            """
            SELECT COUNT(*) FROM GIPFEL gp
            JOIN GEBIETE g ON g.ID = gp.GEBIET_ID
            JOIN REGIONEN r ON r.ID = g.REGION_ID
            WHERE r.LAND_ID = ?
            """,
            (land_id,),
        ).fetchone()[0]
        land["N_WEGE"] = con.execute(
            """
            SELECT COUNT(*) FROM WEGE w
            JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
            JOIN GEBIETE g ON g.ID = gp.GEBIET_ID
            JOIN REGIONEN r ON r.ID = g.REGION_ID
            WHERE r.LAND_ID = ?
            """,
            (land_id,),
        ).fetchone()[0]
        land["N_BEGEHUNGEN"] = con.execute(
            f"""
            SELECT COUNT(*) FROM BEGEHUNGEN b
            JOIN WEGE w ON w.ID = b.WEG_ID
            JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
            JOIN GEBIETE g ON g.ID = gp.GEBIET_ID
            JOIN REGIONEN r ON r.ID = g.REGION_ID
            WHERE {own} AND r.LAND_ID = ?
            """,
            own_params + [land_id],
        ).fetchone()[0]
        land["regionen"] = rows(con, f"""
            SELECT r.ID, r.REGION, r.NAME2,
                   (SELECT COUNT(*) FROM GEBIETE g WHERE g.REGION_ID = r.ID) as N_GEBIETE,
                   (SELECT COUNT(*) FROM WEGE w
                    JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
                    JOIN GEBIETE g ON g.ID = gp.GEBIET_ID
                    WHERE g.REGION_ID = r.ID) as N_WEGE
            FROM REGIONEN r
            WHERE r.LAND_ID = ?
            ORDER BY {_position_order_sql(con, "REGIONEN", "r", "r.REGION")}
        """, (land_id,))
        return land


@app.get("/api/regionen", response_model=list[Region])
def get_regionen(land_id: Optional[int] = None):
    with db() as con:
        sql = """
            SELECT r.ID, r.REGION, r.NAME2, r.LAND_ID, l.LAND
            FROM REGIONEN r LEFT JOIN LAND l ON l.ID = r.LAND_ID
        """
        if land_id:
            return rows(con, sql + f' WHERE r.LAND_ID = ? ORDER BY {_position_order_sql(con, "REGIONEN", "r", "r.REGION")}', (land_id,))
        return rows(con, sql + f' ORDER BY l.LAND, l.ID, {_position_order_sql(con, "REGIONEN", "r", "r.REGION")}')


@app.post("/api/laender", status_code=201, response_model=LandDetail)
def create_land(payload: LandPayload):
    return get_land_detail(_save_upper_record("LAND", payload))


@app.put("/api/laender/{land_id}", response_model=LandDetail)
def update_land(land_id: int, payload: LandPayload):
    return get_land_detail(_save_upper_record("LAND", payload, land_id))


@app.post("/api/regionen", status_code=201, response_model=RegionDetail)
def create_region(payload: RegionPayload):
    return get_region_detail(_save_upper_record("REGIONEN", payload))


@app.put("/api/regionen/{region_id}", response_model=RegionDetail)
def update_region(region_id: int, payload: RegionPayload):
    return get_region_detail(_save_upper_record("REGIONEN", payload, region_id))


@app.post("/api/gebiete", status_code=201, response_model=GebietDetail)
def create_gebiet(payload: GebietPayload):
    return get_gebiet_detail(_save_upper_record("GEBIETE", payload))


@app.put("/api/gebiete/{gebiet_id}", response_model=GebietDetail)
def update_gebiet(gebiet_id: int, payload: GebietPayload):
    return get_gebiet_detail(_save_upper_record("GEBIETE", payload, gebiet_id))


@app.post("/api/gipfelgruppen", status_code=201, response_model=GruppeDetail)
def create_gruppe(payload: GruppePayload):
    return get_gipfelgruppe_detail(_save_upper_record("GIPFELGRUPPEN", payload))


@app.put("/api/gipfelgruppen/{gruppe_id}", response_model=GruppeDetail)
def update_gruppe(gruppe_id: int, payload: GruppePayload):
    return get_gipfelgruppe_detail(_save_upper_record("GIPFELGRUPPEN", payload, gruppe_id))


@app.get("/api/regionen/{region_id}", response_model=RegionDetail)
def get_region_detail(region_id: int):
    with db() as con:
        optional = _optional_columns_sql(con, "REGIONEN", "r", ("B", "POSNR"))
        region = one(con, f"""
            SELECT r.ID, r.REGION, r.NAME2, r.NOTIZ, r.LAND_ID, l.LAND, {optional}
            FROM REGIONEN r
            LEFT JOIN LAND l ON l.ID = r.LAND_ID
            WHERE r.ID = ?
        """, (region_id,))
        if not region:
            return JSONResponse({})
        owner_id = _owner_id(con)
        own, own_params = owner_ascent_filter(owner_id, "b.ID", successful_only=True)
        region["N_GEBIETE"] = con.execute(
            "SELECT COUNT(*) FROM GEBIETE WHERE REGION_ID = ?", (region_id,)
        ).fetchone()[0]
        region["N_GIPFEL"] = con.execute(
            "SELECT COUNT(*) FROM GIPFEL gp JOIN GEBIETE g ON g.ID = gp.GEBIET_ID WHERE g.REGION_ID = ?",
            (region_id,),
        ).fetchone()[0]
        region["N_WEGE"] = con.execute(
            """
            SELECT COUNT(*) FROM WEGE w
            JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
            JOIN GEBIETE g ON g.ID = gp.GEBIET_ID
            WHERE g.REGION_ID = ?
            """,
            (region_id,),
        ).fetchone()[0]
        region["N_BEGEHUNGEN"] = con.execute(
            f"""
            SELECT COUNT(*) FROM BEGEHUNGEN b
            JOIN WEGE w ON w.ID = b.WEG_ID
            JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
            JOIN GEBIETE g ON g.ID = gp.GEBIET_ID
            WHERE {own} AND g.REGION_ID = ?
            """,
            own_params + [region_id],
        ).fetchone()[0]
        region["gebiete"] = rows(con, f"""
            SELECT g.ID, g.GEBIET, g.NAME2,
                   (SELECT COUNT(*) FROM GIPFEL gp WHERE gp.GEBIET_ID = g.ID) as N_GIPFEL,
                   (SELECT COUNT(*) FROM WEGE w
                    JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
                    WHERE gp.GEBIET_ID = g.ID) as N_WEGE
            FROM GEBIETE g
            WHERE g.REGION_ID = ?
            ORDER BY {_position_order_sql(con, "GEBIETE", "g", "g.GEBIET")}
        """, (region_id,))
        return region


@app.get("/api/gebiete", response_model=list[Gebiet])
def get_gebiete(region_id: Optional[int] = None, land_id: Optional[int] = None):
    with db() as con:
        sql = """
            SELECT g.ID, g.GEBIET, g.NAME2, g.REGION_ID, g.NOTIZ,
                   r.REGION, r.LAND_ID, l.LAND, gs.GESTEIN,
                   (SELECT COUNT(*) FROM GIPFEL gp WHERE gp.GEBIET_ID = g.ID) as N_GIPFEL,
                   (SELECT COUNT(*) FROM GIPFEL gp
                    JOIN WEGE w ON w.GIPFEL_ID = gp.ID
                    WHERE gp.GEBIET_ID = g.ID) as N_WEGE
            FROM GEBIETE g
            LEFT JOIN REGIONEN r ON r.ID = g.REGION_ID
            LEFT JOIN LAND l ON l.ID = r.LAND_ID
            LEFT JOIN GESTEINE gs ON gs.ID = g.GESTEIN
        """
        conditions, params = [], []
        if region_id:
            conditions.append("g.REGION_ID = ?")
            params.append(region_id)
        if land_id:
            conditions.append("r.LAND_ID = ?")
            params.append(land_id)
        where = (" WHERE " + " AND ".join(conditions)) if conditions else ""
        return rows(con, sql + where + f' ORDER BY g.REGION_ID, {_position_order_sql(con, "GEBIETE", "g", "g.GEBIET")}', params)


@app.get("/api/gebiete/{gebiet_id}", response_model=GebietDetail)
def get_gebiet_detail(gebiet_id: int):
    with db() as con:
        optional = _optional_columns_sql(con, "GEBIETE", "g", ("Q", "B", "X", "POSNR"))
        gebiet = one(con, f"""
            SELECT g.ID, g.GEBIET, g.NAME2, g.NOTIZ, g.REGION_ID,
                    r.REGION, r.LAND_ID, l.LAND,
                    gs.GESTEIN, sk.SKALA as SKALA, sk.AKZ as SKALA_AKZ,
                    g.GESTEIN AS GESTEIN_ID, g.SKALA AS SKALA_ID, {optional}
            FROM GEBIETE g
            LEFT JOIN REGIONEN r ON r.ID = g.REGION_ID
            LEFT JOIN LAND l ON l.ID = r.LAND_ID
            LEFT JOIN GESTEINE gs ON gs.ID = g.GESTEIN
            LEFT JOIN SKALEN sk ON sk.ID = g.SKALA
            WHERE g.ID = ?
        """, (gebiet_id,))
        if not gebiet:
            return JSONResponse({})
        owner_id = _owner_id(con)
        own, own_params = owner_ascent_filter(owner_id, "b.ID", successful_only=True)
        gebiet["N_GRUPPEN"] = con.execute(
            "SELECT COUNT(*) FROM GIPFELGRUPPEN WHERE GEBIET_ID = ?", (gebiet_id,)
        ).fetchone()[0]
        gebiet["N_GIPFEL"] = con.execute(
            "SELECT COUNT(*) FROM GIPFEL WHERE GEBIET_ID = ?", (gebiet_id,)
        ).fetchone()[0]
        gebiet["N_WEGE"] = con.execute(
            "SELECT COUNT(*) FROM WEGE w JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID WHERE gp.GEBIET_ID = ?",
            (gebiet_id,),
        ).fetchone()[0]
        gebiet["N_BEGEHUNGEN"] = con.execute(
            f"""
            SELECT COUNT(*) FROM BEGEHUNGEN b
            JOIN WEGE w ON w.ID = b.WEG_ID
            JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
            WHERE {own} AND gp.GEBIET_ID = ?
            """,
            own_params + [gebiet_id],
        ).fetchone()[0]
        gebiet["gruppen"] = rows(con, """
            SELECT gg.ID, gg.GRUPPE,
                   (SELECT COUNT(*) FROM GIPFEL gp WHERE gp.GRUPPE_ID = gg.ID) as N_GIPFEL,
                   (SELECT COUNT(*) FROM WEGE w
                    JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
                    WHERE gp.GRUPPE_ID = gg.ID) as N_WEGE
            FROM GIPFELGRUPPEN gg
            WHERE gg.GEBIET_ID = ?
            ORDER BY gg.GRUPPE, gg.ID
        """, (gebiet_id,))
        gebiet["gipfel"] = rows(con, f"""
            SELECT gp.ID, gp.GIPFEL, gp.NAME2, gt.TYP as GIPFELTYP,
                   (SELECT COUNT(*) FROM WEGE w WHERE w.GIPFEL_ID = gp.ID) as N_WEGE,
                   (SELECT COUNT(*) FROM WEGE w
                    JOIN BEGEHUNGEN b ON b.WEG_ID = w.ID
                    WHERE w.GIPFEL_ID = gp.ID AND {own}) as N_BEGEHUNGEN
            FROM GIPFEL gp
            LEFT JOIN GIPFELTYPEN gt ON gt.ID = gp.TYP
            WHERE gp.GEBIET_ID = ? AND gp.GRUPPE_ID IS NULL
            ORDER BY {_position_order_sql(con, "GIPFEL", "gp", "gp.GIPFEL")}
        """, own_params + [gebiet_id])
        return gebiet


@app.get("/api/gipfelgruppen", response_model=list[GruppeLookup])
def get_gipfelgruppen(gebiet_id: Optional[int] = None):
    with db() as con:
        if not _has_table(con, "GIPFELGRUPPEN"):
            return []
        where = " WHERE GEBIET_ID = ?" if gebiet_id is not None else ""
        params = (gebiet_id,) if gebiet_id is not None else ()
        return rows(con, "SELECT ID, GRUPPE, GEBIET_ID FROM GIPFELGRUPPEN" + where + " ORDER BY GRUPPE, ID", params)


@app.get("/api/gipfelgruppen/{gruppe_id}", response_model=GruppeDetail)
def get_gipfelgruppe_detail(gruppe_id: int):
    with db() as con:
        optional = _optional_columns_sql(con, "GIPFELGRUPPEN", "gg", ("QGR", "KINDFGR", "B"))
        gruppe = one(con, f"""
            SELECT gg.ID, gg.GRUPPE, gg.NOTIZ, gg.GEBIET_ID,
                    g.GEBIET, g.REGION_ID, r.REGION, r.LAND_ID, l.LAND, {optional}
            FROM GIPFELGRUPPEN gg
            LEFT JOIN GEBIETE g ON g.ID = gg.GEBIET_ID
            LEFT JOIN REGIONEN r ON r.ID = g.REGION_ID
            LEFT JOIN LAND l ON l.ID = r.LAND_ID
            WHERE gg.ID = ?
        """, (gruppe_id,))
        if not gruppe:
            return JSONResponse({})
        gruppe["KINDFGR_HINT"] = _lookup_text(con, "Q", "K_HINT", gruppe["KINDFGR"])
        owner_id = _owner_id(con)
        own, own_params = owner_ascent_filter(owner_id, "b.ID", successful_only=True)
        gruppe["N_GIPFEL"] = con.execute(
            "SELECT COUNT(*) FROM GIPFEL WHERE GRUPPE_ID = ?", (gruppe_id,)
        ).fetchone()[0]
        gruppe["N_WEGE"] = con.execute(
            "SELECT COUNT(*) FROM WEGE w JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID WHERE gp.GRUPPE_ID = ?",
            (gruppe_id,),
        ).fetchone()[0]
        gruppe["N_BEGEHUNGEN"] = con.execute(
            f"""
            SELECT COUNT(*) FROM BEGEHUNGEN b
            JOIN WEGE w ON w.ID = b.WEG_ID
            JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
            WHERE {own} AND gp.GRUPPE_ID = ?
            """,
            own_params + [gruppe_id],
        ).fetchone()[0]
        gruppe["gipfel"] = rows(con, f"""
            SELECT gp.ID, gp.GIPFEL, gp.NAME2, gt.TYP as GIPFELTYP,
                   (SELECT COUNT(*) FROM WEGE w WHERE w.GIPFEL_ID = gp.ID) as N_WEGE,
                   (SELECT COUNT(*) FROM WEGE w
                    JOIN BEGEHUNGEN b ON b.WEG_ID = w.ID
                    WHERE w.GIPFEL_ID = gp.ID AND {own}) as N_BEGEHUNGEN
            FROM GIPFEL gp
            LEFT JOIN GIPFELTYPEN gt ON gt.ID = gp.TYP
            WHERE gp.GRUPPE_ID = ?
            ORDER BY {_position_order_sql(con, "GIPFEL", "gp", "gp.GIPFEL")}
        """, own_params + [gruppe_id])
        return gruppe


@app.get("/api/grade_lookup", response_model=list[Grade])
def get_grade_lookup():
    with db() as con:
        return rows(con, "SELECT GRDX, GRD, GRDR FROM GRADE ORDER BY GRDX")


@app.get("/api/gradeuiaa", response_model=list[GradeUiaaLookup])
def get_gradeuiaa():
    with db() as con:
        if not _has_column(con, "GRADEUIAA", "GRDXUIAA"):
            return []
        projection = _optional_columns_sql(con, "GRADEUIAA", "g", ("GRDUIAA",))
        return rows(con, f'SELECT g.GRDXUIAA, {projection} FROM "GRADEUIAA" g ORDER BY g.GRDXUIAA')


def _edit_lookup(table: str, columns: tuple[str, ...]):
    """Only called with static table/column names; never returns binary symbols."""
    with db() as con:
        if not _has_column(con, table, "ID"):
            return []
        projection = _optional_columns_sql(con, table, "l", columns)
        return rows(con, f'SELECT l.ID, {projection} FROM "{table}" l ORDER BY l.ID')


@app.get("/api/gesteine", response_model=list[GesteinLookup])
def get_gesteine():
    return _edit_lookup("GESTEINE", ("GESTEIN",))


@app.get("/api/skalen", response_model=list[SkalaLookup])
def get_skalen():
    return _edit_lookup("SKALEN", ("SKALA", "AKZ"))


@app.get("/api/q", response_model=list[QualityLookup])
def get_quality():
    return _edit_lookup("Q", ("Q", "G_HINT", "W_HINT", "K_HINT"))


@app.get("/api/si", response_model=list[SiLookup])
def get_si():
    return _edit_lookup("SI", ("AKZ", "TEXT"))


@app.get("/api/grdsprung", response_model=list[GrdsprungLookup])
def get_grdsprung():
    return _edit_lookup("GRDSPRUNG", ("GRDSP", "TEXT"))


@app.get("/api/ausrichtung", response_model=list[AusrichtungLookup])
def get_ausrichtung():
    return _edit_lookup("AUSRICHTUNG", ("HR", "HRTEXT", "AUSRICHTUNG"))


@app.get("/api/status", response_model=list[StatusLookup])
def get_status():
    return _edit_lookup("STATUS", ("STATUS",))


@app.get("/api/wertungheini", response_model=list[WertungHeiniLookup])
def get_wertungheini():
    return _edit_lookup("WERTUNGHEINI", ("WHEINI", "AZ"))


@app.get("/api/wertungkkf", response_model=list[WertungKkfLookup])
def get_wertungkkf():
    return _edit_lookup("WERTUNGKKF", ("WKKF", "AZ", "WERTUNG", "K"))


@app.get("/api/a", response_model=list[AnforderungLookup])
def get_anforderungen():
    return _edit_lookup("A", ("ANFORDERUNG",))


@app.get("/api/c", response_model=list[CharakterLookup])
def get_charakter():
    return _edit_lookup("C", ("CHARAKTER", "CGRUPPE", "POSNR"))


@app.get("/api/e", response_model=list[EignungLookup])
def get_eignung():
    return _edit_lookup("E", ("EIGNUNG",))


@app.get("/api/info", response_model=list[InfoLookup])
def get_info():
    return _edit_lookup("INFO", ("INFO",))


@app.get("/api/lage", response_model=list[LageLookup])
def get_lage():
    return _edit_lookup("LAGE", ("LAGE",))


@app.get("/api/n", response_model=list[NeigungLookup])
def get_neigung():
    return _edit_lookup("N", ("NEIGUNG",))


@app.get("/api/s", response_model=list[SicherungLookup])
def get_sicherung():
    return _edit_lookup("S", ("SIART", "INSS"))


def _person_columns(con: sqlite3.Connection) -> set[str]:
    return {r[1] for r in con.execute('PRAGMA table_info("PERSONEN")').fetchall()}


def _fetch_person_detail(con: sqlite3.Connection, person_id: int) -> Optional[dict]:
    cols = _person_columns(con)
    opt_select = ", ".join(
        col if col in cols else f"NULL AS {col}"
        for col in ("GEB", "GEST", "NOTIZ", "PRIOR")
    )
    person = one(
        con,
        f"SELECT ID, NAME, VORNAME, SPITZNAME, {opt_select} FROM PERSONEN WHERE ID = ?",
        (person_id,),
    )
    if not person:
        return None

    owner_id = _owner_id(con)
    has_nutzer = _has_table(con, "NUTZER")
    is_owner = owner_id is not None and person_id == owner_id
    is_nutzer = bool(
        has_nutzer
        and one(con, "SELECT 1 AS ok FROM NUTZER WHERE PERSON = ? LIMIT 1", (person_id,))
    )
    is_seilpartner = bool(
        owner_id is not None
        and person_id != owner_id
        and one(
            con,
            """
            SELECT 1 AS ok
            FROM SEILSCHAFT s1
            JOIN SEILSCHAFT s2 ON s2.BEGEHUNG_ID = s1.BEGEHUNG_ID
            WHERE s1.PERSON_ID = ? AND s2.PERSON_ID = ?
            LIMIT 1
            """,
            (owner_id, person_id),
        )
    )

    if owner_id is not None:
        role_cte, role_params = owner_role_cte(owner_id)
        begehungen_rows = rows(
            con,
            f"""
            WITH {role_cte}
            SELECT b.ID, b.DATUM, b.WEG_ID, b.NOTIZ,
                   w.WEG,
                   COALESCE(
                       (SELECT MAX(so.GRDXBEG) FROM SEILSCHAFT so
                        WHERE so.BEGEHUNG_ID = b.ID AND so.PERSON_ID = ? AND so.GRDXBEG > 0),
                       w.GRDX
                   ) AS GRDX,
                   g_eff.GRDR AS GRAD_TEXT,
                   gp.ID AS GIPFEL_ID, gp.GIPFEL,
                   ge.ID AS GEBIET_ID, ge.GEBIET,
                   (SELECT ba.ART FROM SEILSCHAFT sp
                    LEFT JOIN BEGART ba ON ba.ID = sp.ART
                    WHERE sp.BEGEHUNG_ID = b.ID AND sp.PERSON_ID = ?
                    ORDER BY sp.POSNR, sp.ID LIMIT 1) AS ART,
                   (SELECT bs.STIL FROM SEILSCHAFT sp
                    LEFT JOIN BEGSTIL bs ON bs.ID = sp.STIL
                    WHERE sp.BEGEHUNG_ID = b.ID AND sp.PERSON_ID = ?
                    ORDER BY sp.POSNR, sp.ID LIMIT 1) AS STIL,
                   o.is_attempt AS IS_ATTEMPT,
                   {OWNER_ROLE_CASE} AS OWNER_ROLE
            FROM BEGEHUNGEN b
            JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
            JOIN WEGE w ON w.ID = b.WEG_ID
            JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
            LEFT JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID
            LEFT JOIN GRADE g_eff ON g_eff.GRDX = COALESCE(
                (SELECT MAX(so.GRDXBEG) FROM SEILSCHAFT so
                 WHERE so.BEGEHUNG_ID = b.ID AND so.PERSON_ID = ? AND so.GRDXBEG > 0),
                w.GRDX
            )
            WHERE EXISTS (
                SELECT 1 FROM SEILSCHAFT sp
                WHERE sp.BEGEHUNG_ID = b.ID AND sp.PERSON_ID = ?
            )
            ORDER BY b.DATUM DESC, {_position_order_sql(con, "BEGEHUNGEN", "b", "b.ID DESC")}
            """,
            role_params + [owner_id, person_id, person_id, owner_id, person_id],
        )
    else:
        begehungen_rows = rows(
            con,
            f"""
            SELECT b.ID, b.DATUM, b.WEG_ID, b.NOTIZ,
                   w.WEG,
                   COALESCE(
                       (SELECT MAX(sp.GRDXBEG) FROM SEILSCHAFT sp
                        WHERE sp.BEGEHUNG_ID = b.ID AND sp.PERSON_ID = ? AND sp.GRDXBEG > 0),
                       w.GRDX
                   ) AS GRDX,
                   g_eff.GRDR AS GRAD_TEXT,
                   gp.ID AS GIPFEL_ID, gp.GIPFEL,
                   ge.ID AS GEBIET_ID, ge.GEBIET,
                   (SELECT ba.ART FROM SEILSCHAFT sp
                    LEFT JOIN BEGART ba ON ba.ID = sp.ART
                    WHERE sp.BEGEHUNG_ID = b.ID AND sp.PERSON_ID = ?
                    ORDER BY sp.POSNR, sp.ID LIMIT 1) AS ART,
                   (SELECT bs.STIL FROM SEILSCHAFT sp
                    LEFT JOIN BEGSTIL bs ON bs.ID = sp.STIL
                    WHERE sp.BEGEHUNG_ID = b.ID AND sp.PERSON_ID = ?
                    ORDER BY sp.POSNR, sp.ID LIMIT 1) AS STIL,
                   0 AS IS_ATTEMPT,
                   'other' AS OWNER_ROLE
            FROM BEGEHUNGEN b
            JOIN WEGE w ON w.ID = b.WEG_ID
            JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
            LEFT JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID
            LEFT JOIN GRADE g_eff ON g_eff.GRDX = COALESCE(
                (SELECT MAX(sp.GRDXBEG) FROM SEILSCHAFT sp
                 WHERE sp.BEGEHUNG_ID = b.ID AND sp.PERSON_ID = ? AND sp.GRDXBEG > 0),
                w.GRDX
            )
            WHERE EXISTS (
                SELECT 1 FROM SEILSCHAFT sp
                WHERE sp.BEGEHUNG_ID = b.ID AND sp.PERSON_ID = ?
            )
            ORDER BY b.DATUM DESC, {_position_order_sql(con, "BEGEHUNGEN", "b", "b.ID DESC")}
            """,
            [person_id, person_id, person_id, person_id, person_id],
        )

    begehungen: list[dict] = []
    n_begehungen = 0
    n_lead = 0
    n_follow = 0
    n_attempts = 0
    dates: list[str] = []
    max_grdx: Optional[int] = None
    max_grad_text: Optional[str] = None
    area_counts: dict[tuple[int, str], int] = {}

    for row in begehungen_rows:
        is_attempt = bool(row.pop("IS_ATTEMPT"))
        row["VERSUCH"] = is_attempt
        begehungen.append(row)
        if is_attempt:
            n_attempts += 1
        else:
            n_begehungen += 1
            if row["OWNER_ROLE"] == "lead":
                n_lead += 1
            elif row["OWNER_ROLE"] == "follow":
                n_follow += 1
            if row["DATUM"]:
                dates.append(row["DATUM"])
            grdx = row["GRDX"]
            if grdx is not None and grdx > 0 and (max_grdx is None or grdx > max_grdx):
                max_grdx = grdx
                max_grad_text = row["GRAD_TEXT"]
            if row["GEBIET_ID"] is not None and row["GEBIET"]:
                key = (int(row["GEBIET_ID"]), str(row["GEBIET"]))
                area_counts[key] = area_counts.get(key, 0) + 1

    top_areas = [
        {"GEBIET_ID": gid, "GEBIET": name, "N_BEGEHUNGEN": count}
        for (gid, name), count in sorted(
            area_counts.items(), key=lambda kv: (-kv[1], kv[0][1])
        )[:5]
    ]

    person["IS_OWNER"] = is_owner
    person["IS_SEILPARTNER"] = is_seilpartner
    person["IS_NUTZER"] = is_nutzer
    person["summary"] = {
        "N_BEGEHUNGEN": n_begehungen,
        "N_LEAD": n_lead,
        "N_FOLLOW": n_follow,
        "N_ATTEMPTS": n_attempts,
        "ERSTE": min(dates) if dates else None,
        "LETZTE": max(dates) if dates else None,
        "MAX_GRDX": max_grdx,
        "MAX_GRAD_TEXT": max_grad_text,
        "top_areas": top_areas,
    }
    person["begehungen"] = begehungen
    return person


@app.get("/api/personen", response_model=list[Person])
def get_personen():
    with db() as con:
        owner_id = _owner_id(con)
        has_nutzer = _has_table(con, "NUTZER")
        own, p = owner_ascent_filter(owner_id, "s.BEGEHUNG_ID", successful_only=True)

        params: list = list(p) + list(p)
        if owner_id is not None:
            is_owner_sql = "CASE WHEN PERSONEN.ID = ? THEN 1 ELSE 0 END"
            params.append(owner_id)
            is_partner_sql = (
                "CASE WHEN PERSONEN.ID != ? AND EXISTS ("
                "SELECT 1 FROM SEILSCHAFT s1 "
                "JOIN SEILSCHAFT s2 ON s2.BEGEHUNG_ID = s1.BEGEHUNG_ID "
                "WHERE s1.PERSON_ID = ? AND s2.PERSON_ID = PERSONEN.ID"
                ") THEN 1 ELSE 0 END"
            )
            params.extend([owner_id, owner_id])
        else:
            is_owner_sql = "0"
            is_partner_sql = "0"

        is_nutzer_sql = (
            "CASE WHEN EXISTS (SELECT 1 FROM NUTZER n WHERE n.PERSON = PERSONEN.ID) THEN 1 ELSE 0 END"
            if has_nutzer
            else "0"
        )

        items = rows(
            con,
            f"""
            SELECT ID, NAME, VORNAME, SPITZNAME,
                   (SELECT COUNT(*) FROM SEILSCHAFT s
                    WHERE s.PERSON_ID = PERSONEN.ID AND {own}) AS N_BEGEHUNGEN,
                   (SELECT MAX(b.DATUM) FROM SEILSCHAFT s
                    JOIN BEGEHUNGEN b ON b.ID = s.BEGEHUNG_ID
                    WHERE s.PERSON_ID = PERSONEN.ID AND {own}) AS LAST_DATUM,
                   {is_owner_sql} AS IS_OWNER,
                   {is_partner_sql} AS IS_SEILPARTNER,
                   {is_nutzer_sql} AS IS_NUTZER
            FROM PERSONEN
            ORDER BY NAME, VORNAME
            """,
            params,
        )
        for item in items:
            item["IS_OWNER"] = bool(item["IS_OWNER"])
            item["IS_SEILPARTNER"] = bool(item["IS_SEILPARTNER"])
            item["IS_NUTZER"] = bool(item["IS_NUTZER"])
        return items


@app.get("/api/personen/{person_id}", response_model=PersonDetail)
def get_person_detail(person_id: int):
    with db() as con:
        detail = _fetch_person_detail(con, person_id)
        if not detail:
            return JSONResponse({})
        return detail


@app.post("/api/personen", status_code=201, response_model=PersonDetail)
def create_person(payload: PersonPayload):
    try:
        with write_db() as con:
            _ensure_personen_writable(con)
            cols = _person_columns(con)
            data: dict[str, object] = {
                "NAME": payload.NAME,
                "VORNAME": payload.VORNAME,
                "SPITZNAME": payload.SPITZNAME,
            }
            for optional_col in ("GEB", "GEST", "NOTIZ", "PRIOR"):
                if optional_col in cols:
                    data[optional_col] = getattr(payload, optional_col)
            if "PERS_GUID" in cols:
                data["PERS_GUID"] = _new_guid()
            if "X" in cols:
                data["X"] = "F"

            col_sql = ", ".join(f'"{c}"' for c in data)
            placeholders = ", ".join("?" for _ in data)
            cur = con.execute(
                f'INSERT INTO "PERSONEN" ({col_sql}) VALUES ({placeholders})',
                tuple(data.values()),
            )
            return _fetch_person_detail(con, cur.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=422, detail=f"Database integrity error: {exc}") from exc


@app.put("/api/personen/{person_id}", response_model=PersonDetail)
def update_person(person_id: int, payload: PersonPayload):
    try:
        with write_db() as con:
            _ensure_personen_writable(con)
            if not one(con, "SELECT ID FROM PERSONEN WHERE ID = ?", (person_id,)):
                raise HTTPException(status_code=404, detail=f"Person {person_id} not found")
            cols = _person_columns(con)
            data: dict[str, object] = {
                "NAME": payload.NAME,
                "VORNAME": payload.VORNAME,
                "SPITZNAME": payload.SPITZNAME,
            }
            for optional_col in ("GEB", "GEST", "NOTIZ", "PRIOR"):
                if optional_col in cols:
                    data[optional_col] = getattr(payload, optional_col)

            assignments = ", ".join(f'"{c}" = ?' for c in data)
            con.execute(
                f'UPDATE "PERSONEN" SET {assignments} WHERE ID = ?',
                (*data.values(), person_id),
            )
            return _fetch_person_detail(con, person_id)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=422, detail=f"Database integrity error: {exc}") from exc


@app.delete("/api/personen/{person_id}", response_model=DeleteResult)
def delete_person(person_id: int, force: bool = Query(False)):
    try:
        with write_db() as con:
            _ensure_personen_writable(con)
            if not one(con, "SELECT ID FROM PERSONEN WHERE ID = ?", (person_id,)):
                raise HTTPException(status_code=404, detail=f"Person {person_id} not found")

            if _has_table(con, "NUTZER"):
                nutzer_count = con.execute(
                    "SELECT COUNT(*) FROM NUTZER WHERE PERSON = ?", (person_id,)
                ).fetchone()[0]
                if nutzer_count > 0:
                    raise HTTPException(
                        status_code=409,
                        detail={
                            "message": (
                                f"Person {person_id} is linked to a NUTZER logbook user record "
                                "and cannot be deleted."
                            ),
                            "dependents": {"NUTZER": nutzer_count},
                        },
                    )

            seilschaft_count = con.execute(
                "SELECT COUNT(*) FROM SEILSCHAFT WHERE PERSON_ID = ?", (person_id,)
            ).fetchone()[0]
            if seilschaft_count > 0 and not force:
                raise HTTPException(
                    status_code=409,
                    detail={
                        "message": (
                            f"Person {person_id} has dependent rope-team records; "
                            "retry with force=true to remove only their SEILSCHAFT entries "
                            "(BEGEHUNGEN remain intact)."
                        ),
                        "dependents": {"SEILSCHAFT": seilschaft_count},
                    },
                )

            deleted: dict[str, int] = {}
            if seilschaft_count > 0:
                con.execute("DELETE FROM SEILSCHAFT WHERE PERSON_ID = ?", (person_id,))
                deleted["SEILSCHAFT"] = seilschaft_count
            con.execute("DELETE FROM PERSONEN WHERE ID = ?", (person_id,))
            deleted["PERSONEN"] = 1
            return {"deleted": deleted}
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409, detail=f"Cannot delete Person due to foreign key constraint: {exc}"
        ) from exc


@app.get("/api/begart", response_model=list[BegartLookup])
def get_begart():
    with db() as con:
        return rows(con, "SELECT ID, ART, TEXT, V FROM BEGART ORDER BY ID")


@app.get("/api/begstil", response_model=list[BegstilLookup])
def get_begstil():
    with db() as con:
        return rows(con, "SELECT ID, STIL, TEXT, BEWERTUNG, ORIGINAL FROM BEGSTIL ORDER BY ID")


@app.get("/api/gipfeltypen", response_model=list[GipfeltypLookup])
def get_gipfeltypen():
    with db() as con:
        return rows(con, "SELECT ID, TYP, INFO, GIF FROM GIPFELTYPEN ORDER BY ID")


@app.get("/api/wegetypen", response_model=list[WegetypLookup])
def get_wegetypen():
    with db() as con:
        return rows(con, "SELECT ID, WEGTYP FROM WEGETYPEN ORDER BY ID")


# ── Gipfel ───────────────────────────────────────────────────────────────────

@app.get("/api/gipfel", response_model=PageResponse[GipfelListItem])
def get_gipfel(
    gebiet_id: Optional[int] = None,
    search: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
):
    with db() as con:
        own, own_params = owner_ascent_filter(_owner_id(con), successful_only=True)
        conditions, params = [], []
        if gebiet_id:
            conditions.append("gp.GEBIET_ID = ?")
            params.append(gebiet_id)
        if search:
            conditions.append("(gp.GIPFEL LIKE ? OR gp.NAME2 LIKE ?)")
            params += [f"%{search}%", f"%{search}%"]

        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        total = con.execute(
            f"SELECT COUNT(*) FROM GIPFEL gp {where}", params
        ).fetchone()[0]

        group_order = "gp.GRUPPE_ID, " if _has_column(con, "GIPFEL", "GRUPPE_ID") else ""
        sql = f"""
            SELECT gp.ID, gp.GIPFEL, gp.NAME2, gp.H, gp.GPS_B, gp.GPS_L,
                   ge.GEBIET, ge.ID as GEBIET_ID,
                   gt.TYP as GIPFELTYP,
                   (SELECT COUNT(*) FROM WEGE w WHERE w.GIPFEL_ID = gp.ID) as N_WEGE,
                   (SELECT COUNT(*) FROM WEGE w
                    JOIN BEGEHUNGEN b ON b.WEG_ID = w.ID
                    WHERE w.GIPFEL_ID = gp.ID AND {own}) as N_BEGEHUNGEN
            FROM GIPFEL gp
            LEFT JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID
            LEFT JOIN GIPFELTYPEN gt ON gt.ID = gp.TYP
            {where}
            ORDER BY ge.GEBIET, ge.ID, {group_order}{_position_order_sql(con, "GIPFEL", "gp", "gp.GIPFEL")}
            LIMIT ? OFFSET ?
        """
        params = own_params + params + [page_size, (page - 1) * page_size]
        return {"total": total, "page": page, "page_size": page_size, "items": rows(con, sql, params)}


def _table_columns(con: sqlite3.Connection, table_name: str) -> set[str]:
    return {r[1] for r in con.execute(f'PRAGMA table_info("{table_name}")').fetchall()}


def _optional_columns_sql(con, table: str, alias: str, columns: tuple[str, ...]) -> str:
    """Project optional columns from trusted schema names without requiring a full DB."""
    existing = _table_columns(con, table)
    return ", ".join(
        f'{alias}."{col}" AS "{col}"' if col in existing else f'NULL AS "{col}"'
        for col in columns
    )


def _lookup_text(con, table: str, column: str, value: Optional[int]) -> Optional[str]:
    if value is None or not {"ID", column} <= _table_columns(con, table):
        return None
    row = con.execute(f'SELECT "{column}" FROM "{table}" WHERE ID = ?', (value,)).fetchone()
    return row[0] if row else None


def _weg_msl_summary_sql(
    con: sqlite3.Connection, existing: set[str], weg_cols: set[str]
) -> tuple[str, str]:
    """Build schema-aware grouped MSL summary and route-type SQL fragments (1:1 per route)."""
    selects: list[str] = []
    joins: list[str] = []

    if "TYP" in weg_cols:
        selects.append("w.TYP")
        if "WEGETYPEN" in existing and {"ID", "WEGTYP"} <= _table_columns(con, "WEGETYPEN"):
            selects.append("wt.WEGTYP as TYP_TEXT")
            joins.append("LEFT JOIN WEGETYPEN wt ON wt.ID = w.TYP")
        else:
            selects.append("NULL as TYP_TEXT")
    else:
        selects.append("NULL as TYP, NULL as TYP_TEXT")

    msl_cols = _table_columns(con, "MSL") if "MSL" in existing else set()
    if "WEG_ID" in msl_cols:
        nsl_expr = "CASE WHEN COUNT(*) = 1 THEN MAX(NSL) ELSE NULL END" if "NSL" in msl_cols else "NULL"
        l_expr = "CASE WHEN COUNT(*) = 1 THEN MAX(L) ELSE NULL END" if "L" in msl_cols else "NULL"
        selects.append(
            "COALESCE(msl_sum.MSL_COUNT, 0) as MSL_COUNT, "
            "msl_sum.MSL_NSL as MSL_NSL, msl_sum.MSL_L as MSL_L"
        )
        joins.append(
            "LEFT JOIN ("
            f"SELECT WEG_ID, COUNT(*) as MSL_COUNT, {nsl_expr} as MSL_NSL, {l_expr} as MSL_L "
            "FROM MSL GROUP BY WEG_ID"
            ") msl_sum ON msl_sum.WEG_ID = w.ID"
        )
    else:
        selects.append("NULL as MSL_COUNT, NULL as MSL_NSL, NULL as MSL_L")

    return ", ".join(selects), "\n".join(joins)


def _weg_inline_metadata_sql(
    con: sqlite3.Connection, existing: set[str], weg_cols: set[str]
) -> tuple[str, str]:
    """Build defensive SELECT and JOIN fragments for inline route row metadata."""
    selects: list[str] = []
    joins: list[str] = []

    if "GRDSP" in weg_cols:
        selects.append("w.GRDSP")
        if "GRDSPRUNG" in existing:
            selects.append("CASE WHEN w.GRDSP > 0 THEN gsp.TEXT ELSE NULL END as GRDSP_TEXT")
            joins.append("LEFT JOIN GRDSPRUNG gsp ON gsp.ID = w.GRDSP AND w.GRDSP > 0")
        else:
            selects.append("NULL as GRDSP_TEXT")
    else:
        selects.append("NULL as GRDSP, NULL as GRDSP_TEXT")

    selects.append("w.GRDO" if "GRDO" in weg_cols else "NULL as GRDO")

    if "STATUS" in weg_cols:
        selects.append("w.STATUS")
        if "STATUS" in existing:
            selects.append("CASE WHEN w.STATUS > 0 THEN st.STATUS ELSE NULL END as STATUS_TEXT")
            joins.append("LEFT JOIN STATUS st ON st.ID = w.STATUS AND w.STATUS > 0")
        else:
            selects.append("NULL as STATUS_TEXT")
    else:
        selects.append("NULL as STATUS, NULL as STATUS_TEXT")

    msl_select, msl_joins = _weg_msl_summary_sql(con, existing, weg_cols)
    selects.append(msl_select)
    if msl_joins:
        joins.append(msl_joins)

    return ", ".join(selects), "\n".join(joins)


def _fetch_gipfel_detail(con, gipfel_id: int):
    gipfel = one(con, """
        SELECT gp.*, gg.GRUPPE,
               ge.GEBIET, ge.REGION_ID,
               r.REGION, r.LAND_ID, l.LAND,
               gt.TYP as GIPFELTYP
        FROM GIPFEL gp
        LEFT JOIN GIPFELGRUPPEN gg ON gg.ID = gp.GRUPPE_ID
        LEFT JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID
        LEFT JOIN REGIONEN r ON r.ID = ge.REGION_ID
        LEFT JOIN LAND l ON l.ID = r.LAND_ID
        LEFT JOIN GIPFELTYPEN gt ON gt.ID = gp.TYP
        WHERE gp.ID = ?
    """, (gipfel_id,))
    if not gipfel:
        return None
    gipfel["KINDF_HINT"] = _lookup_text(con, "Q", "K_HINT", gipfel.get("KINDF"))
    status = gipfel.get("STATUS")
    gipfel["STATUS_TEXT"] = _lookup_text(con, "STATUS", "STATUS", status) if status and status > 0 else None
    owner_id = _owner_id(con)
    gipfel.update(_owner_summit_progress(con, owner_id, gipfel_id))
    own, own_params = owner_ascent_filter(owner_id, successful_only=True)
    existing = _existing_tables(con)
    if not {"ID", "STATUS"} <= _table_columns(con, "STATUS"):
        existing.discard("STATUS")
    weg_cols = _table_columns(con, "WEGE")
    inline_select, inline_joins = _weg_inline_metadata_sql(con, existing, weg_cols)
    wege = rows(con, f"""
        SELECT w.ID, w.WEG, w.NAME2, w.GRDX, g.GRDR as GRAD_TEXT, w.GRDXOU, w.GRDXRP,
               {inline_select},
               w.QW, w.NOTIZ, w.CRUX, w.TIPP,
               (SELECT COUNT(*) FROM BEGEHUNGEN b
                WHERE b.WEG_ID = w.ID AND {own}) as N_BEGEHUNGEN
        FROM WEGE w
        LEFT JOIN GRADE g ON g.GRDX = w.GRDX
        {inline_joins}
        WHERE w.GIPFEL_ID = ?
        ORDER BY {_position_order_sql(con, "WEGE", "w", "w.GRDX, w.WEG")}
    """, own_params + [gipfel_id])
    gipfel["wege"] = wege
    return gipfel


def _is_valid_wgs84(lat: object, lon: object) -> bool:
    if lat is None or lon is None or isinstance(lat, bool) or isinstance(lon, bool):
        return False
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return False
    return (
        math.isfinite(lat_f)
        and math.isfinite(lon_f)
        and -90.0 <= lat_f <= 90.0
        and -180.0 <= lon_f <= 180.0
    )


@app.get("/api/gipfel/map", response_model=SummitMapResponse)
def get_gipfel_map(
    land_id: Optional[int] = None,
    region_id: Optional[int] = None,
    gebiet_id: Optional[int] = None,
    gruppe_id: Optional[int] = None,
    grdmin: Optional[int] = None,
    grdmax: Optional[int] = None,
    search: Optional[str] = None,
    only_mine: bool = False,
):
    with db() as con:
        owner_id = _owner_id(con)
        role_cte, role_params = owner_role_cte(owner_id)

        existing = _existing_tables(con)
        has_gps = _has_column(con, "GIPFEL", "GPS_B") and _has_column(con, "GIPFEL", "GPS_L")
        has_name2 = _has_column(con, "GIPFEL", "NAME2")
        has_h = _has_column(con, "GIPFEL", "H")
        has_typ = _has_column(con, "GIPFEL", "TYP") and "GIPFELTYPEN" in existing
        has_gruppe = _has_column(con, "GIPFEL", "GRUPPE_ID") and "GIPFELGRUPPEN" in existing
        has_weg_name2 = "WEGE" in existing and _has_column(con, "WEGE", "NAME2")

        conditions: list[str] = []
        params: list = []

        if land_id is not None:
            conditions.append("r.LAND_ID = ?")
            params.append(land_id)
        if region_id is not None:
            conditions.append("ge.REGION_ID = ?")
            params.append(region_id)
        if gebiet_id is not None:
            conditions.append("gp.GEBIET_ID = ?")
            params.append(gebiet_id)
        if gruppe_id is not None:
            if has_gruppe:
                conditions.append("gp.GRUPPE_ID = ?")
                params.append(gruppe_id)
            else:
                conditions.append("1 = 0")

        route_conditions: list[str] = []
        route_params: list = []
        if grdmin is not None:
            route_conditions.append("w.GRDX >= ?")
            route_params.append(grdmin)
        if grdmax is not None:
            route_conditions.append("w.GRDX <= ?")
            route_params.append(grdmax)
        if only_mine and owner_id is not None:
            route_conditions.append(
                "EXISTS (SELECT 1 FROM BEGEHUNGEN b "
                "JOIN SEILSCHAFT s ON s.BEGEHUNG_ID = b.ID "
                "WHERE b.WEG_ID = w.ID AND s.PERSON_ID = ?)"
            )
            route_params.append(owner_id)

        if search:
            like = f"%{search}%"
            summit_search_parts = ["gp.GIPFEL LIKE ?"]
            summit_search_params = [like]
            if has_name2:
                summit_search_parts.append("gp.NAME2 LIKE ?")
                summit_search_params.append(like)
            if has_gruppe:
                summit_search_parts.append("gg.GRUPPE LIKE ?")
                summit_search_params.append(like)

            weg_search_parts = ["w.WEG LIKE ?"]
            weg_search_params = [like]
            if has_weg_name2:
                weg_search_parts.append("w.NAME2 LIKE ?")
                weg_search_params.append(like)

            if route_conditions:
                combined_search = " OR ".join(weg_search_parts + summit_search_parts)
                route_conditions.append(f"({combined_search})")
                route_params.extend(weg_search_params + summit_search_params)
            else:
                summit_expr = " OR ".join(summit_search_parts)
                weg_expr = " OR ".join(weg_search_parts)
                conditions.append(
                    f"({summit_expr} OR EXISTS (SELECT 1 FROM WEGE w "
                    f"WHERE w.GIPFEL_ID = gp.ID AND ({weg_expr})))"
                )
                params.extend(summit_search_params + weg_search_params)

        if route_conditions:
            conditions.append(
                "EXISTS (SELECT 1 FROM WEGE w WHERE w.GIPFEL_ID = gp.ID AND "
                + " AND ".join(route_conditions)
                + ")"
            )
            params.extend(route_params)

        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""

        name2_expr = "gp.NAME2" if has_name2 else "NULL"
        gps_b_expr = "gp.GPS_B" if has_gps else "NULL"
        gps_l_expr = "gp.GPS_L" if has_gps else "NULL"
        h_expr = "gp.H" if has_h else "NULL"
        typ_expr = "gt.TYP" if has_typ else "NULL"
        typ_join = "LEFT JOIN GIPFELTYPEN gt ON gt.ID = gp.TYP" if has_typ else ""
        gruppe_id_expr = "gp.GRUPPE_ID" if has_gruppe else "NULL"
        gruppe_name_expr = "gg.GRUPPE" if has_gruppe else "NULL"
        gruppe_join = "LEFT JOIN GIPFELGRUPPEN gg ON gg.ID = gp.GRUPPE_ID" if has_gruppe else ""
        group_order = "gp.GRUPPE_ID, " if has_gruppe else ""

        if owner_id is not None:
            n_beg_expr = "COALESCE(ast.N_OWN_BEG, 0)"
            status_expr = """CASE
                WHEN COALESCE(ast.HAS_LEAD, 0) = 1 THEN 'led'
                WHEN COALESCE(ast.HAS_SUCCESS, 0) = 1 THEN 'follow'
                WHEN COALESCE(ast.HAS_ATTEMPT, 0) = 1 THEN 'attempt'
                ELSE 'unclimbed'
            END"""
        else:
            n_beg_expr = "COALESCE(ast.N_ALL_BEG, 0)"
            status_expr = """CASE
                WHEN COALESCE(ast.N_ALL_BEG, 0) > 0 THEN 'climbed'
                ELSE 'unclimbed'
            END"""

        sql = f"""
            WITH {role_cte},
            route_counts AS (
                SELECT GIPFEL_ID, COUNT(*) AS N_WEGE
                FROM WEGE
                GROUP BY GIPFEL_ID
            ),
            ascent_stats AS (
                SELECT w.GIPFEL_ID,
                       COUNT(b.ID) AS N_ALL_BEG,
                       SUM(CASE WHEN o.BEGEHUNG_ID IS NOT NULL AND o.is_attempt = 0 THEN 1 ELSE 0 END) AS N_OWN_BEG,
                       MAX(CASE WHEN o.BEGEHUNG_ID IS NOT NULL AND o.is_attempt = 0 AND o.is_lead = 1 THEN 1 ELSE 0 END) AS HAS_LEAD,
                       MAX(CASE WHEN o.BEGEHUNG_ID IS NOT NULL AND o.is_attempt = 0 THEN 1 ELSE 0 END) AS HAS_SUCCESS,
                       MAX(CASE WHEN o.BEGEHUNG_ID IS NOT NULL AND o.is_attempt = 1 THEN 1 ELSE 0 END) AS HAS_ATTEMPT
                FROM BEGEHUNGEN b
                JOIN WEGE w ON w.ID = b.WEG_ID
                LEFT JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
                GROUP BY w.GIPFEL_ID
            )
            SELECT gp.ID, gp.GIPFEL, {name2_expr} AS NAME2,
                   {gps_b_expr} AS GPS_B, {gps_l_expr} AS GPS_L,
                   {h_expr} AS H, {typ_expr} AS GIPFELTYP,
                   {gruppe_id_expr} AS GRUPPE_ID, {gruppe_name_expr} AS GRUPPE,
                   ge.ID AS GEBIET_ID, ge.GEBIET,
                   r.ID AS REGION_ID, r.REGION,
                   l.ID AS LAND_ID, l.LAND,
                   COALESCE(rc.N_WEGE, 0) AS N_WEGE,
                   {n_beg_expr} AS N_BEGEHUNGEN,
                   {status_expr} AS STATUS
            FROM GIPFEL gp
            {gruppe_join}
            LEFT JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID
            LEFT JOIN REGIONEN r ON r.ID = ge.REGION_ID
            LEFT JOIN LAND l ON l.ID = r.LAND_ID
            {typ_join}
            LEFT JOIN route_counts rc ON rc.GIPFEL_ID = gp.ID
            LEFT JOIN ascent_stats ast ON ast.GIPFEL_ID = gp.ID
            {where}
            ORDER BY ge.GEBIET, ge.ID, {group_order}{_position_order_sql(con, "GIPFEL", "gp", "gp.GIPFEL")}
        """
        all_rows = rows(con, sql, role_params + params)

        items: list[dict] = []
        unpositioned_items: list[dict] = []
        for row in all_rows:
            if _is_valid_wgs84(row["GPS_B"], row["GPS_L"]):
                row["GPS_B"] = float(row["GPS_B"])
                row["GPS_L"] = float(row["GPS_L"])
                items.append(row)
            else:
                unpositioned_items.append(
                    {
                        "ID": row["ID"],
                        "GIPFEL": row["GIPFEL"],
                        "NAME2": row["NAME2"],
                        "GEBIET_ID": row["GEBIET_ID"],
                        "GEBIET": row["GEBIET"],
                        "STATUS": row["STATUS"],
                    }
                )

        return {
            "total": len(all_rows),
            "positioned": len(items),
            "unpositioned": len(unpositioned_items),
            "items": items,
            "unpositioned_items": unpositioned_items,
        }


@app.get("/api/gipfel/{gipfel_id}", response_model=GipfelDetail)
def get_gipfel_detail(gipfel_id: int):
    with db() as con:
        detail = _fetch_gipfel_detail(con, gipfel_id)
        return detail if detail is not None else JSONResponse({})


@app.post("/api/gipfel", status_code=201, response_model=GipfelDetail)
def create_gipfel(payload: GipfelPayload):
    try:
        with write_db() as con:
            data = payload.model_dump(exclude_unset=True)
            data.update(B=data.get("B", "F"), X=data.get("X", "F"), PRIVAT=data.get("PRIVAT") or "F",
                        INDATE=_now_tb_timestamp(), LASTUPDATE=_now_tb_timestamp())
            _validate_gipfel_data(con, data)
            _place_record(con, "GIPFEL", data)
            new_id = _persist_record(con, "GIPFEL", data)
            return _fetch_gipfel_detail(con, new_id)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=422, detail=f"Database integrity error: {exc}") from exc


@app.put("/api/gipfel/{gipfel_id}", response_model=GipfelDetail)
def update_gipfel(gipfel_id: int, payload: GipfelPayload):
    try:
        with write_db() as con:
            existing = one(con, "SELECT * FROM GIPFEL WHERE ID = ?", (gipfel_id,))
            if not existing:
                raise HTTPException(status_code=404, detail=f"Gipfel {gipfel_id} not found")
            data = payload.model_dump(exclude_unset=True)
            if data.get("PRIVAT", "F") is None:
                data.pop("PRIVAT")
            data["LASTUPDATE"] = _now_tb_timestamp()
            _validate_gipfel_data(con, data, existing)
            _place_record(con, "GIPFEL", data, existing)
            _persist_record(con, "GIPFEL", data, gipfel_id)
            return _fetch_gipfel_detail(con, gipfel_id)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=422, detail=f"Database integrity error: {exc}") from exc


def _check_quality(con, value: Optional[int], field: str) -> None:
    if value is None:
        return
    if not -2 <= value <= 3:
        raise HTTPException(status_code=422, detail=f"Invalid {field}: expected a quality index -2..3")
    # Supported minimal TB6 schemas lack Q; its fixed quality scale still applies.
    if _has_table(con, "Q"):
        _check_reference(con, "Q", value, field)


def _validate_gipfel_data(con, data: dict, existing: Optional[dict] = None):
    _ensure_table_writable(con, "GIPFEL", tuple(data), (("GEBIET_ID", "GEBIETE", "ID"),))
    _check_reference(con, "GEBIETE", data["GEBIET_ID"], "GEBIET_ID")
    if "TYP" in data:
        _check_reference(con, "GIPFELTYPEN", data["TYP"], "TYP")
    for field in ("QG", "KINDF"):
        if field in data:
            _check_quality(con, data[field], field)
    if "STATUS" in data and data["STATUS"] not in (None, 0):
        _check_reference(con, "STATUS", data["STATUS"], "STATUS")
    group_id = data.get("GRUPPE_ID", (existing or {}).get("GRUPPE_ID"))
    if group_id is not None:
        _check_reference(con, "GIPFELGRUPPEN", group_id, "GRUPPE_ID")
        group = one(con, "SELECT GEBIET_ID FROM GIPFELGRUPPEN WHERE ID = ?", (group_id,))
        if group["GEBIET_ID"] != data["GEBIET_ID"]:
            raise HTTPException(status_code=422, detail="GRUPPE_ID must belong to GEBIET_ID; explicitly clear or replace the group")


@app.delete("/api/gipfel/{gipfel_id}", response_model=DeleteResult)
def delete_gipfel(gipfel_id: int, force: bool = Query(False)):
    try:
        with write_db() as con:
            if not one(con, "SELECT ID FROM GIPFEL WHERE ID = ?", (gipfel_id,)):
                raise HTTPException(status_code=404, detail=f"Gipfel {gipfel_id} not found")
            existing = _existing_tables(con)
            weg_ids = [
                r[0]
                for r in con.execute(
                    "SELECT ID FROM WEGE WHERE GIPFEL_ID = ?", (gipfel_id,)
                ).fetchall()
            ]
            dependents: dict[str, int] = {}
            if weg_ids:
                dependents["WEGE"] = len(weg_ids)
                dependents.update(_count_weg_dependents(con, weg_ids, existing))

            if dependents and not force:
                raise HTTPException(
                    status_code=409,
                    detail={
                        "message": (
                            f"Gipfel {gipfel_id} has dependent records; "
                            "retry with force=true to cascade delete."
                        ),
                        "dependents": dependents,
                    },
                )

            deleted = _delete_wege_cascade(con, weg_ids, existing) if weg_ids else {}
            con.execute("DELETE FROM GIPFEL WHERE ID = ?", (gipfel_id,))
            deleted["GIPFEL"] = 1
            return {"deleted": deleted}
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409, detail=f"Cannot delete Gipfel due to foreign key constraint: {exc}"
        ) from exc


# ── Wege ─────────────────────────────────────────────────────────────────────

_WEG_HIERARCHY_JOINS = """
    FROM WEGE w
    JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
    LEFT JOIN GIPFELGRUPPEN gg ON gg.ID = gp.GRUPPE_ID
    LEFT JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID
    LEFT JOIN REGIONEN r ON r.ID = ge.REGION_ID
    LEFT JOIN LAND l ON l.ID = r.LAND_ID
"""

_WEG_TREE_LEVELS = {"land", "region", "gebiet", "gebiet_children", "gruppe_gipfel", "wege"}


def _weg_filter_sql(
    *,
    land_id: Optional[int] = None,
    region_id: Optional[int] = None,
    gebiet_id: Optional[int] = None,
    gruppe_id: Optional[int] = None,
    gipfel_id: Optional[int] = None,
    grdx_min: Optional[int] = None,
    grdx_max: Optional[int] = None,
    search: Optional[str] = None,
    only_mine: bool = False,
    owner_id: Optional[int] = None,
) -> tuple[list[str], list]:
    conditions: list[str] = []
    params: list = []
    if land_id:
        conditions.append("r.LAND_ID = ?")
        params.append(land_id)
    if region_id:
        conditions.append("ge.REGION_ID = ?")
        params.append(region_id)
    if gebiet_id:
        conditions.append("gp.GEBIET_ID = ?")
        params.append(gebiet_id)
    if gruppe_id:
        conditions.append("gp.GRUPPE_ID = ?")
        params.append(gruppe_id)
    if gipfel_id:
        conditions.append("w.GIPFEL_ID = ?")
        params.append(gipfel_id)
    if grdx_min is not None:
        conditions.append("w.GRDX >= ?")
        params.append(grdx_min)
    if grdx_max is not None:
        conditions.append("w.GRDX <= ?")
        params.append(grdx_max)
    if search:
        conditions.append("(w.WEG LIKE ? OR w.NAME2 LIKE ? OR gp.GIPFEL LIKE ? OR gg.GRUPPE LIKE ?)")
        like = f"%{search}%"
        params += [like, like, like, like]
    if only_mine and owner_id is not None:
        conditions.append(
            "w.ID IN (SELECT b.WEG_ID FROM BEGEHUNGEN b "
            "JOIN SEILSCHAFT s ON s.BEGEHUNG_ID = b.ID "
            "WHERE s.PERSON_ID = ?)"
        )
        params.append(owner_id)
    return conditions, params


@app.get("/api/wege", response_model=PageResponse[WegListItem])
def get_wege(
    land_id: Optional[int] = None,
    region_id: Optional[int] = None,
    gebiet_id: Optional[int] = None,
    gruppe_id: Optional[int] = None,
    gipfel_id: Optional[int] = None,
    grdx_min: Optional[int] = None,
    grdx_max: Optional[int] = None,
    search: Optional[str] = None,
    only_mine: bool = False,
    page: int = 1,
    page_size: int = 50,
):
    with db() as con:
        owner_id = _owner_id(con)
        own, own_params = owner_ascent_filter(owner_id, successful_only=True)
        conditions, params = _weg_filter_sql(
            land_id=land_id,
            region_id=region_id,
            gebiet_id=gebiet_id,
            gruppe_id=gruppe_id,
            gipfel_id=gipfel_id,
            grdx_min=grdx_min,
            grdx_max=grdx_max,
            search=search,
            only_mine=only_mine,
            owner_id=owner_id,
        )
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        count_sql = f"SELECT COUNT(*) {_WEG_HIERARCHY_JOINS} {where}"
        total = con.execute(count_sql, params).fetchone()[0]

        existing = _existing_tables(con)
        weg_cols = _table_columns(con, "WEGE")
        inline_select, inline_joins = _weg_inline_metadata_sql(con, existing, weg_cols)
        sql = f"""
            SELECT w.ID, w.WEG, w.NAME2, w.GRDX, g.GRDR as GRAD_TEXT,
                   w.GRDXOU, gou.GRDR as GRAD_OU_TEXT,
                   w.GRDXRP, grp.GRDR as GRAD_RP_TEXT,
                   {inline_select},
                   w.QW, w.BESCHREIBUNG, w.CRUX, w.TIPP,
                   gp.GIPFEL, gp.ID as GIPFEL_ID,
                   gg.ID as GRUPPE_ID, gg.GRUPPE,
                   ge.GEBIET, ge.ID as GEBIET_ID,
                   r.ID as REGION_ID, r.REGION,
                   l.ID as LAND_ID, l.LAND,
                   (SELECT COUNT(*) FROM BEGEHUNGEN b
                    WHERE b.WEG_ID = w.ID AND {own}) as N_BEGEHUNGEN,
                   (SELECT GROUP_CONCAT(c.CHARAKTER, ', ')
                    FROM VC vc JOIN "C" c ON c.ID = vc.C
                    WHERE vc.WEG_ID = w.ID) as CHARAKTER,
                   (SELECT GROUP_CONCAT(s.SIART, ', ')
                    FROM VS vs JOIN S s ON s.ID = vs.S
                    WHERE vs.WEG_ID = w.ID) as SICHERUNG
            {_WEG_HIERARCHY_JOINS}
            LEFT JOIN GRADE g ON g.GRDX = w.GRDX
            LEFT JOIN GRADE gou ON gou.GRDX = w.GRDXOU
            LEFT JOIN GRADE grp ON grp.GRDX = w.GRDXRP
            {inline_joins}
            {where}
            ORDER BY {_route_hierarchy_order_sql(con)}
            LIMIT ? OFFSET ?
        """
        query_params = own_params + params + [page_size, (page - 1) * page_size]
        return {"total": total, "page": page, "page_size": page_size, "items": rows(con, sql, query_params)}


def _geographic_filter_path(con, filters: dict[str, Optional[int]]) -> Optional[dict]:
    lookups = (
        ("gipfel_id", '''SELECT gp.ID AS gipfel_id, gp.GRUPPE_ID AS gruppe_id, gp.GEBIET_ID AS gebiet_id,
                        ge.REGION_ID AS region_id, r.LAND_ID AS land_id FROM GIPFEL gp
                        LEFT JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID LEFT JOIN REGIONEN r ON r.ID = ge.REGION_ID WHERE gp.ID = ?'''),
        ("gruppe_id", '''SELECT gg.ID AS gruppe_id, gg.GEBIET_ID AS gebiet_id, ge.REGION_ID AS region_id, r.LAND_ID AS land_id
                        FROM GIPFELGRUPPEN gg LEFT JOIN GEBIETE ge ON ge.ID = gg.GEBIET_ID
                        LEFT JOIN REGIONEN r ON r.ID = ge.REGION_ID WHERE gg.ID = ?'''),
        ("gebiet_id", '''SELECT ge.ID AS gebiet_id, ge.REGION_ID AS region_id, r.LAND_ID AS land_id
                        FROM GEBIETE ge LEFT JOIN REGIONEN r ON r.ID = ge.REGION_ID WHERE ge.ID = ?'''),
        ("region_id", 'SELECT ID AS region_id, LAND_ID AS land_id FROM REGIONEN WHERE ID = ?'),
        ("land_id", 'SELECT ID AS land_id FROM LAND WHERE ID = ?'),
    )
    for key, query in lookups:
        if filters[key] is not None:
            path = one(con, query, (filters[key],))
            if path is None or any(value is not None and path.get(field) != value for field, value in filters.items()):
                return None
            return path
    return {}


def _unfiltered_wege_tree(con, level: str, parent_id: Optional[int], conditions: list[str], params: list, filters: dict):
    path = _geographic_filter_path(con, filters)
    if path is None:
        return {"level": level, **({"gruppen": [], "gipfel": []} if level == "gebiet_children" else {"items": []})}
    definitions = {
        "land": ("LAND", "LAND", "l.ID", 'LAND node', None, {"land_id": "node.ID"}),
        "region": ("REGIONEN", "REGION", "r.ID", 'REGIONEN node', "node.LAND_ID", {"land_id": "node.LAND_ID", "region_id": "node.ID"}),
        "gebiet": ("GEBIETE", "GEBIET", "ge.ID", 'GEBIETE node LEFT JOIN REGIONEN ar ON ar.ID = node.REGION_ID', "node.REGION_ID",
                   {"land_id": "ar.LAND_ID", "region_id": "node.REGION_ID", "gebiet_id": "node.ID"}),
        "gruppe": ("GIPFELGRUPPEN", "GRUPPE", "gp.GRUPPE_ID", 'GIPFELGRUPPEN node LEFT JOIN GEBIETE ag ON ag.ID = node.GEBIET_ID LEFT JOIN REGIONEN ar ON ar.ID = ag.REGION_ID', "node.GEBIET_ID",
                   {"land_id": "ar.LAND_ID", "region_id": "ag.REGION_ID", "gebiet_id": "node.GEBIET_ID", "gruppe_id": "node.ID"}),
        "gipfel": ("GIPFEL", "GIPFEL", "gp.ID", 'GIPFEL node LEFT JOIN GEBIETE ag ON ag.ID = node.GEBIET_ID LEFT JOIN REGIONEN ar ON ar.ID = ag.REGION_ID', "node.GEBIET_ID",
                   {"land_id": "ar.LAND_ID", "region_id": "ag.REGION_ID", "gebiet_id": "node.GEBIET_ID", "gruppe_id": "node.GRUPPE_ID", "gipfel_id": "node.ID"}),
    }
    def children(kind: str, grouped: bool = False):
        table, label, count_key, source, parent_key, fields = definitions[kind]
        restrictions, query_params = [], list(params)
        extra = ''
        if kind == "gipfel":
            extra = ', node.NAME2'
        if kind == "gruppe":
            child_filter = ' AND child.ID = ?' if path.get("gipfel_id") is not None else ''
            extra = f', (SELECT COUNT(*) FROM GIPFEL child WHERE child.GRUPPE_ID = node.ID{child_filter}) AS N_GIPFEL'
            if child_filter:
                query_params.append(path["gipfel_id"])
        if parent_key:
            if grouped:
                parent_key = 'node.GRUPPE_ID'
            restrictions.append(parent_key + ' = ?')
            query_params.append(parent_id)
        if kind == "gipfel" and not grouped:
            restrictions.append('node.GRUPPE_ID IS NULL')
        for field, expression in fields.items():
            if field in path:
                restrictions.append(expression + ' IS ?')
                query_params.append(path[field])
        where = ' WHERE ' + ' AND '.join(restrictions) if restrictions else ''
        route_where = ' WHERE ' + ' AND '.join(conditions) if conditions else ''
        return rows(con, f'''WITH matching_counts AS (
            SELECT {count_key} AS node_id, COUNT(*) AS N_WEGE {_WEG_HIERARCHY_JOINS}
            {route_where} GROUP BY {count_key})
            SELECT node.ID, node.{label}{extra}, COALESCE(mc.N_WEGE, 0) AS N_WEGE FROM {source}
            LEFT JOIN matching_counts mc ON mc.node_id = node.ID {where}
            ORDER BY {_position_order_sql(con, table, "node", "node." + label)}''', query_params)
    if level == "gebiet_children":
        return {"level": level, "gruppen": children("gruppe"), "gipfel": children("gipfel")}
    return {"level": level, "items": children("gipfel", True) if level == "gruppe_gipfel" else children(level)}


@app.get("/api/wege/tree", response_model=WegeTreeResponse)
def get_wege_tree(
    level: WegeTreeLevel = "land",
    parent_id: Optional[int] = None,
    land_id: Optional[int] = None,
    region_id: Optional[int] = None,
    gebiet_id: Optional[int] = None,
    gruppe_id: Optional[int] = None,
    gipfel_id: Optional[int] = None,
    grdx_min: Optional[int] = None,
    grdx_max: Optional[int] = None,
    search: Optional[str] = None,
    only_mine: bool = False,
):
    if level not in _WEG_TREE_LEVELS:
        raise HTTPException(status_code=422, detail=f"Invalid tree level: {level}")
    if level != "land" and parent_id is None:
        raise HTTPException(status_code=422, detail=f"parent_id is required for level '{level}'")

    with db() as con:
        owner_id = _owner_id(con)
        conditions, params = _weg_filter_sql(
            land_id=land_id,
            region_id=region_id,
            gebiet_id=gebiet_id,
            gruppe_id=gruppe_id,
            gipfel_id=gipfel_id,
            grdx_min=grdx_min,
            grdx_max=grdx_max,
            search=search,
            only_mine=only_mine,
            owner_id=owner_id,
        )
        and_where = (" AND " + " AND ".join(conditions)) if conditions else ""

        content_filtered = bool(search) or grdx_min is not None or grdx_max is not None or (only_mine and owner_id is not None)
        if not content_filtered and level != "wege":
            return _unfiltered_wege_tree(con, level, parent_id, conditions, params, {
                "land_id": land_id, "region_id": region_id, "gebiet_id": gebiet_id, "gruppe_id": gruppe_id, "gipfel_id": gipfel_id,
            })

        if level == "land":
            items = rows(con, f"""
                SELECT l.ID, l.LAND, COUNT(*) as N_WEGE
                {_WEG_HIERARCHY_JOINS}
                WHERE l.ID IS NOT NULL {and_where}
                GROUP BY l.ID, l.LAND
                ORDER BY l.LAND, l.ID
            """, params)
            return {"level": "land", "items": items}

        if level == "region":
            items = rows(con, f"""
                SELECT r.ID, r.REGION, COUNT(*) as N_WEGE
                {_WEG_HIERARCHY_JOINS}
                WHERE r.LAND_ID = ? {and_where}
                GROUP BY r.ID, r.REGION
                ORDER BY {_position_order_sql(con, "REGIONEN", "r", "r.REGION")}
            """, [parent_id] + params)
            return {"level": "region", "items": items}

        if level == "gebiet":
            items = rows(con, f"""
                SELECT ge.ID, ge.GEBIET, COUNT(*) as N_WEGE
                {_WEG_HIERARCHY_JOINS}
                WHERE ge.REGION_ID = ? {and_where}
                GROUP BY ge.ID, ge.GEBIET
                ORDER BY {_position_order_sql(con, "GEBIETE", "ge", "ge.GEBIET")}
            """, [parent_id] + params)
            return {"level": "gebiet", "items": items}

        if level == "gebiet_children":
            gruppen = rows(con, f"""
                SELECT gg.ID, gg.GRUPPE,
                       COUNT(DISTINCT gp.ID) as N_GIPFEL,
                       COUNT(*) as N_WEGE
                {_WEG_HIERARCHY_JOINS}
                WHERE gp.GEBIET_ID = ? AND gp.GRUPPE_ID IS NOT NULL {and_where}
                GROUP BY gg.ID, gg.GRUPPE
                ORDER BY gg.GRUPPE, gg.ID
            """, [parent_id] + params)
            gipfel = rows(con, f"""
                SELECT gp.ID, gp.GIPFEL, gp.NAME2, COUNT(*) as N_WEGE
                {_WEG_HIERARCHY_JOINS}
                WHERE gp.GEBIET_ID = ? AND gp.GRUPPE_ID IS NULL {and_where}
                GROUP BY gp.ID, gp.GIPFEL, gp.NAME2
                ORDER BY {_position_order_sql(con, "GIPFEL", "gp", "gp.GIPFEL")}
            """, [parent_id] + params)
            return {"level": "gebiet_children", "gruppen": gruppen, "gipfel": gipfel}

        if level == "gruppe_gipfel":
            items = rows(con, f"""
                SELECT gp.ID, gp.GIPFEL, gp.NAME2, COUNT(*) as N_WEGE
                {_WEG_HIERARCHY_JOINS}
                WHERE gp.GRUPPE_ID = ? {and_where}
                GROUP BY gp.ID, gp.GIPFEL, gp.NAME2
                ORDER BY {_position_order_sql(con, "GIPFEL", "gp", "gp.GIPFEL")}
            """, [parent_id] + params)
            return {"level": "gruppe_gipfel", "items": items}

        # level == "wege"
        own, own_params = owner_ascent_filter(owner_id, successful_only=True)
        existing = _existing_tables(con)
        weg_cols = _table_columns(con, "WEGE")
        inline_select, inline_joins = _weg_inline_metadata_sql(con, existing, weg_cols)
        items = rows(con, f"""
            SELECT w.ID, w.WEG, w.NAME2, w.GRDX, g.GRDR as GRAD_TEXT,
                   w.GRDXOU, gou.GRDR as GRAD_OU_TEXT,
                   w.GRDXRP, grp.GRDR as GRAD_RP_TEXT,
                   {inline_select},
                   w.QW,
                   (SELECT COUNT(*) FROM BEGEHUNGEN b
                    WHERE b.WEG_ID = w.ID AND {own}) as N_BEGEHUNGEN,
                   (SELECT GROUP_CONCAT(c.CHARAKTER, ', ')
                    FROM VC vc JOIN "C" c ON c.ID = vc.C
                    WHERE vc.WEG_ID = w.ID) as CHARAKTER,
                   (SELECT GROUP_CONCAT(s.SIART, ', ')
                    FROM VS vs JOIN S s ON s.ID = vs.S
                    WHERE vs.WEG_ID = w.ID) as SICHERUNG
            {_WEG_HIERARCHY_JOINS}
            LEFT JOIN GRADE g ON g.GRDX = w.GRDX
            LEFT JOIN GRADE gou ON gou.GRDX = w.GRDXOU
            LEFT JOIN GRADE grp ON grp.GRDX = w.GRDXRP
            {inline_joins}
            WHERE w.GIPFEL_ID = ? {and_where}
            ORDER BY {_position_order_sql(con, "WEGE", "w", "w.GRDX, w.WEG")}
        """, own_params + [parent_id] + params)
        return {"level": "wege", "items": items}


# Explicit mappings: request/detail collection, join table, lookup key/table/label.
ROUTE_ATTRIBUTES = {
    "anforderung": ("VA", "A", "A", "ANFORDERUNG"),
    "charakter": ("VC", "C", "C", "CHARAKTER"),
    "eignung": ("VE", "E", "E", "EIGNUNG"),
    "info": ("VI", "I", "INFO", "INFO"),
    "lage": ("VL", "L", "LAGE", "LAGE"),
    "neigung": ("VN", "N", "N", "NEIGUNG"),
    "sicherung": ("VS", "S", "S", "SIART"),
}


def _route_attribute_refs(con, weg_id: int, mapping: tuple[str, str, str, str]):
    table, key, lookup, label = mapping
    if not _has_table(con, table):
        return []
    pos = 'j.POSNR' if _has_column(con, table, "POSNR") else "NULL"
    has_lookup = _has_table(con, lookup) and _has_column(con, lookup, label)
    label_sql = f'COALESCE(l."{label}", CAST(j."{key}" AS TEXT))' if has_lookup else f'CAST(j."{key}" AS TEXT)'
    join = f'LEFT JOIN "{lookup}" l ON l.ID = j."{key}"' if has_lookup else ""
    return rows(con, f'''
        SELECT j."{key}" AS ID, {pos} AS POSNR, {label_sql} AS "{label}"
        FROM "{table}" j {join} WHERE j.WEG_ID = ?
        ORDER BY {pos} IS NULL, {pos}, j.ID
    ''', (weg_id,))


def _extract_route_attributes(con, data: dict) -> dict[str, list[int]]:
    collections = {}
    for name, (table, key, lookup, _) in ROUTE_ATTRIBUTES.items():
        if name not in data:
            continue
        ids = data.pop(name)
        if ids is None or len(set(ids)) != len(ids):
            raise HTTPException(status_code=422, detail=f"{name} must be a list of unique lookup IDs")
        _ensure_table_writable(con, table, ("WEG_ID", key, "POSNR"), (
            ("WEG_ID", "WEGE", "ID"), (key, lookup, "ID"),
        ))
        for lookup_id in ids:
            _check_reference(con, lookup, lookup_id, name)
        collections[name] = ids
    return collections


def _replace_route_attributes(con, weg_id: int, collections: dict[str, list[int]]) -> None:
    for name, ids in collections.items():
        table, key, _, _ = ROUTE_ATTRIBUTES[name]
        con.execute(f'DELETE FROM "{table}" WHERE WEG_ID = ?', (weg_id,))
        con.executemany(f'INSERT INTO "{table}" (WEG_ID, "{key}", POSNR) VALUES (?, ?, ?)',
                        [(weg_id, lookup_id, pos) for pos, lookup_id in enumerate(ids, 1)])


MSL_OPTIONAL_COLUMNS = (
    "ID",
    "NSL",
    "L",
    "TZ",
    "TK",
    "TA",
    "EINSTUFUNG",
    "GRDXUIAA",
    "GRDXAUIAA",
    "GRDAUIAA",
    "SICHERUNG",
    "ABSTIEG",
    "ZUSTIEG",
    "EINSTIEG",
    "APUNKT",
)


def _fetch_weg_msl(con: sqlite3.Connection, weg_id: int, existing: set[str]) -> dict:
    if "MSL" not in existing:
        return {"status": "unavailable", "records": []}
    msl_cols = _table_columns(con, "MSL")
    if "WEG_ID" not in msl_cols:
        return {"status": "unavailable", "records": []}
    has_uiaa = "GRADEUIAA" in existing and {"GRDXUIAA", "GRDUIAA"} <= _table_columns(con, "GRADEUIAA")
    projection = _optional_columns_sql(con, "MSL", "m", MSL_OPTIONAL_COLUMNS)
    selects = [projection, "m.WEG_ID AS WEG_ID"]
    joins: list[str] = []
    if "GRDXUIAA" in msl_cols and has_uiaa:
        selects.append("gu.GRDUIAA AS GRAD_UIAA_TEXT")
        joins.append("LEFT JOIN GRADEUIAA gu ON gu.GRDXUIAA = m.GRDXUIAA")
    else:
        selects.append("NULL AS GRAD_UIAA_TEXT")
    if "GRDXAUIAA" in msl_cols and has_uiaa:
        selects.append("gua.GRDUIAA AS GRAD_OBL_UIAA_TEXT")
        joins.append("LEFT JOIN GRADEUIAA gua ON gua.GRDXUIAA = m.GRDXAUIAA")
    else:
        selects.append("NULL AS GRAD_OBL_UIAA_TEXT")
    order_sql = "ORDER BY m.ID ASC" if "ID" in msl_cols else ""
    join_sql = "\n        ".join(joins)
    records = rows(
        con,
        f"""
        SELECT {", ".join(selects)}
        FROM MSL m
        {join_sql}
        WHERE m.WEG_ID = ?
        {order_sql}
        """,
        (weg_id,),
    )
    if not records:
        status = "absent"
    elif len(records) == 1:
        status = "single"
    else:
        status = "conflict"
    return {"status": status, "records": records}


def _fetch_weg_detail(con, weg_id: int):
    existing = _existing_tables(con)
    weg_cols = _table_columns(con, "WEGE")

    extra_selects: list[str] = []
    extra_joins: list[str] = []

    if "GRDSP" in weg_cols and "GRDSPRUNG" in existing:
        extra_selects.append("CASE WHEN w.GRDSP > 0 THEN gsp.TEXT ELSE NULL END as GRDSP_TEXT")
        extra_joins.append("LEFT JOIN GRDSPRUNG gsp ON gsp.ID = w.GRDSP AND w.GRDSP > 0")
    else:
        extra_selects.append("NULL as GRDSP_TEXT")

    if "SI" in weg_cols and "SI" in existing:
        extra_selects.append("si.AKZ as SI_AKZ, si.TEXT as SI_TEXT")
        extra_joins.append("LEFT JOIN SI si ON si.ID = w.SI")
    else:
        extra_selects.append("NULL as SI_AKZ, NULL as SI_TEXT")

    if "AUSRICHTUNG" in weg_cols and "AUSRICHTUNG" in existing:
        extra_selects.append("aus.HR as AUSRICHTUNG_HR, aus.HRTEXT as AUSRICHTUNG_TEXT")
        extra_joins.append("LEFT JOIN AUSRICHTUNG aus ON aus.ID = w.AUSRICHTUNG")
    else:
        extra_selects.append("NULL as AUSRICHTUNG_HR, NULL as AUSRICHTUNG_TEXT")

    if "STATUS" in weg_cols and "STATUS" in existing:
        extra_selects.append("CASE WHEN w.STATUS > 0 THEN st.STATUS ELSE NULL END as STATUS_TEXT")
        extra_joins.append("LEFT JOIN STATUS st ON st.ID = w.STATUS AND w.STATUS > 0")
    else:
        extra_selects.append("NULL as STATUS_TEXT")

    if "TYP" in weg_cols and "WEGETYPEN" in existing and {"ID", "WEGTYP"} <= _table_columns(con, "WEGETYPEN"):
        extra_selects.append("wt.WEGTYP as TYP_TEXT")
        extra_joins.append("LEFT JOIN WEGETYPEN wt ON wt.ID = w.TYP")
    else:
        extra_selects.append("NULL as TYP_TEXT")

    if "W_HEINI" in weg_cols and "WERTUNGHEINI" in existing:
        extra_selects.append("CASE WHEN w.W_HEINI > 0 THEN wh.WHEINI ELSE NULL END as W_HEINI_TEXT")
        extra_joins.append("LEFT JOIN WERTUNGHEINI wh ON wh.ID = w.W_HEINI AND w.W_HEINI > 0")
    else:
        extra_selects.append("NULL as W_HEINI_TEXT")

    if "W_KKF" in weg_cols and "WERTUNGKKF" in existing:
        extra_selects.append(
            "CASE WHEN w.W_KKF > 0 THEN wk.WKKF ELSE NULL END as W_KKF_TEXT, "
            "CASE WHEN w.W_KKF > 0 AND wk.K = 'T' THEN 1 ELSE 0 END as W_KKF_KLASSIKER"
        )
        extra_joins.append("LEFT JOIN WERTUNGKKF wk ON wk.ID = w.W_KKF AND w.W_KKF > 0")
    else:
        extra_selects.append("NULL as W_KKF_TEXT, 0 as W_KKF_KLASSIKER")

    for col, alias, out_name in (
        ("GRDX_HEINI", "gh", "GRAD_HEINI_TEXT"),
        ("GRDXOU_HEINI", "ghou", "GRAD_OU_HEINI_TEXT"),
        ("GRDXRP_HEINI", "ghrp", "GRAD_RP_HEINI_TEXT"),
        ("GRDX_KKF", "gk", "GRAD_KKF_TEXT"),
        ("GRDXOU_KKF", "gkou", "GRAD_OU_KKF_TEXT"),
        ("GRDXRP_KKF", "gkrp", "GRAD_RP_KKF_TEXT"),
    ):
        if col in weg_cols:
            extra_selects.append(f"CASE WHEN w.{col} > 0 THEN {alias}.GRDR ELSE NULL END as {out_name}")
            extra_joins.append(f"LEFT JOIN GRADE {alias} ON {alias}.GRDX = w.{col} AND w.{col} > 0")
        else:
            extra_selects.append(f"NULL as {out_name}")

    for col, alias, out_name in (
        ("GRDSP_HEINI", "gsph", "GRDSP_HEINI_TEXT"),
        ("GRDSP_KKF", "gspk", "GRDSP_KKF_TEXT"),
    ):
        if col in weg_cols and "GRDSPRUNG" in existing:
            extra_selects.append(f"CASE WHEN w.{col} > 0 THEN {alias}.TEXT ELSE NULL END as {out_name}")
            extra_joins.append(f"LEFT JOIN GRDSPRUNG {alias} ON {alias}.ID = w.{col} AND w.{col} > 0")
        else:
            extra_selects.append(f"NULL as {out_name}")

    extra_select_sql = ",\n               ".join(extra_selects)
    extra_join_sql = "\n        ".join(extra_joins)

    weg = one(con, f"""
        SELECT w.*, g.GRDR as GRAD_TEXT,
               gou.GRDR as GRAD_OU_TEXT,
               grp.GRDR as GRAD_RP_TEXT,
               {extra_select_sql},
               gp.GIPFEL, gp.GPS_B, gp.GPS_L, gp.GRUPPE_ID, gg.GRUPPE,
               ge.GEBIET, ge.ID as GEBIET_ID, ge.REGION_ID,
               sk.SKALA as SKALA, sk.AKZ as SKALA_AKZ,
               r.REGION, r.LAND_ID, l.LAND
        FROM WEGE w
        JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
        LEFT JOIN GIPFELGRUPPEN gg ON gg.ID = gp.GRUPPE_ID
        LEFT JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID
        LEFT JOIN SKALEN sk ON sk.ID = ge.SKALA
        LEFT JOIN REGIONEN r ON r.ID = ge.REGION_ID
        LEFT JOIN LAND l ON l.ID = r.LAND_ID
        LEFT JOIN GRADE g ON g.GRDX = w.GRDX
        LEFT JOIN GRADE gou ON gou.GRDX = w.GRDXOU
        LEFT JOIN GRADE grp ON grp.GRDX = w.GRDXRP
        {extra_join_sql}
        WHERE w.ID = ?
    """, (weg_id,))
    if not weg:
        return None

    weg["W_KKF_KLASSIKER"] = bool(weg.get("W_KKF_KLASSIKER"))
    for collection, mapping in ROUTE_ATTRIBUTES.items():
        weg[collection] = _route_attribute_refs(con, weg_id, mapping)

    if "VAR_ZU" in weg_cols:
        var_inline_select = (
            "w.GRDSP, "
            + (
                "CASE WHEN w.GRDSP > 0 THEN gsp.TEXT ELSE NULL END as GRDSP_TEXT"
                if "GRDSPRUNG" in existing
                else "NULL as GRDSP_TEXT"
            )
            if "GRDSP" in weg_cols
            else "NULL as GRDSP, NULL as GRDSP_TEXT"
        )
        var_gsp_join = (
            "LEFT JOIN GRDSPRUNG gsp ON gsp.ID = w.GRDSP AND w.GRDSP > 0"
            if ("GRDSP" in weg_cols and "GRDSPRUNG" in existing)
            else ""
        )
        var_grdo = "w.GRDO" if "GRDO" in weg_cols else "NULL as GRDO"
        var_order = _position_order_sql(con, "WEGE", "w", "w.GRDX, w.WEG")

        parent_id = weg.get("VAR_ZU")
        weg["parent_weg"] = (
            one(
                con,
                f"""
                SELECT w.ID, w.WEG, w.GRDX, g.GRDR as GRAD_TEXT, {var_inline_select}, {var_grdo}
                FROM WEGE w
                LEFT JOIN GRADE g ON g.GRDX = w.GRDX
                {var_gsp_join}
                WHERE w.ID = ?
                """,
                (parent_id,),
            )
            if parent_id is not None and parent_id != weg_id
            else None
        )
        weg["varianten"] = rows(
            con,
            f"""
            SELECT w.ID, w.WEG, w.GRDX, g.GRDR as GRAD_TEXT, {var_inline_select}, {var_grdo}
            FROM WEGE w
            LEFT JOIN GRADE g ON g.GRDX = w.GRDX
            {var_gsp_join}
            WHERE w.VAR_ZU = ? AND w.ID != ?
            ORDER BY {var_order}
            """,
            (weg_id, weg_id),
        )
    else:
        weg["parent_weg"] = None
        weg["varianten"] = []
    weg["msl"] = _fetch_weg_msl(con, weg_id, existing)
    own, own_params = owner_ascent_filter(_owner_id(con))
    weg["begehungen"] = rows(con, f"""
        SELECT b.ID, b.DATUM, b.NOTIZ,
               GROUP_CONCAT(p.VORNAME || ' ' || p.NAME, ', ') as PARTNER,
               bs.STIL as STIL,
               bg.ART as ART,
               CASE WHEN {own} THEN 1 ELSE 0 END as EIGENE
        FROM BEGEHUNGEN b
        LEFT JOIN SEILSCHAFT s ON s.BEGEHUNG_ID = b.ID
        LEFT JOIN PERSONEN p ON p.ID = s.PERSON_ID
        LEFT JOIN BEGSTIL bs ON bs.ID = s.STIL
        LEFT JOIN BEGART bg ON bg.ID = s.ART
        WHERE b.WEG_ID = ?
        GROUP BY b.ID ORDER BY b.DATUM DESC, {_position_order_sql(con, "BEGEHUNGEN", "b", "b.ID DESC")}
    """, own_params + [weg_id])
    for beg in weg["begehungen"]:
        beg["EIGENE"] = bool(beg["EIGENE"])
    return weg


@app.get("/api/wege/{weg_id}", response_model=WegDetail)
def get_weg_detail(weg_id: int):
    with db() as con:
        detail = _fetch_weg_detail(con, weg_id)
        return detail if detail is not None else JSONResponse({})


@app.post("/api/wege", status_code=201, response_model=WegDetail)
def create_weg(payload: WegPayload):
    try:
        with write_db() as con:
            data = payload.model_dump(exclude_unset=True, exclude={"msl"})
            collections = _extract_route_attributes(con, data)
            for field in ("B", "X", "A_HEINI", "A_KKF"):
                data.setdefault(field, "F")
            data.update(PRIVAT=data.get("PRIVAT") or "F", INDATE=_now_tb_timestamp(), LASTUPDATE=_now_tb_timestamp())
            _validate_weg_data(con, data)
            _place_record(con, "WEGE", data)
            new_id = _persist_record(con, "WEGE", data)
            _replace_route_attributes(con, new_id, collections)
            _apply_weg_msl(con, new_id, payload)
            return _fetch_weg_detail(con, new_id)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=422, detail=f"Database integrity error: {exc}") from exc


@app.put("/api/wege/{weg_id}", response_model=WegDetail)
def update_weg(weg_id: int, payload: WegPayload):
    if payload.VAR_ZU is not None and payload.VAR_ZU == weg_id:
        raise HTTPException(status_code=422, detail="VAR_ZU cannot reference the route itself")
    try:
        with write_db() as con:
            existing = one(con, "SELECT * FROM WEGE WHERE ID = ?", (weg_id,))
            if not existing:
                raise HTTPException(status_code=404, detail=f"Weg {weg_id} not found")
            data = payload.model_dump(exclude_unset=True, exclude={"msl"})
            collections = _extract_route_attributes(con, data)
            if data.get("PRIVAT", "F") is None:
                data.pop("PRIVAT")
            data["LASTUPDATE"] = _now_tb_timestamp()
            _validate_weg_data(con, data)
            _place_record(con, "WEGE", data, existing)
            _persist_record(con, "WEGE", data, weg_id)
            _replace_route_attributes(con, weg_id, collections)
            _apply_weg_msl(con, weg_id, payload)
            return _fetch_weg_detail(con, weg_id)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=422, detail=f"Database integrity error: {exc}") from exc


SQLITE_MIN_INT = -(2**63)
SQLITE_MAX_INT = 2**63 - 1
MSL_TIME_FIELDS = frozenset({"TZ", "TK", "TA"})
MSL_TEXT_FIELDS = frozenset({"EINSTUFUNG", "SICHERUNG", "ABSTIEG", "ZUSTIEG", "EINSTIEG"})
MSL_UIAA_FIELDS = frozenset({"GRDXUIAA", "GRDXAUIAA"})
MSL_POSITIVE_INT_FIELDS = frozenset({"NSL", "L"})
_MSL_TIME_RE = re.compile(r"^(?:\d+(?:[.,]\d+)?|[.,]\d+)$")


def _parse_msl_time(field: str, raw: str) -> Optional[str]:
    trimmed = raw.strip()
    if not trimmed:
        return None
    if not _MSL_TIME_RE.match(trimmed):
        raise HTTPException(status_code=422, detail=f"Invalid {field}: must be nonnegative decimal hours")
    try:
        value = Decimal(trimmed.replace(",", "."))
    except InvalidOperation as exc:
        raise HTTPException(status_code=422, detail=f"Invalid {field}: must be nonnegative decimal hours") from exc
    if not value.is_finite() or value < 0:
        raise HTTPException(status_code=422, detail=f"Invalid {field}: must be nonnegative decimal hours")
    if value == 0:
        return "0"
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def _check_uiaa_reference(con: sqlite3.Connection, value: int, field: str) -> None:
    if value < SQLITE_MIN_INT or value > SQLITE_MAX_INT:
        raise HTTPException(status_code=422, detail=f"Invalid {field}: integer out of supported storage range")
    if not _has_column(con, "GRADEUIAA", "GRDXUIAA"):
        raise HTTPException(status_code=503, detail="Required lookup table GRADEUIAA is unavailable")
    if not con.execute("SELECT 1 FROM GRADEUIAA WHERE GRDXUIAA = ?", (value,)).fetchone():
        raise HTTPException(status_code=422, detail=f"Invalid {field}: {value} does not exist in GRADEUIAA")


def _prepare_msl_write(con: sqlite3.Connection, msl_fields: dict, existing_msl: Optional[dict]) -> dict:
    prepared: dict = {}
    for field, value in msl_fields.items():
        if existing_msl is not None and field in existing_msl and value == existing_msl[field]:
            continue
        if value is None:
            prepared[field] = None
            continue
        if field in MSL_POSITIVE_INT_FIELDS:
            if value <= 0 or value > SQLITE_MAX_INT:
                raise HTTPException(status_code=422, detail=f"Invalid {field}: must be a positive integer")
            prepared[field] = value
        elif field == "GRDAUIAA":
            if value < 0 or value > 5:
                raise HTTPException(status_code=422, detail="Invalid GRDAUIAA: must be an integer between 0 and 5")
            prepared[field] = value
        elif field in MSL_UIAA_FIELDS:
            _check_uiaa_reference(con, value, field)
            prepared[field] = value
        elif field in MSL_TIME_FIELDS:
            prepared[field] = _parse_msl_time(field, value)
        elif field in MSL_TEXT_FIELDS:
            prepared[field] = value if value.strip() else None
    return prepared


def _apply_weg_msl(con: sqlite3.Connection, weg_id: int, payload: WegPayload) -> None:
    if "msl" not in payload.model_fields_set:
        return
    if payload.msl is None:
        _ensure_table_writable(con, "MSL", ("WEG_ID",), (("WEG_ID", "WEGE", "ID"),))
        existing_rows = rows(con, "SELECT * FROM MSL WHERE WEG_ID = ? ORDER BY ID ASC", (weg_id,))
        if len(existing_rows) > 1:
            raise HTTPException(
                status_code=409,
                detail="Route has multiple MSL records; resolve duplicates before removing MSL.",
            )
        if len(existing_rows) == 1:
            con.execute("DELETE FROM MSL WHERE ID = ?", (existing_rows[0]["ID"],))
        return
    msl_fields = payload.msl.model_dump(exclude_unset=True)
    _ensure_table_writable(con, "MSL", ("WEG_ID", *msl_fields), (("WEG_ID", "WEGE", "ID"),))
    existing_rows = rows(con, "SELECT * FROM MSL WHERE WEG_ID = ? ORDER BY ID ASC", (weg_id,))
    if len(existing_rows) > 1:
        raise HTTPException(
            status_code=409,
            detail="Route has multiple MSL records; resolve duplicates before editing MSL.",
        )
    existing_msl = existing_rows[0] if existing_rows else None
    prepared = _prepare_msl_write(con, msl_fields, existing_msl)
    if existing_msl is None:
        _persist_record(con, "MSL", {"WEG_ID": weg_id, **prepared})
    else:
        _persist_record(con, "MSL", prepared, existing_msl["ID"])


def _validate_weg_data(con, data: dict):
    _ensure_table_writable(con, "WEGE", tuple(data), (("GIPFEL_ID", "GIPFEL", "ID"),))
    _check_reference(con, "GIPFEL", data["GIPFEL_ID"], "GIPFEL_ID")
    _check_grades_exist(con, {key: value for key, value in data.items() if key.startswith("GRDX")})
    for field, lookup in {"SI": "SI", "AUSRICHTUNG": "AUSRICHTUNG", "TYP": "WEGETYPEN", "VAR_ZU": "WEGE"}.items():
        if field in data:
            _check_reference(con, lookup, data[field], field)
    for field, lookup in {
        "GRDSP": "GRDSPRUNG", "GRDSP_HEINI": "GRDSPRUNG", "GRDSP_KKF": "GRDSPRUNG",
        "W_HEINI": "WERTUNGHEINI", "W_KKF": "WERTUNGKKF", "STATUS": "STATUS",
    }.items():
        if field in data and data[field] not in (None, 0):
            _check_reference(con, lookup, data[field], field)
    if "QW" in data:
        _check_quality(con, data["QW"], "QW")


@app.delete("/api/wege/{weg_id}/msl/{msl_id}", response_model=DeleteResult)
def delete_weg_msl_duplicate(weg_id: int, msl_id: int):
    try:
        with write_db() as con:
            _ensure_table_writable(con, "MSL", ("WEG_ID",), (("WEG_ID", "WEGE", "ID"),))
            if not one(con, "SELECT ID FROM WEGE WHERE ID = ?", (weg_id,)):
                raise HTTPException(status_code=404, detail=f"Weg {weg_id} not found")
            selected = one(con, "SELECT ID, WEG_ID FROM MSL WHERE ID = ?", (msl_id,))
            if not selected or selected["WEG_ID"] != weg_id:
                raise HTTPException(status_code=404, detail=f"MSL record {msl_id} not found for Weg {weg_id}")
            count = con.execute("SELECT COUNT(*) FROM MSL WHERE WEG_ID = ?", (weg_id,)).fetchone()[0]
            if count <= 1:
                raise HTTPException(
                    status_code=409,
                    detail=f"Weg {weg_id} has no duplicate MSL conflict to resolve.",
                )
            con.execute("DELETE FROM MSL WHERE ID = ? AND WEG_ID = ?", (msl_id, weg_id))
            return {"deleted": {"MSL": 1}}
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot delete MSL record {msl_id} due to unsupported dependent records: {exc}",
        ) from exc


@app.delete("/api/wege/{weg_id}", response_model=DeleteResult)
def delete_weg(weg_id: int, force: bool = Query(False)):
    try:
        with write_db() as con:
            if not one(con, "SELECT ID FROM WEGE WHERE ID = ?", (weg_id,)):
                raise HTTPException(status_code=404, detail=f"Weg {weg_id} not found")
            existing = _existing_tables(con)
            dependents = _count_weg_dependents(con, [weg_id], existing)
            if dependents and not force:
                raise HTTPException(
                    status_code=409,
                    detail={
                        "message": (
                            f"Weg {weg_id} has dependent records; "
                            "retry with force=true to cascade delete."
                        ),
                        "dependents": dependents,
                    },
                )
            deleted = _delete_wege_cascade(con, [weg_id], existing)
            return {"deleted": deleted}
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409, detail=f"Cannot delete Weg due to foreign key constraint: {exc}"
        ) from exc


# ── Begehungen ───────────────────────────────────────────────────────────────

_BEGEHUNG_TREE_LEVELS = {"year", "month", "day"}


def _year_range(year: int) -> tuple[str, str]:
    if year < 1 or year > 9999:
        raise HTTPException(status_code=422, detail=f"Invalid year: {year}")
    return f"{year:04d}-01-01", f"{year + 1:04d}-01-01"


def _month_range(year: int, month: int) -> tuple[str, str]:
    if year < 1 or year > 9999 or month < 1 or month > 12:
        raise HTTPException(status_code=422, detail=f"Invalid year/month: {year}-{month}")
    start = f"{year:04d}-{month:02d}-01"
    if month == 12:
        end = f"{year + 1:04d}-01-01"
    else:
        end = f"{year:04d}-{month + 1:02d}-01"
    return start, end


def _validate_calendar_day(year: int, month: int, day: int) -> str:
    try:
        validated = date(year, month, day)
    except ValueError as exc:
        raise HTTPException(
            status_code=422, detail=f"Invalid calendar date: {year}-{month:02d}-{day:02d}"
        ) from exc
    return validated.isoformat()


def _day_notes_cte(con: sqlite3.Connection, nutzer_id: Optional[int]) -> tuple[str, list]:
    if nutzer_id is None or not _has_table(con, "TAGESNOTIZ"):
        return (
            "day_notes AS (SELECT NULL AS DATUM, 0 AS N_NOTIZEN WHERE 1 = 0)",
            [],
        )
    return (
        """day_notes AS (
            SELECT DATUM, COUNT(*) AS N_NOTIZEN
            FROM TAGESNOTIZ
            WHERE NUTZER = ?
            GROUP BY DATUM
        )""",
        [nutzer_id],
    )


def _begehungen_filter_sql(
    *,
    owner_id: Optional[int],
    only_mine: bool = True,
    person_id: Optional[int] = None,
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    exact_date: Optional[str] = None,
    require_date: bool = False,
) -> tuple[list[str], list]:
    conditions: list[str] = []
    params: list = []
    if require_date:
        conditions.append("b.DATUM IS NOT NULL AND length(b.DATUM) >= 10")
    if only_mine and owner_id is not None:
        conditions.append("o.BEGEHUNG_ID IS NOT NULL")
    if person_id is not None:
        conditions.append(
            "b.ID IN (SELECT BEGEHUNG_ID FROM SEILSCHAFT WHERE PERSON_ID = ?)"
        )
        params.append(person_id)
    if exact_date is not None:
        conditions.append("b.DATUM = ?")
        params.append(exact_date)
    else:
        if date_start is not None:
            conditions.append("b.DATUM >= ?")
            params.append(date_start)
        if date_end is not None:
            conditions.append("b.DATUM < ?")
            params.append(date_end)
    return conditions, params


@app.get("/api/begehungen", response_model=PageResponse[BegehungListItem])
def get_begehungen(
    person_id: Optional[int] = None,
    year: Optional[int] = None,
    only_mine: bool = True,
    page: int = 1,
    page_size: int = 50,
):
    date_start, date_end = _year_range(year) if year is not None else (None, None)
    with db() as con:
        owner_id = _owner_id(con)
        role_cte, role_params = owner_role_cte(owner_id)
        conditions, filter_params = _begehungen_filter_sql(
            owner_id=owner_id,
            only_mine=only_mine,
            person_id=person_id,
            date_start=date_start,
            date_end=date_end,
        )
        where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
        total = con.execute(
            f"""
            WITH {role_cte}
            SELECT COUNT(*)
            FROM BEGEHUNGEN b
            LEFT JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
            {where}
            """,
            role_params + filter_params,
        ).fetchone()[0]

        unscoped_flag = 1 if owner_id is None else 0
        existing = _existing_tables(con)
        weg_cols = _table_columns(con, "WEGE")
        grdo_select = _optional_columns_sql(con, "WEGE", "w", ("GRDO",))
        msl_select, msl_joins = _weg_msl_summary_sql(con, existing, weg_cols)
        sql = f"""
            WITH {role_cte}
            SELECT b.ID, b.DATUM, b.NOTIZ,
                    w.WEG, w.ID as WEG_ID,
                    w.GRDX, g.GRDR as GRAD_TEXT, {grdo_select},
                    {msl_select},
                   gp.GIPFEL, gp.ID as GIPFEL_ID,
                   ge.GEBIET, ge.ID as GEBIET_ID,
                   GROUP_CONCAT(DISTINCT p.VORNAME || ' ' || p.NAME) as PARTNER,
                   GROUP_CONCAT(DISTINCT bs.STIL) as STIL,
                   CASE WHEN o.is_attempt = 1 THEN 1 ELSE 0 END as VERSUCH,
                   CASE WHEN o.BEGEHUNG_ID IS NOT NULL OR ? = 1 THEN 1 ELSE 0 END as EIGENE,
                   {OWNER_ROLE_CASE} as OWNER_ROLE
            FROM BEGEHUNGEN b
            LEFT JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
            JOIN WEGE w ON w.ID = b.WEG_ID
            JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
            LEFT JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID
            LEFT JOIN GRADE g ON g.GRDX = w.GRDX
            {msl_joins}
            LEFT JOIN SEILSCHAFT s ON s.BEGEHUNG_ID = b.ID
            LEFT JOIN PERSONEN p ON p.ID = s.PERSON_ID
            LEFT JOIN BEGSTIL bs ON bs.ID = s.STIL
            {where}
            GROUP BY b.ID
            ORDER BY b.DATUM DESC, {_position_order_sql(con, "BEGEHUNGEN", "b", "b.ID DESC")}
            LIMIT ? OFFSET ?
        """
        query_params = role_params + [unscoped_flag] + filter_params + [page_size, (page - 1) * page_size]
        items = rows(con, sql, query_params)
        for item in items:
            item["VERSUCH"] = bool(item["VERSUCH"])
            item["EIGENE"] = bool(item["EIGENE"])
        return {"total": total, "page": page, "page_size": page_size, "items": items}


@app.get("/api/begehungen/tree", response_model=BegehungenTreeResponse)
def get_begehungen_tree(
    level: BegehungenTreeLevel = "year",
    year: Optional[int] = None,
    month: Optional[int] = None,
    person_id: Optional[int] = None,
    only_mine: bool = True,
):
    if level not in _BEGEHUNG_TREE_LEVELS:
        raise HTTPException(status_code=422, detail=f"Invalid tree level: {level}")
    date_start: Optional[str] = None
    date_end: Optional[str] = None
    if level == "month":
        if year is None:
            raise HTTPException(status_code=422, detail="year is required for level 'month'")
        date_start, date_end = _year_range(year)
    elif level == "day":
        if year is None or month is None:
            raise HTTPException(status_code=422, detail="year and month are required for level 'day'")
        date_start, date_end = _month_range(year, month)

    with db() as con:
        owner_id = _owner_id(con)
        nutzer_id = _owner_nutzer_id(con)
        role_cte, role_params = owner_role_cte(owner_id)
        notes_cte, notes_params = _day_notes_cte(con, nutzer_id)
        conditions, filter_params = _begehungen_filter_sql(
            owner_id=owner_id,
            only_mine=only_mine,
            person_id=person_id,
            date_start=date_start,
            date_end=date_end,
            require_date=True,
        )
        where = "WHERE " + " AND ".join(conditions)

        if level == "year":
            items = rows(
                con,
                f"""
                WITH {role_cte},
                     {notes_cte},
                     days_agg AS (
                         SELECT b.DATUM,
                                {OWNER_ROLE_COUNT_COLS}
                         FROM BEGEHUNGEN b
                         LEFT JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
                         {where}
                         GROUP BY b.DATUM
                     )
                SELECT CAST(substr(d.DATUM, 1, 4) AS INTEGER) AS YEAR,
                       SUM(d.N_TOTAL) AS N_TOTAL,
                       SUM(d.N_LEAD) AS N_LEAD,
                       SUM(d.N_FOLLOW) AS N_FOLLOW,
                       SUM(d.N_ATTEMPTS) AS N_ATTEMPTS,
                       SUM(d.N_OTHER) AS N_OTHER,
                       COUNT(*) AS N_TAGE,
                       COALESCE(SUM(dn.N_NOTIZEN), 0) AS N_NOTIZEN
                FROM days_agg d
                LEFT JOIN day_notes dn ON dn.DATUM = d.DATUM
                GROUP BY YEAR
                ORDER BY YEAR DESC
                """,
                role_params + notes_params + filter_params,
            )
            return {"level": "year", "items": items}

        if level == "month":
            items = rows(
                con,
                f"""
                WITH {role_cte},
                     {notes_cte},
                     days_agg AS (
                         SELECT b.DATUM,
                                {OWNER_ROLE_COUNT_COLS}
                         FROM BEGEHUNGEN b
                         LEFT JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
                         {where}
                         GROUP BY b.DATUM
                     )
                SELECT CAST(substr(d.DATUM, 1, 4) AS INTEGER) AS YEAR,
                       CAST(substr(d.DATUM, 6, 2) AS INTEGER) AS MONTH,
                       SUM(d.N_TOTAL) AS N_TOTAL,
                       SUM(d.N_LEAD) AS N_LEAD,
                       SUM(d.N_FOLLOW) AS N_FOLLOW,
                       SUM(d.N_ATTEMPTS) AS N_ATTEMPTS,
                       SUM(d.N_OTHER) AS N_OTHER,
                       COUNT(*) AS N_TAGE,
                       COALESCE(SUM(dn.N_NOTIZEN), 0) AS N_NOTIZEN
                FROM days_agg d
                LEFT JOIN day_notes dn ON dn.DATUM = d.DATUM
                GROUP BY YEAR, MONTH
                ORDER BY MONTH DESC
                """,
                role_params + notes_params + filter_params,
            )
            return {"level": "month", "items": items}

        # level == "day"
        items = rows(
            con,
            f"""
            WITH {role_cte},
                 {notes_cte}
            SELECT b.DATUM,
                   CAST(substr(b.DATUM, 1, 4) AS INTEGER) AS YEAR,
                   CAST(substr(b.DATUM, 6, 2) AS INTEGER) AS MONTH,
                   CAST(substr(b.DATUM, 9, 2) AS INTEGER) AS DAY,
                   {OWNER_ROLE_COUNT_COLS},
                   COALESCE(dn.N_NOTIZEN, 0) AS N_NOTIZEN,
                   GROUP_CONCAT(DISTINCT ge.GEBIET) AS GEBIETE
            FROM BEGEHUNGEN b
            LEFT JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
            LEFT JOIN day_notes dn ON dn.DATUM = b.DATUM
            JOIN WEGE w ON w.ID = b.WEG_ID
            JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
            LEFT JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID
            {where}
            GROUP BY b.DATUM
            ORDER BY b.DATUM DESC
            """,
            role_params + notes_params + filter_params,
        )
        return {"level": "day", "items": items}


def _fetch_temporal_summary(
    con: sqlite3.Connection,
    *,
    role_cte: str,
    role_params: list,
    notes_cte: str,
    notes_params: list,
    where: str,
    filter_params: list,
) -> dict:
    row = one(
        con,
        f"""
        WITH {role_cte},
             {notes_cte},
             matched AS (
                 SELECT b.ID, b.DATUM, b.WEG_ID,
                        gp.ID AS GIPFEL_ID,
                        ge.ID AS GEBIET_ID,
                        o.BEGEHUNG_ID AS OWNER_BEG_ID,
                        o.is_attempt,
                        o.is_lead
                 FROM BEGEHUNGEN b
                 LEFT JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
                 LEFT JOIN WEGE w ON w.ID = b.WEG_ID
                 LEFT JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
                 LEFT JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID
                 {where}
             )
        SELECT COUNT(*) AS N_TOTAL,
               COALESCE(SUM(CASE WHEN OWNER_BEG_ID IS NOT NULL AND is_attempt = 0 AND is_lead = 1 THEN 1 ELSE 0 END), 0) AS N_LEAD,
               COALESCE(SUM(CASE WHEN OWNER_BEG_ID IS NOT NULL AND is_attempt = 0 AND is_lead = 0 THEN 1 ELSE 0 END), 0) AS N_FOLLOW,
               COALESCE(SUM(CASE WHEN OWNER_BEG_ID IS NOT NULL AND is_attempt = 1 THEN 1 ELSE 0 END), 0) AS N_ATTEMPTS,
               COALESCE(SUM(CASE WHEN OWNER_BEG_ID IS NULL THEN 1 ELSE 0 END), 0) AS N_OTHER,
               COUNT(DISTINCT DATUM) AS N_TAGE,
               COUNT(DISTINCT WEG_ID) AS N_WEGE,
               COUNT(DISTINCT GIPFEL_ID) AS N_GIPFEL,
               COUNT(DISTINCT GEBIET_ID) AS N_GEBIETE,
               (SELECT COALESCE(SUM(dn.N_NOTIZEN), 0)
                FROM (SELECT DISTINCT DATUM FROM matched) md
                JOIN day_notes dn ON dn.DATUM = md.DATUM) AS N_NOTIZEN
        FROM matched
        """,
        role_params + notes_params + filter_params,
    )
    return row or {
        "N_TOTAL": 0,
        "N_LEAD": 0,
        "N_FOLLOW": 0,
        "N_ATTEMPTS": 0,
        "N_OTHER": 0,
        "N_TAGE": 0,
        "N_WEGE": 0,
        "N_GIPFEL": 0,
        "N_GEBIETE": 0,
        "N_NOTIZEN": 0,
    }


@app.get("/api/begehungen/zeit/{year}", response_model=BegehungenYearDetail)
def get_begehungen_year(
    year: int,
    person_id: Optional[int] = None,
    only_mine: bool = True,
):
    date_start, date_end = _year_range(year)
    with db() as con:
        owner_id = _owner_id(con)
        nutzer_id = _owner_nutzer_id(con)
        role_cte, role_params = owner_role_cte(owner_id)
        notes_cte, notes_params = _day_notes_cte(con, nutzer_id)
        conditions, filter_params = _begehungen_filter_sql(
            owner_id=owner_id,
            only_mine=only_mine,
            person_id=person_id,
            date_start=date_start,
            date_end=date_end,
            require_date=True,
        )
        where = "WHERE " + " AND ".join(conditions)

        summary = _fetch_temporal_summary(
            con,
            role_cte=role_cte,
            role_params=role_params,
            notes_cte=notes_cte,
            notes_params=notes_params,
            where=where,
            filter_params=filter_params,
        )
        months = rows(
            con,
            f"""
            WITH {role_cte},
                 {notes_cte},
                 days_agg AS (
                     SELECT b.DATUM,
                            {OWNER_ROLE_COUNT_COLS}
                     FROM BEGEHUNGEN b
                     LEFT JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
                     {where}
                     GROUP BY b.DATUM
                 )
            SELECT CAST(substr(d.DATUM, 1, 4) AS INTEGER) AS YEAR,
                   CAST(substr(d.DATUM, 6, 2) AS INTEGER) AS MONTH,
                   SUM(d.N_TOTAL) AS N_TOTAL,
                   SUM(d.N_LEAD) AS N_LEAD,
                   SUM(d.N_FOLLOW) AS N_FOLLOW,
                   SUM(d.N_ATTEMPTS) AS N_ATTEMPTS,
                   SUM(d.N_OTHER) AS N_OTHER,
                   COUNT(*) AS N_TAGE,
                   COALESCE(SUM(dn.N_NOTIZEN), 0) AS N_NOTIZEN
            FROM days_agg d
            LEFT JOIN day_notes dn ON dn.DATUM = d.DATUM
            GROUP BY YEAR, MONTH
            ORDER BY MONTH DESC
            """,
            role_params + notes_params + filter_params,
        )
        days = rows(
            con,
            f"""
            WITH {role_cte},
                 {notes_cte}
            SELECT b.DATUM,
                   CAST(substr(b.DATUM, 1, 4) AS INTEGER) AS YEAR,
                   CAST(substr(b.DATUM, 6, 2) AS INTEGER) AS MONTH,
                   CAST(substr(b.DATUM, 9, 2) AS INTEGER) AS DAY,
                   {OWNER_ROLE_COUNT_COLS},
                   COALESCE(dn.N_NOTIZEN, 0) AS N_NOTIZEN
            FROM BEGEHUNGEN b
            LEFT JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
            LEFT JOIN day_notes dn ON dn.DATUM = b.DATUM
            {where}
            GROUP BY b.DATUM
            ORDER BY b.DATUM ASC
            """,
            role_params + notes_params + filter_params,
        )
        return {"YEAR": year, "summary": summary, "months": months, "days": days}


@app.get("/api/begehungen/zeit/{year}/{month}", response_model=BegehungenMonthDetail)
def get_begehungen_month(
    year: int,
    month: int,
    person_id: Optional[int] = None,
    only_mine: bool = True,
):
    date_start, date_end = _month_range(year, month)
    with db() as con:
        owner_id = _owner_id(con)
        nutzer_id = _owner_nutzer_id(con)
        role_cte, role_params = owner_role_cte(owner_id)
        notes_cte, notes_params = _day_notes_cte(con, nutzer_id)
        conditions, filter_params = _begehungen_filter_sql(
            owner_id=owner_id,
            only_mine=only_mine,
            person_id=person_id,
            date_start=date_start,
            date_end=date_end,
            require_date=True,
        )
        where = "WHERE " + " AND ".join(conditions)

        summary = _fetch_temporal_summary(
            con,
            role_cte=role_cte,
            role_params=role_params,
            notes_cte=notes_cte,
            notes_params=notes_params,
            where=where,
            filter_params=filter_params,
        )
        days = rows(
            con,
            f"""
            WITH {role_cte},
                 {notes_cte}
            SELECT b.DATUM,
                   CAST(substr(b.DATUM, 1, 4) AS INTEGER) AS YEAR,
                   CAST(substr(b.DATUM, 6, 2) AS INTEGER) AS MONTH,
                   CAST(substr(b.DATUM, 9, 2) AS INTEGER) AS DAY,
                   {OWNER_ROLE_COUNT_COLS},
                   COALESCE(dn.N_NOTIZEN, 0) AS N_NOTIZEN,
                   GROUP_CONCAT(DISTINCT ge.GEBIET) AS GEBIETE,
                   GROUP_CONCAT(DISTINCT gp.GIPFEL) AS GIPFEL
            FROM BEGEHUNGEN b
            LEFT JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
            LEFT JOIN day_notes dn ON dn.DATUM = b.DATUM
            JOIN WEGE w ON w.ID = b.WEG_ID
            JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
            LEFT JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID
            {where}
            GROUP BY b.DATUM
            ORDER BY b.DATUM DESC
            """,
            role_params + notes_params + filter_params,
        )
        return {"YEAR": year, "MONTH": month, "summary": summary, "days": days}


@app.get("/api/begehungen/zeit/{year}/{month}/{day}", response_model=BegehungenDayDetail)
def get_begehungen_day(
    year: int,
    month: int,
    day: int,
    person_id: Optional[int] = None,
    only_mine: bool = True,
):
    datum = _validate_calendar_day(year, month, day)
    with db() as con:
        owner_id = _owner_id(con)
        nutzer_id = _owner_nutzer_id(con)
        role_cte, role_params = owner_role_cte(owner_id)
        notes_cte, notes_params = _day_notes_cte(con, nutzer_id)
        conditions, filter_params = _begehungen_filter_sql(
            owner_id=owner_id,
            only_mine=only_mine,
            person_id=person_id,
            exact_date=datum,
        )
        where = "WHERE " + " AND ".join(conditions)

        summary = _fetch_temporal_summary(
            con,
            role_cte=role_cte,
            role_params=role_params,
            notes_cte=notes_cte,
            notes_params=notes_params,
            where=where,
            filter_params=filter_params,
        )

        tagesnotizen: list[dict] = []
        if nutzer_id is not None and _has_table(con, "TAGESNOTIZ"):
            tagesnotizen = rows(
                con,
                """
                SELECT ID, DATUM, NUTZER, TITEL, NOTIZ, PRIVAT, DRUCKEN
                FROM TAGESNOTIZ
                WHERE NUTZER = ? AND DATUM = ?
                ORDER BY ID
                """,
                (nutzer_id, datum),
            )
            summary["N_NOTIZEN"] = len(tagesnotizen)

        has_posnr = _has_column(con, "BEGEHUNGEN", "POSNR")
        existing = _existing_tables(con)
        weg_cols = _table_columns(con, "WEGE")
        grdo_select = _optional_columns_sql(con, "WEGE", "w", ("GRDO",))
        msl_select, msl_joins = _weg_msl_summary_sql(con, existing, weg_cols)
        posnr_select = "b.POSNR" if has_posnr else "NULL AS POSNR"
        posnr_order = (
            "CASE WHEN b.POSNR IS NULL THEN 1 ELSE 0 END, b.POSNR, b.ID"
            if has_posnr
            else "b.ID"
        )
        unscoped_flag = 1 if owner_id is None else 0
        items = rows(
            con,
            f"""
            WITH {role_cte}
            SELECT b.ID, b.DATUM, {posnr_select}, b.NOTIZ,
                    w.WEG, w.ID as WEG_ID,
                    w.GRDX, g.GRDR as GRAD_TEXT, {grdo_select},
                    {msl_select},
                   gp.GIPFEL, gp.ID as GIPFEL_ID,
                   ge.GEBIET, ge.ID as GEBIET_ID,
                   GROUP_CONCAT(DISTINCT p.VORNAME || ' ' || p.NAME) as PARTNER,
                   GROUP_CONCAT(DISTINCT bs.STIL) as STIL,
                   GROUP_CONCAT(DISTINCT bg.ART) as ART,
                   CASE WHEN o.is_attempt = 1 THEN 1 ELSE 0 END as VERSUCH,
                   CASE WHEN o.BEGEHUNG_ID IS NOT NULL OR ? = 1 THEN 1 ELSE 0 END as EIGENE,
                   {OWNER_ROLE_CASE} as OWNER_ROLE
            FROM BEGEHUNGEN b
            LEFT JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
            JOIN WEGE w ON w.ID = b.WEG_ID
            JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
            LEFT JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID
            LEFT JOIN GRADE g ON g.GRDX = w.GRDX
            {msl_joins}
            LEFT JOIN SEILSCHAFT s ON s.BEGEHUNG_ID = b.ID
            LEFT JOIN PERSONEN p ON p.ID = s.PERSON_ID
            LEFT JOIN BEGSTIL bs ON bs.ID = s.STIL
            LEFT JOIN BEGART bg ON bg.ID = s.ART
            {where}
            GROUP BY b.ID
            ORDER BY {posnr_order}
            """,
            role_params + [unscoped_flag] + filter_params,
        )
        for item in items:
            item["VERSUCH"] = bool(item["VERSUCH"])
            item["EIGENE"] = bool(item["EIGENE"])

        return {
            "DATUM": datum,
            "YEAR": year,
            "MONTH": month,
            "DAY": day,
            "summary": summary,
            "tagesnotizen": tagesnotizen,
            "items": items,
        }


def _fetch_begehung_detail(con, beg_id: int):
    existing = _existing_tables(con)
    weg_cols = _table_columns(con, "WEGE")
    msl_select, msl_joins = _weg_msl_summary_sql(con, existing, weg_cols)
    beg = one(con, f"""
        SELECT b.*, w.WEG, w.GRDX, g.GRDR as GRAD_TEXT,
               {msl_select},
               gp.GIPFEL, ge.GEBIET, r.REGION
        FROM BEGEHUNGEN b
        JOIN WEGE w ON w.ID = b.WEG_ID
        JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
        LEFT JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID
        LEFT JOIN REGIONEN r ON r.ID = ge.REGION_ID
        LEFT JOIN GRADE g ON g.GRDX = w.GRDX
        {msl_joins}
        WHERE b.ID = ?
    """, (beg_id,))
    if not beg:
        return None
    beg["seilschaft"] = rows(con, f"""
        SELECT s.ID, s.PERSON_ID, s.ART as ART_ID, s.STIL as STIL_ID,
               s.VERSUCH, s.V, s.POSNR, s.GRDXBEG, gr.GRDR as GRAD_BEG_TEXT,
               p.NAME, p.VORNAME, p.SPITZNAME,
               bg.ART, bs.STIL as STIL, s.NOTIZ
        FROM SEILSCHAFT s
        LEFT JOIN PERSONEN p ON p.ID = s.PERSON_ID
        LEFT JOIN BEGART bg ON bg.ID = s.ART
        LEFT JOIN BEGSTIL bs ON bs.ID = s.STIL
        LEFT JOIN GRADE gr ON gr.GRDX = s.GRDXBEG
        WHERE s.BEGEHUNG_ID = ?
        ORDER BY {_position_order_sql(con, "SEILSCHAFT", "s", "s.ID")}
    """, (beg_id,))
    beg.update(_owner_ascent_counters(con, _owner_id(con), beg_id))
    return beg


def _insert_seilschaft_entries(con, beg_id: int, entries: list[SeilschaftEntry]) -> None:
    route = one(con, '''SELECT w.GRDX, w.GRDXOU, w.GRDXRP FROM WEGE w
                       JOIN BEGEHUNGEN b ON b.WEG_ID = w.ID WHERE b.ID = ?''', (beg_id,))
    for entry in entries:
        _check_reference(con, "PERSONEN", entry.PERSON_ID, "PERSON_ID")
        _check_reference(con, "BEGART", entry.ART, "ART")
        _check_reference(con, "BEGSTIL", entry.STIL, "STIL")
        role = one(con, "SELECT V FROM BEGART WHERE ID = ?", (entry.ART,))
        style = one(con, "SELECT BEWERTUNG FROM BEGSTIL WHERE ID = ?", (entry.STIL,)) if entry.STIL is not None else None
        grade = entry.GRDXBEG if "GRDXBEG" in entry.model_fields_set else _derive_ascent_grade(route, style)
        _check_grades_exist(con, {"GRDXBEG": grade})
        con.execute(
            """
            INSERT INTO SEILSCHAFT (
                BEGEHUNG_ID, PERSON_ID, ART, STIL, VERSUCH, V, POSNR, NOTIZ, GRDXBEG
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                beg_id,
                entry.PERSON_ID,
                entry.ART,
                entry.STIL,
                entry.VERSUCH,
                "T" if role["V"] == "T" else "F",
                _append_position(con, "SEILSCHAFT", {"BEGEHUNG_ID": beg_id}),
                entry.NOTIZ,
                grade,
            ),
        )


def _derive_ascent_grade(route: dict, style: Optional[dict]) -> Optional[int]:
    field = {2: "GRDXOU", 3: "GRDXRP"}.get((style or {}).get("BEWERTUNG"), "GRDX")
    candidate = route.get(field)
    if candidate is not None and candidate > 0:
        return candidate
    base = route.get("GRDX")
    return base if base is not None and base > 0 else None


@app.get("/api/begehungen/{beg_id}", response_model=BegehungDetail)
def get_begehung_detail(beg_id: int):
    with db() as con:
        detail = _fetch_begehung_detail(con, beg_id)
        return detail if detail is not None else JSONResponse({})


@app.post("/api/begehungen", status_code=201, response_model=BegehungDetail)
def create_begehung(payload: BegehungPayload):
    try:
        with write_db() as con:
            data = payload.model_dump(exclude_unset=True, exclude={"seilschaft"})
            data.update(BEG_GUID=_new_guid(), X="F", DU="F", INDATE=_now_tb_timestamp(), LASTUPDATE=_now_tb_timestamp())
            _ensure_table_writable(con, "BEGEHUNGEN", tuple(data), (("WEG_ID", "WEGE", "ID"),))
            _check_reference(con, "WEGE", data["WEG_ID"], "WEG_ID")
            _place_record(con, "BEGEHUNGEN", data)
            beg_id = _persist_record(con, "BEGEHUNGEN", data)
            _insert_seilschaft_entries(con, beg_id, payload.seilschaft)
            return _fetch_begehung_detail(con, beg_id)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=422, detail=f"Database integrity error: {exc}") from exc


@app.put("/api/begehungen/{beg_id}", response_model=BegehungDetail)
def update_begehung(beg_id: int, payload: BegehungPayload):
    try:
        with write_db() as con:
            existing = one(con, "SELECT * FROM BEGEHUNGEN WHERE ID = ?", (beg_id,))
            if not existing:
                raise HTTPException(status_code=404, detail=f"Begehung {beg_id} not found")
            data = payload.model_dump(exclude_unset=True, exclude={"seilschaft"})
            data["LASTUPDATE"] = _now_tb_timestamp()
            _ensure_table_writable(con, "BEGEHUNGEN", tuple(data), (("WEG_ID", "WEGE", "ID"),))
            _check_reference(con, "WEGE", data["WEG_ID"], "WEG_ID")
            _place_record(con, "BEGEHUNGEN", data, existing)
            _persist_record(con, "BEGEHUNGEN", data, beg_id)
            if "seilschaft" in payload.model_fields_set:
                con.execute("DELETE FROM SEILSCHAFT WHERE BEGEHUNG_ID = ?", (beg_id,))
                _insert_seilschaft_entries(con, beg_id, payload.seilschaft)
            return _fetch_begehung_detail(con, beg_id)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=422, detail=f"Database integrity error: {exc}") from exc


@app.delete("/api/begehungen/{beg_id}", response_model=DeleteResult)
def delete_begehung(beg_id: int, force: bool = Query(False)):
    try:
        with write_db() as con:
            if not one(con, "SELECT ID FROM BEGEHUNGEN WHERE ID = ?", (beg_id,)):
                raise HTTPException(status_code=404, detail=f"Begehung {beg_id} not found")
            dependents = _count_begehung_dependents(con, beg_id)
            if dependents and not force:
                raise HTTPException(
                    status_code=409,
                    detail={
                        "message": (
                            f"Begehung {beg_id} has dependent records; "
                            "retry with force=true to cascade delete."
                        ),
                        "dependents": dependents,
                    },
                )
            deleted: dict[str, int] = {}
            seil_cur = con.execute("DELETE FROM SEILSCHAFT WHERE BEGEHUNG_ID = ?", (beg_id,))
            if seil_cur.rowcount > 0:
                deleted["SEILSCHAFT"] = seil_cur.rowcount
            con.execute("DELETE FROM BEGEHUNGEN WHERE ID = ?", (beg_id,))
            deleted["BEGEHUNGEN"] = 1
            return {"deleted": deleted}
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409, detail=f"Cannot delete Begehung due to foreign key constraint: {exc}"
        ) from exc


# ── Tagesnotizen ─────────────────────────────────────────────────────────────


def _fetch_tagesnotiz(con: sqlite3.Connection, notiz_id: int) -> Optional[dict]:
    return one(
        con,
        """
        SELECT ID, DATUM, NUTZER, TITEL, NOTIZ, PRIVAT, DRUCKEN
        FROM TAGESNOTIZ
        WHERE ID = ?
        """,
        (notiz_id,),
    )


@app.post("/api/tagesnotizen", status_code=201, response_model=Tagesnotiz)
def create_tagesnotiz(payload: TagesnotizCreatePayload):
    try:
        with write_db() as con:
            _ensure_tagesnotiz_writable(con)
            nutzer_id = _owner_nutzer_id(con)
            if nutzer_id is None:
                raise HTTPException(
                    status_code=422,
                    detail="No active NUTZER record found; cannot create Tagesnotiz.",
                )
            cur = con.execute(
                """
                INSERT INTO TAGESNOTIZ (DATUM, NUTZER, TITEL, NOTIZ, PRIVAT, DRUCKEN)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    payload.DATUM,
                    nutzer_id,
                    payload.TITEL,
                    payload.NOTIZ,
                    payload.PRIVAT or "F",
                    payload.DRUCKEN or "F",
                ),
            )
            return _fetch_tagesnotiz(con, cur.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=422, detail=f"Database integrity error: {exc}") from exc


@app.put("/api/tagesnotizen/{notiz_id}", response_model=Tagesnotiz)
def update_tagesnotiz(notiz_id: int, payload: TagesnotizUpdatePayload):
    try:
        with write_db() as con:
            _ensure_tagesnotiz_writable(con)
            existing = _fetch_tagesnotiz(con, notiz_id)
            if not existing:
                raise HTTPException(status_code=404, detail=f"Tagesnotiz {notiz_id} not found")
            con.execute(
                """
                UPDATE TAGESNOTIZ
                SET DATUM = ?, TITEL = ?, NOTIZ = ?, PRIVAT = ?, DRUCKEN = ?
                WHERE ID = ?
                """,
                (
                    payload.DATUM if payload.DATUM is not None else existing["DATUM"],
                    payload.TITEL,
                    payload.NOTIZ,
                    payload.PRIVAT if payload.PRIVAT is not None else existing["PRIVAT"],
                    payload.DRUCKEN if payload.DRUCKEN is not None else existing["DRUCKEN"],
                    notiz_id,
                ),
            )
            return _fetch_tagesnotiz(con, notiz_id)
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=422, detail=f"Database integrity error: {exc}") from exc


@app.delete("/api/tagesnotizen/{notiz_id}", response_model=DeleteResult)
def delete_tagesnotiz(notiz_id: int):
    try:
        with write_db() as con:
            _ensure_tagesnotiz_writable(con)
            if not _fetch_tagesnotiz(con, notiz_id):
                raise HTTPException(status_code=404, detail=f"Tagesnotiz {notiz_id} not found")
            con.execute("DELETE FROM TAGESNOTIZ WHERE ID = ?", (notiz_id,))
            return {"deleted": {"TAGESNOTIZ": 1}}
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=409, detail=f"Cannot delete Tagesnotiz due to foreign key constraint: {exc}"
        ) from exc


# ── Statistik ────────────────────────────────────────────────────────────────

@app.get("/api/stats", response_model=Stats)
def get_stats():
    with db() as con:
        owner_id = _owner_id(con)
        own, p = owner_ascent_filter(owner_id, successful_only=True)
        role_cte, role_params = owner_role_cte(owner_id)

        # Ascents per year (successful owner ascents split by lead/follow)
        if owner_id is not None:
            per_year = rows(con, f"""
                WITH {role_cte}
                SELECT strftime('%Y', b.DATUM) as JAHR,
                       COUNT(*) as N,
                       COALESCE(SUM(CASE WHEN o.is_lead = 1 THEN 1 ELSE 0 END), 0) as N_LEAD,
                       COALESCE(SUM(CASE WHEN o.is_lead = 0 THEN 1 ELSE 0 END), 0) as N_FOLLOW
                FROM BEGEHUNGEN b
                JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
                WHERE b.DATUM IS NOT NULL AND o.is_attempt = 0
                GROUP BY JAHR ORDER BY JAHR
            """, role_params)
        else:
            per_year = rows(con, """
                SELECT strftime('%Y', DATUM) as JAHR,
                       COUNT(*) as N,
                       0 as N_LEAD,
                       0 as N_FOLLOW
                FROM BEGEHUNGEN b WHERE DATUM IS NOT NULL
                GROUP BY JAHR ORDER BY JAHR
            """)

        # Grade distribution of ascents (successful owner ascents split by lead/follow)
        if owner_id is not None:
            grade_dist = rows(con, f"""
                WITH {role_cte}
                SELECT g.GRDR as GRAD,
                       COUNT(*) as N,
                       COALESCE(SUM(CASE WHEN o.is_lead = 1 THEN 1 ELSE 0 END), 0) as N_LEAD,
                       COALESCE(SUM(CASE WHEN o.is_lead = 0 THEN 1 ELSE 0 END), 0) as N_FOLLOW
                FROM BEGEHUNGEN b
                JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
                JOIN WEGE w ON w.ID = b.WEG_ID
                JOIN GRADE g ON g.GRDX = w.GRDX
                WHERE w.GRDX IS NOT NULL AND w.GRDX > 0 AND o.is_attempt = 0
                GROUP BY w.GRDX ORDER BY w.GRDX
            """, role_params)
        else:
            grade_dist = rows(con, """
                SELECT g.GRDR as GRAD,
                       COUNT(*) as N,
                       0 as N_LEAD,
                       0 as N_FOLLOW
                FROM BEGEHUNGEN b
                JOIN WEGE w ON w.ID = b.WEG_ID
                JOIN GRADE g ON g.GRDX = w.GRDX
                WHERE w.GRDX IS NOT NULL AND w.GRDX > 0
                GROUP BY w.GRDX ORDER BY w.GRDX
            """)

        # Top partners (by ascent count), excluding the owner
        not_owner, p_not_owner = ("s.PERSON_ID <> ?", [owner_id]) if owner_id is not None else ("1 = 1", [])
        top_partners = rows(con, f"""
            SELECT TRIM(COALESCE(p.VORNAME, '') || ' ' || COALESCE(p.NAME, '')) as NAME, COUNT(*) as N
            FROM SEILSCHAFT s
            JOIN BEGEHUNGEN b ON b.ID = s.BEGEHUNG_ID
            JOIN PERSONEN p ON p.ID = s.PERSON_ID
            WHERE {own} AND {not_owner}
            GROUP BY s.PERSON_ID ORDER BY N DESC LIMIT 10
        """, p + p_not_owner)

        # Areas visited
        areas_visited = rows(con, f"""
            SELECT ge.GEBIET, COUNT(DISTINCT b.ID) as N_BEGEHUNGEN,
                   COUNT(DISTINCT gp.ID) as N_GIPFEL
            FROM BEGEHUNGEN b
            JOIN WEGE w ON w.ID = b.WEG_ID
            JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
            JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID
            WHERE {own}
            GROUP BY ge.ID ORDER BY N_BEGEHUNGEN DESC LIMIT 15
        """, p)

        # Summary counts
        if owner_id is not None:
            summary = one(con, f"""
                WITH {role_cte}
                SELECT
                    COUNT(DISTINCT b.ID) as N_BEGEHUNGEN,
                    COALESCE(SUM(CASE WHEN o.is_lead = 1 THEN 1 ELSE 0 END), 0) as N_LEAD,
                    COALESCE(SUM(CASE WHEN o.is_lead = 0 THEN 1 ELSE 0 END), 0) as N_FOLLOW,
                    (SELECT COUNT(*) FROM BEGEHUNGEN ba
                     JOIN owner_roles oa ON oa.BEGEHUNG_ID = ba.ID
                     WHERE oa.is_attempt = 1) as N_ATTEMPTS,
                    COUNT(DISTINCT b.WEG_ID) as N_WEGE,
                    COUNT(DISTINCT gp.ID) as N_GIPFEL,
                    COUNT(DISTINCT ge.ID) as N_GEBIETE,
                    MIN(b.DATUM) as ERSTE,
                    MAX(b.DATUM) as LETZTE
                FROM BEGEHUNGEN b
                JOIN owner_roles o ON o.BEGEHUNG_ID = b.ID
                LEFT JOIN WEGE w ON w.ID = b.WEG_ID
                LEFT JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
                LEFT JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID
                WHERE o.is_attempt = 0
            """, role_params)
        else:
            summary = one(con, """
                SELECT
                    COUNT(DISTINCT b.ID) as N_BEGEHUNGEN,
                    0 as N_LEAD,
                    0 as N_FOLLOW,
                    0 as N_ATTEMPTS,
                    COUNT(DISTINCT b.WEG_ID) as N_WEGE,
                    COUNT(DISTINCT gp.ID) as N_GIPFEL,
                    COUNT(DISTINCT ge.ID) as N_GEBIETE,
                    MIN(b.DATUM) as ERSTE,
                    MAX(b.DATUM) as LETZTE
                FROM BEGEHUNGEN b
                LEFT JOIN WEGE w ON w.ID = b.WEG_ID
                LEFT JOIN GIPFEL gp ON gp.ID = w.GIPFEL_ID
                LEFT JOIN GEBIETE ge ON ge.ID = gp.GEBIET_ID
            """)

        return {
            "summary": summary,
            "per_year": per_year,
            "grade_dist": grade_dist,
            "top_partners": top_partners,
            "areas_visited": areas_visited,
        }


# ── Database Backup & Restore ────────────────────────────────────────────────


@app.get("/api/backup/status", response_model=BackupStatus)
def get_backup_status():
    return database_status(get_db_path())


@app.get(
    "/api/backup",
    response_class=FileResponse,
    responses={
        200: {
            "description": "SQLite database backup archive or raw SQLite file",
            "content": {
                "application/zip": {"schema": {"type": "string", "format": "binary"}},
                "application/vnd.sqlite3": {"schema": {"type": "string", "format": "binary"}},
            },
        }
    },
)
def download_backup(format: BackupFormat = Query("zip")):
    target = get_db_path()
    problem = database_missing_problem(target)
    if problem:
        raise HTTPException(status_code=503, detail=problem)

    tmp_dir = Path(tempfile.mkdtemp(prefix="tb-backup-"))
    filename = default_backup_filename(target, format)
    out_path = tmp_dir / filename
    try:
        create_backup(target, out_path, fmt=format, force=True)
    except Exception:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        raise

    media_type = "application/zip" if format == "zip" else "application/vnd.sqlite3"
    return FileResponse(
        out_path,
        media_type=media_type,
        filename=filename,
        headers={"Cache-Control": "no-store"},
        background=BackgroundTask(shutil.rmtree, tmp_dir, True),
    )


async def _stream_upload_to_file(
    request: Request, upload_path: Path, limit: int, label: str
) -> None:
    total_bytes = 0
    with upload_path.open("wb") as fh:
        async for chunk in request.stream():
            if not chunk:
                continue
            total_bytes += len(chunk)
            if total_bytes > limit:
                raise HTTPException(
                    status_code=413,
                    detail=f"Uploaded {label} exceeds maximum allowed size of {limit} bytes.",
                )
            fh.write(chunk)
    if total_bytes == 0:
        raise HTTPException(status_code=400, detail=f"Uploaded {label} file is empty.")


@app.post(
    "/api/backup/restore",
    response_model=BackupRestoreResult,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/octet-stream": {"schema": {"type": "string", "format": "binary"}},
                "application/zip": {"schema": {"type": "string", "format": "binary"}},
                "application/vnd.sqlite3": {"schema": {"type": "string", "format": "binary"}},
            },
        }
    },
)
async def restore_backup(request: Request):
    if not _MAINTENANCE_LOCK.acquire(blocking=False):
        raise HTTPException(
            status_code=409,
            detail="A database maintenance operation (restore or catalog import) is already in progress.",
        )

    tmp_dir = Path(tempfile.mkdtemp(prefix="tb-restore-upload-"))
    upload_path = tmp_dir / "upload.bin"
    limit = max_backup_bytes()
    try:
        await _stream_upload_to_file(request, upload_path, limit, "backup")

        target = get_db_path()
        try:
            summary = await anyio.to_thread.run_sync(
                lambda: restore_database(upload_path, target, max_bytes=limit)
            )
        except BackupSizeError as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from exc
        except BackupValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        invalidate_integrity_cache(target)
        prev_path = summary["previous_backup_path"]
        return {
            "restored": True,
            "input_format": summary["input_format"],
            "previous_backup_created": summary["previous_backup_created"],
            "previous_backup_filename": Path(prev_path).name if prev_path else None,
            "tables": summary["tables"],
            "counts": summary["counts"],
            "manifest_verified": summary["manifest_verified"],
        }
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        _MAINTENANCE_LOCK.release()


_CATALOG_UPLOAD_OPENAPI_EXTRA = {
    "requestBody": {
        "required": True,
        "content": {
            "application/octet-stream": {"schema": {"type": "string", "format": "binary"}},
            "application/zip": {"schema": {"type": "string", "format": "binary"}},
            "application/json": {"schema": {"type": "string", "format": "binary"}},
        },
    }
}


@app.post(
    "/api/catalog/import/preview",
    response_model=CatalogImportPreview,
    openapi_extra=_CATALOG_UPLOAD_OPENAPI_EXTRA,
)
async def preview_catalog_import_endpoint(
    request: Request,
    mode: CatalogImportMode = Query("fill-missing"),
):
    target = get_db_path()
    ensure_writable_schema(target)

    tmp_dir = Path(tempfile.mkdtemp(prefix="tb-catalog-preview-"))
    upload_path = tmp_dir / "package.bin"
    limit = max_backup_bytes()
    try:
        await _stream_upload_to_file(request, upload_path, limit, "catalog package")
        try:
            return await anyio.to_thread.run_sync(
                lambda: preview_catalog_import(
                    upload_path, target, mode=mode, max_bytes=limit
                )
            )
        except CatalogSizeError as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from exc
        except CatalogValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except CatalogSchemaError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@app.post(
    "/api/catalog/import",
    response_model=CatalogImportResult,
    openapi_extra=_CATALOG_UPLOAD_OPENAPI_EXTRA,
)
async def apply_catalog_import_endpoint(
    request: Request,
    mode: CatalogImportMode = Query("fill-missing"),
):
    if not _MAINTENANCE_LOCK.acquire(blocking=False):
        raise HTTPException(
            status_code=409,
            detail="A database maintenance operation (restore or catalog import) is already in progress.",
        )

    tmp_dir = Path(tempfile.mkdtemp(prefix="tb-catalog-import-"))
    upload_path = tmp_dir / "package.bin"
    limit = max_backup_bytes()
    try:
        target = get_db_path()
        ensure_writable_schema(target)
        await _stream_upload_to_file(request, upload_path, limit, "catalog package")
        try:
            result = await anyio.to_thread.run_sync(
                lambda: import_catalog(
                    upload_path, target, mode=mode, create_backup=True, max_bytes=limit
                )
            )
        except CatalogSizeError as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from exc
        except CatalogValidationError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except CatalogSchemaError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        invalidate_integrity_cache(target)
        return result
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        _MAINTENANCE_LOCK.release()


# ── Frontend (SPA) ───────────────────────────────────────────────────────────
# Registered last so it never shadows API routes.

IMMUTABLE_CACHE = {"Cache-Control": "public, max-age=31536000, immutable"}
NO_CACHE = {"Cache-Control": "no-cache"}


@app.api_route(
    "/api/{rest:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    include_in_schema=False,
)
def api_not_found(rest: str):
    raise HTTPException(status_code=404, detail="Not Found")


@app.get("/{full_path:path}", include_in_schema=False)
def frontend(full_path: str):
    if full_path == "api" or "\x00" in full_path:
        raise HTTPException(status_code=404, detail="Not Found")

    dist = get_frontend_dist()
    problem = frontend_build_problem(dist)
    if problem:
        return PlainTextResponse(problem, status_code=503)

    root = os.path.realpath(dist)
    root_prefix = root + os.sep
    if full_path:
        candidate = os.path.normpath(os.path.join(root, full_path))
        if not candidate.startswith(root_prefix):
            raise HTTPException(status_code=404, detail="Not Found")
        resolved = os.path.realpath(candidate)
        if not resolved.startswith(root_prefix):
            raise HTTPException(status_code=404, detail="Not Found")
        assets_prefix = os.path.join(root, "assets") + os.sep
        is_asset = resolved.startswith(assets_prefix)
        if os.path.isfile(resolved):
            return FileResponse(resolved, headers=IMMUTABLE_CACHE if is_asset else NO_CACHE)
        if is_asset:
            raise HTTPException(status_code=404, detail="Not Found")

    return FileResponse(os.path.join(root, "index.html"), headers=NO_CACHE)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="app.py",
        description="Tourenbuch light backend server (FastAPI REST API and web UI).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Environment variables:\n"
            f"  TB_DB_PATH   Path to SQLite database (default: {DEFAULT_DB.name})\n\n"
            "Examples:\n"
            "  py app.py\n"
            "  py app.py --api-only\n"
            "  py app.py --host 127.0.0.1 --port 8000 --no-reload\n"
            "  TB_DB_PATH=./TB6_fresh.sqlite py app.py"
        ),
    )
    parser.add_argument(
        "--api-only",
        action="store_true",
        help="serve only /api without requiring a frontend build (frontend development)",
    )
    parser.add_argument(
        "--host",
        default="0.0.0.0",
        help="host address to bind (default: 0.0.0.0)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="port to listen on (default: 8000)",
    )
    parser.add_argument(
        "--no-reload",
        action="store_true",
        help="disable uvicorn auto-reload and pass the FastAPI app object directly",
    )
    return parser


def run_server(
    host: str = "127.0.0.1",
    port: int = 8000,
    *,
    reload: bool = False,
) -> None:
    """Start uvicorn serving the FastAPI app (directly when reload is disabled)."""
    import uvicorn

    target = "app:app" if reload else app
    uvicorn.run(target, host=host, port=port, reload=reload)


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    db_problem = database_missing_problem(get_db_path())
    if db_problem:
        print(f"ERROR: {db_problem}", file=sys.stderr)
        return 1

    if not args.api_only:
        problem = frontend_build_problem(get_frontend_dist())
        if problem:
            print(f"ERROR: {problem}", file=sys.stderr)
            print("Use 'py app.py --api-only' to serve the API without the web UI.", file=sys.stderr)
            return 1

    run_server(host=args.host, port=args.port, reload=not args.no_reload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
