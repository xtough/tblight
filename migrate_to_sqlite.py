"""
Migrate Tourenbuch 6 Firebird 2.1 database to SQLite.
Uses isql.exe (FB 2.1) to extract data since Python FB drivers require FB 3+.
"""

import argparse
import os
from pathlib import Path
import sqlite3
import shutil
import subprocess
import re
import sys

ROOT = Path(__file__).parent

DEFAULT_WINDOWS_ISQL = Path('C:/Program Files/Firebird/Firebird_2_1/bin/isql.exe')
DEFAULT_TBBACKUP = ROOT / 'TB6DATENBANK.FDB'
DEFAULT_FB_HOST = 'localhost'
DEFAULT_FB_USER = 'SYSDBA'
DEFAULT_FB_PASS = 'masterkey'


def normalize_backup_path(path_value):
    backup = Path(path_value)
    if not backup.is_absolute():
        backup = ROOT / backup
    return backup.resolve()


def build_firebird_dsn(host, backup_path):
    normalized = normalize_backup_path(backup_path)
    return f'{host}:{normalized.as_posix()}'


def resolve_isql_path(preferred=None):
    if preferred:
        return Path(preferred)
    env_path = os.getenv('TB_ISQL_PATH')
    if env_path:
        return Path(env_path)
    found = shutil.which('isql')
    if found:
        return Path(found)
    return DEFAULT_WINDOWS_ISQL


def default_runtime_config():
    backup = normalize_backup_path(os.getenv('TBBACKUP', str(DEFAULT_TBBACKUP)))
    host = os.getenv('TB_FIREBIRD_HOST', DEFAULT_FB_HOST)
    user = os.getenv('TB_FIREBIRD_USER', DEFAULT_FB_USER)
    password = os.getenv('TB_FIREBIRD_PASS', DEFAULT_FB_PASS)
    isql_path = resolve_isql_path()
    return {
        'tbbackup': backup,
        'fb_host': host,
        'fb_user': user,
        'fb_pass': password,
        'isql': isql_path,
        'fb_dsn': build_firebird_dsn(host, backup),
    }


RUNTIME = default_runtime_config()

# Kept for compatibility with modules importing these names.
ISQL = str(RUNTIME['isql'])
FB_DSN = RUNTIME['fb_dsn']
FB_USER = RUNTIME['fb_user']
FB_PASS = RUNTIME['fb_pass']
SQLITE_DB = ROOT / 'TB6.sqlite'
SQLITE_CANDIDATE_DB = ROOT / 'TB6.sqlite.candidate'
VALIDATION_SCRIPT = ROOT / 'validate_migration_fidelity.py'
ER_DIAGRAM_PATH = ROOT / 'ER_diagram.md'
FIELD_SEPARATOR = chr(31)
RECORD_SEPARATOR = chr(30)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--accepted-db', default=str(SQLITE_DB), help='Accepted SQLite database path')
    parser.add_argument('--candidate-db', default=str(SQLITE_CANDIDATE_DB), help='Candidate SQLite database path written before validation')
    parser.add_argument('--er-diagram', action='store_true',
                        help='Write ER_diagram.md beside the candidate database and print the Mermaid diagram')
    parser.add_argument('--tbbackup', default=os.getenv('TBBACKUP', str(DEFAULT_TBBACKUP)), help='Firebird backup/database file path (TBBACKUP)')
    parser.add_argument('--fb-host', default=os.getenv('TB_FIREBIRD_HOST', DEFAULT_FB_HOST), help='Firebird host used to build DSN')
    parser.add_argument('--fb-user', default=os.getenv('TB_FIREBIRD_USER', DEFAULT_FB_USER), help='Firebird user name')
    parser.add_argument('--fb-pass', default=os.getenv('TB_FIREBIRD_PASS', DEFAULT_FB_PASS), help='Firebird password')
    parser.add_argument('--isql', default=os.getenv('TB_ISQL_PATH'), help='Path to Firebird isql executable')
    return parser.parse_args(argv)


def configure_runtime(args):
    runtime = {
        'tbbackup': normalize_backup_path(args.tbbackup),
        'fb_host': args.fb_host,
        'fb_user': args.fb_user,
        'fb_pass': args.fb_pass,
        'isql': resolve_isql_path(args.isql),
    }
    runtime['fb_dsn'] = build_firebird_dsn(runtime['fb_host'], runtime['tbbackup'])
    return runtime


def apply_runtime(runtime):
    global RUNTIME, ISQL, FB_DSN, FB_USER, FB_PASS
    RUNTIME = runtime
    ISQL = str(runtime['isql'])
    FB_DSN = runtime['fb_dsn']
    FB_USER = runtime['fb_user']
    FB_PASS = runtime['fb_pass']


def preflight_diagnostics(runtime):
    print('Preflight diagnostics:')
    print(f"  ROOT: {ROOT}")
    print(f"  TBBACKUP: {runtime['tbbackup']}")
    print(f"  Firebird host: {runtime['fb_host']}")
    print(f"  Firebird DSN: {runtime['fb_dsn']}")
    print(f"  isql path: {runtime['isql']}")
    print(f"  Validation script: {VALIDATION_SCRIPT}")

    errors = []
    if not Path(runtime['tbbackup']).exists():
        errors.append(f"Missing Firebird input file: {runtime['tbbackup']}")
    if not Path(runtime['isql']).exists():
        errors.append(f"Missing isql executable: {runtime['isql']} (set TB_ISQL_PATH or --isql)")
    if not VALIDATION_SCRIPT.exists():
        errors.append(f"Missing validation script: {VALIDATION_SCRIPT}")

    if errors:
        print('Preflight failed:')
        for err in errors:
            print(f'  - {err}')
        return False
    return True


def isql(sql):
    """Run SQL via isql and return stdout as a string."""
    result = subprocess.run(
        [str(RUNTIME['isql']), RUNTIME['fb_dsn'], '-user', RUNTIME['fb_user'], '-password', RUNTIME['fb_pass'], '-q'],
        input=sql.encode('latin-1'),
        capture_output=True,
        timeout=120,
    )
    return result.stdout.decode('latin-1', errors='replace')


def clean_isql_output(raw):
    raw = re.sub(r'^Database:.*?(\r?\n)', '', raw)
    return raw.replace('SQL> ', '')


def get_tables():
    out = isql("SELECT TRIM(RDB$RELATION_NAME) FROM RDB$RELATIONS "
               "WHERE RDB$SYSTEM_FLAG = 0 AND RDB$VIEW_BLR IS NULL "
               "ORDER BY 1;")
    tables = []
    for line in out.splitlines():
        line = line.strip()
        if (
            line
            and line.upper() not in ('', 'TRIM')
            and not line.startswith('=')
            and not line.startswith('Database')
            and not line.startswith('SQL>')
        ):
            tables.append(line)
    return tables


def get_columns(table):
    """Return list of (name, type_str) for a table."""
    sql = f"""
SELECT TRIM(rf.RDB$FIELD_NAME),
       f.RDB$FIELD_TYPE,
       f.RDB$FIELD_SUB_TYPE,
       f.RDB$FIELD_SCALE,
       f.RDB$FIELD_LENGTH
FROM RDB$RELATION_FIELDS rf
JOIN RDB$FIELDS f ON f.RDB$FIELD_NAME = rf.RDB$FIELD_SOURCE
WHERE TRIM(rf.RDB$RELATION_NAME) = '{table}'
ORDER BY rf.RDB$FIELD_POSITION;
"""
    out = isql(sql)
    columns = []
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith('=') or line.startswith('Database') or line.startswith('RDB$'):
            continue
        parts = line.split()
        if len(parts) >= 2:
            name = parts[0]
            try:
                ftype = int(parts[1])
                sub   = int(parts[2]) if len(parts) > 2 else 0
                scale = int(parts[3]) if len(parts) > 3 else 0
            except ValueError:
                continue
            columns.append((name, ftype, sub, scale))
    return columns


def fb_to_sqlite_type(ftype, sub, scale):
    if ftype in (7, 8, 16):   # SMALLINT, INTEGER, INT64
        return 'REAL' if scale < 0 else 'INTEGER'
    if ftype in (10, 11, 27): # FLOAT, D_FLOAT, DOUBLE
        return 'REAL'
    if ftype in (12, 13, 35): # DATE, TIME, TIMESTAMP
        return 'TEXT'
    if ftype == 261:          # BLOB
        return 'TEXT' if sub == 1 else 'BLOB'
    if ftype == 23:           # BOOLEAN
        return 'INTEGER'
    return 'TEXT'


def get_foreign_keys():
    """Return list of (table, column, ref_table, ref_column) from Firebird metadata."""
    sql = """
SELECT TRIM(rc.RDB$RELATION_NAME),
       TRIM(iseg.RDB$FIELD_NAME),
       TRIM(refc.RDB$RELATION_NAME),
       TRIM(fseg.RDB$FIELD_NAME)
FROM RDB$RELATION_CONSTRAINTS rc
JOIN RDB$REF_CONSTRAINTS ref ON ref.RDB$CONSTRAINT_NAME = rc.RDB$CONSTRAINT_NAME
JOIN RDB$RELATION_CONSTRAINTS refc ON refc.RDB$CONSTRAINT_NAME = ref.RDB$CONST_NAME_UQ
JOIN RDB$INDEX_SEGMENTS iseg ON iseg.RDB$INDEX_NAME = rc.RDB$INDEX_NAME
JOIN RDB$INDEX_SEGMENTS fseg ON fseg.RDB$INDEX_NAME = refc.RDB$INDEX_NAME
WHERE rc.RDB$CONSTRAINT_TYPE = 'FOREIGN KEY'
ORDER BY 1, 2;
"""
    out = isql(sql)
    fks = []
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith('=') or line.startswith('Database') or line.startswith('RDB$') or line.startswith('TRIM'):
            continue
        parts = line.split()
        if len(parts) == 4:
            fks.append(tuple(parts))
    return fks


def get_primary_keys():
    """Return dict mapping table -> ordered list of PRIMARY KEY column names."""
    sql = """
SELECT TRIM(rc.RDB$RELATION_NAME),
       TRIM(iseg.RDB$FIELD_NAME),
       iseg.RDB$FIELD_POSITION
FROM RDB$RELATION_CONSTRAINTS rc
JOIN RDB$INDEX_SEGMENTS iseg ON iseg.RDB$INDEX_NAME = rc.RDB$INDEX_NAME
WHERE rc.RDB$CONSTRAINT_TYPE = 'PRIMARY KEY'
ORDER BY 1, 3;
"""
    out = isql(sql)
    pks = {}
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith('=') or line.startswith('Database') or line.startswith('RDB$') or line.startswith('TRIM'):
            continue
        parts = line.split()
        if len(parts) >= 2:
            table, col = parts[0], parts[1]
            pks.setdefault(table, []).append(col)
    return pks


def get_not_null_columns():
    """Return dict mapping table -> set of NOT NULL column names from Firebird metadata."""
    sql = """
SELECT TRIM(rf.RDB$RELATION_NAME),
       TRIM(rf.RDB$FIELD_NAME)
FROM RDB$RELATION_FIELDS rf
JOIN RDB$FIELDS f ON f.RDB$FIELD_NAME = rf.RDB$FIELD_SOURCE
JOIN RDB$RELATIONS r ON r.RDB$RELATION_NAME = rf.RDB$RELATION_NAME
WHERE r.RDB$SYSTEM_FLAG = 0
  AND r.RDB$VIEW_BLR IS NULL
  AND COALESCE(rf.RDB$NULL_FLAG, f.RDB$NULL_FLAG, 0) = 1
ORDER BY 1, rf.RDB$FIELD_POSITION;
"""
    out = isql(sql)
    not_null = {}
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith('=') or line.startswith('Database') or line.startswith('RDB$') or line.startswith('TRIM'):
            continue
        parts = line.split()
        if len(parts) >= 2:
            not_null.setdefault(parts[0], set()).add(parts[1])
    return not_null


_SAFE_SQLITE_DEFAULT_RE = re.compile(
    r"^DEFAULT\s+(?:'[^']*'|[-+]?\d+(?:\.\d+)?)$",
    re.IGNORECASE,
)


def parse_safe_default(raw_default):
    """Return normalized SQLite DEFAULT clause if raw_default is a simple literal, else None."""
    if not raw_default:
        return None
    cleaned = ' '.join(raw_default.strip().split())
    if _SAFE_SQLITE_DEFAULT_RE.match(cleaned):
        return cleaned
    return None


def get_column_defaults():
    """Return dict mapping (table, column) -> safe SQLite DEFAULT clause from Firebird metadata."""
    sql = """
SELECT TRIM(rf.RDB$RELATION_NAME) || '|' || TRIM(rf.RDB$FIELD_NAME) || '|' ||
       COALESCE(CAST(COALESCE(rf.RDB$DEFAULT_SOURCE, f.RDB$DEFAULT_SOURCE) AS VARCHAR(100)), '')
FROM RDB$RELATION_FIELDS rf
JOIN RDB$FIELDS f ON f.RDB$FIELD_NAME = rf.RDB$FIELD_SOURCE
JOIN RDB$RELATIONS r ON r.RDB$RELATION_NAME = rf.RDB$RELATION_NAME
WHERE r.RDB$SYSTEM_FLAG = 0
  AND r.RDB$VIEW_BLR IS NULL
  AND COALESCE(rf.RDB$DEFAULT_SOURCE, f.RDB$DEFAULT_SOURCE) IS NOT NULL
ORDER BY 1;
"""
    out = isql(sql)
    defaults = {}
    for line in out.splitlines():
        line = line.strip()
        if '|' not in line or line.startswith(('=', 'Database', 'SQL>', 'CONCAT')):
            continue
        parts = line.split('|', 2)
        if len(parts) == 3:
            table, col, raw_def = parts[0].strip(), parts[1].strip(), parts[2].strip()
            safe = parse_safe_default(raw_def)
            if safe:
                defaults[(table, col)] = safe
    return defaults


def build_create_table_sql(
    table,
    columns,
    pk_cols=None,
    fk_defs=None,
    not_null_cols=None,
    col_defaults=None,
):
    """Build SQLite CREATE TABLE DDL with PK, FK (ON DELETE RESTRICT), NOT NULL, and literal DEFAULTs."""
    pk_cols = list(pk_cols or [])
    fk_defs = list(fk_defs or [])
    not_null_cols = set(not_null_cols or ())
    col_defaults = dict(col_defaults or {})

    col_types = {n: fb_to_sqlite_type(t, s, sc) for n, t, s, sc in columns}
    inline_int_pk = (
        len(pk_cols) == 1
        and pk_cols[0] in col_types
        and col_types[pk_cols[0]] == 'INTEGER'
    )

    defs = []
    for n, t, s, sc in columns:
        col_type = col_types[n]
        parts = [f'"{n}" {col_type}']
        if inline_int_pk and n == pk_cols[0]:
            parts.append('PRIMARY KEY')
        elif n in not_null_cols:
            parts.append('NOT NULL')
        default_clause = parse_safe_default(col_defaults.get(n))
        if default_clause:
            parts.append(default_clause)
        defs.append(' '.join(parts))

    if pk_cols and not inline_int_pk:
        valid_pks = [c for c in pk_cols if c in col_types]
        if valid_pks:
            pk_list = ', '.join(f'"{c}"' for c in valid_pks)
            defs.append(f'PRIMARY KEY ({pk_list})')

    seen_fks = set()
    for col, ref_table, ref_col in fk_defs:
        if col not in col_types:
            continue
        fk_key = (col, ref_table, ref_col)
        if fk_key in seen_fks:
            continue
        seen_fks.add(fk_key)
        defs.append(
            f'FOREIGN KEY ("{col}") REFERENCES "{ref_table}" ("{ref_col}") ON DELETE RESTRICT'
        )

    return f'CREATE TABLE "{table}" ({", ".join(defs)})'


SQLITE_EXTRA_INDEXES = (
    ("WEGE", ("GRDX",)),
    ("BEGEHUNGEN", ("DATUM",)),
    ("SEILSCHAFT", ("PERSON_ID", "VERSUCH", "BEGEHUNG_ID")),
    ("VC", ("WEG_ID", "C")),
    ("VS", ("WEG_ID", "S")),
    ("VA", ("WEG_ID", "A")),
    ("VN", ("WEG_ID", "N")),
)


def build_secondary_index_sqls(
    tables_columns,
    pks_by_table=None,
    fks_by_table=None,
    extra_indexes=SQLITE_EXTRA_INDEXES,
):
    """Build deterministic CREATE INDEX DDL for query-path/covering and FK columns.

    Declarative extra indexes are emitted first (when their table and all columns exist),
    followed by single-column indexes for every migrated foreign key whose column is not
    already covered by a single-column primary key or the leftmost column of an emitted index.
    """
    pks_by_table = pks_by_table or {}
    fks_by_table = fks_by_table or {}
    col_sets = {table: set(cols) for table, cols in tables_columns.items()}

    extra_by_table = {}
    for table, cols in extra_indexes:
        cols_tuple = tuple(cols)
        if not cols_tuple:
            continue
        extra_by_table.setdefault(table, []).append(cols_tuple)

    sqls = []
    for table in sorted(col_sets):
        valid_cols = col_sets[table]
        pk_cols = list(pks_by_table.get(table) or ())
        single_pk_col = pk_cols[0] if len(pk_cols) == 1 else None

        emitted_tuples = set()
        covered_leading_cols = set()
        if single_pk_col:
            covered_leading_cols.add(single_pk_col)

        for cols in extra_by_table.get(table, ()):
            if not all(c in valid_cols for c in cols):
                continue
            if cols in emitted_tuples:
                continue
            emitted_tuples.add(cols)
            covered_leading_cols.add(cols[0])
            idx_name = f"idx_{table}_{'_'.join(cols)}"
            quoted_cols = ', '.join(f'"{c}"' for c in cols)
            sqls.append(f'CREATE INDEX "{idx_name}" ON "{table}" ({quoted_cols})')

        fk_cols = sorted({col for col, _ref_t, _ref_c in fks_by_table.get(table, ())})
        for col in fk_cols:
            if col not in valid_cols or col in covered_leading_cols:
                continue
            cols = (col,)
            emitted_tuples.add(cols)
            covered_leading_cols.add(col)
            idx_name = f"idx_{table}_{col}"
            sqls.append(f'CREATE INDEX "{idx_name}" ON "{table}" ("{col}")')

    return sqls


def create_secondary_indexes(
    con,
    tables_columns,
    pks_by_table=None,
    fks_by_table=None,
    extra_indexes=SQLITE_EXTRA_INDEXES,
):
    """Create secondary indexes and run ANALYZE to populate sqlite_stat1; return executed SQLs."""
    sqls = build_secondary_index_sqls(
        tables_columns,
        pks_by_table=pks_by_table,
        fks_by_table=fks_by_table,
        extra_indexes=extra_indexes,
    )
    for sql in sqls:
        con.execute(sql)
    con.commit()
    con.execute("ANALYZE")
    con.commit()
    return sqls


def verify_sqlite_foreign_keys(con):
    """Enable SQLite FK checking and run PRAGMA foreign_key_check; return list of violations."""
    con.execute("PRAGMA foreign_keys=ON")
    return con.execute("PRAGMA foreign_key_check").fetchall()


def export_table_csv(table):
    """Export all rows of a table as CSV text via isql SET LIST + parsing."""
    # Use SET HEADING OFF + SELECT to get clean output
    sql = f"SET HEADING OFF;\nSELECT * FROM \"{table}\";\n"
    result = subprocess.run(
        [ISQL, FB_DSN, '-user', FB_USER, '-password', FB_PASS, '-q'],
        input=sql.encode('latin-1'),
        capture_output=True,
        timeout=300,
    )
    return result.stdout.decode('latin-1', errors='replace')


def get_row_count(table):
    out = isql(f'SELECT COUNT(*) FROM "{table}";')
    for line in out.splitlines():
        line = line.strip()
        if re.match(r'^\d+$', line):
            return int(line)
    return 0


def build_export_select(columns):
    cast_cols = []
    for name, ftype, sub, scale in columns:
        if ftype == 261:  # BLOB
            cast_expr = f'CAST("{name}" AS VARCHAR(32000))'
        elif ftype in (12, 35):  # DATE, TIMESTAMP
            cast_expr = f'CAST("{name}" AS VARCHAR(30))'
        elif ftype == 13:  # TIME
            cast_expr = f'CAST("{name}" AS VARCHAR(20))'
        else:
            cast_expr = f'CAST("{name}" AS VARCHAR(500))'
        cast_cols.append(f"COALESCE({cast_expr}, '<null>')")
    return ' || ASCII_CHAR(31) || '.join(cast_cols) + ' || ASCII_CHAR(30)'


def export_table_records(table, columns):
    sql = f'SET HEADING OFF;\nSELECT {build_export_select(columns)} FROM "{table}";\n'
    result = subprocess.run(
        [str(RUNTIME['isql']), RUNTIME['fb_dsn'], '-user', RUNTIME['fb_user'], '-password', RUNTIME['fb_pass'], '-q'],
        input=sql.encode('latin-1'),
        capture_output=True,
        timeout=300,
    )
    raw = clean_isql_output(result.stdout.decode('latin-1', errors='replace'))
    for record in raw.split(RECORD_SEPARATOR):
        if not record.strip():
            continue
        yield record.split(FIELD_SEPARATOR)


def migrate(sqlite_db):
    print(f"Getting table list...")
    tables = get_tables()
    print(f"Found {len(tables)} tables\n")

    pks_by_table = get_primary_keys()
    all_fks = get_foreign_keys()
    not_null_by_table = get_not_null_columns()
    defaults_by_col = get_column_defaults()

    table_set = set(tables)
    fks_by_table = {}
    for src_t, src_c, dst_t, dst_c in all_fks:
        if src_t in table_set and dst_t in table_set:
            fks_by_table.setdefault(src_t, []).append((src_c, dst_t, dst_c))

    sqlite_db = Path(sqlite_db)
    sq = sqlite3.connect(sqlite_db)
    sq.execute("PRAGMA journal_mode=WAL")
    sq.execute("PRAGMA foreign_keys=OFF")

    tables_columns = {}

    try:
        for table in tables:
            row_count = get_row_count(table)
            columns = get_columns(table)
            if not columns:
                print(f"  {table}: no columns, skipping")
                continue

            col_names = [n for n, *_ in columns]
            tables_columns[table] = col_names
            table_defaults = {
                col: dflt
                for (tbl, col), dflt in defaults_by_col.items()
                if tbl == table
            }
            create_sql = build_create_table_sql(
                table,
                columns,
                pk_cols=pks_by_table.get(table),
                fk_defs=fks_by_table.get(table),
                not_null_cols=not_null_by_table.get(table),
                col_defaults=table_defaults,
            )

            sq.execute(f'DROP TABLE IF EXISTS "{table}"')
            sq.execute(create_sql)

            if row_count == 0:
                print(f"  {table}: 0 rows")
                sq.commit()
                continue

            rows_inserted = 0
            placeholders = ', '.join('?' * len(col_names))
            quoted_cols = ', '.join(f'"{c}"' for c in col_names)
            insert_sql = f'INSERT INTO "{table}" ({quoted_cols}) VALUES ({placeholders})'

            for parts in export_table_records(table, columns):
                if len(parts) != len(col_names):
                    continue
                row = []
                for val, (_, ftype, sub, scale) in zip(parts, columns):
                    val = val.strip()
                    if val == '<null>':
                        row.append(None)
                    elif ftype in (7, 8, 16) and scale == 0:
                        try:
                            row.append(int(val))
                        except ValueError:
                            row.append(val or None)
                    elif ftype in (7, 8, 16) and scale < 0:
                        try:
                            row.append(float(val))
                        except ValueError:
                            row.append(val or None)
                    elif ftype in (10, 11, 27):
                        try:
                            row.append(float(val))
                        except ValueError:
                            row.append(val or None)
                    elif ftype == 23:
                        row.append(1 if val in ('T', '1', 'true', 'TRUE') else 0 if val in ('F', '0', 'false', 'FALSE') else None)
                    else:
                        row.append(val if val else None)
                sq.execute(insert_sql, row)
                rows_inserted += 1

            sq.commit()
            print(f"  {table}: {rows_inserted}/{row_count} rows")

        violations = verify_sqlite_foreign_keys(sq)
        if violations:
            preview = violations[:10]
            raise RuntimeError(
                f"Post-load SQLite foreign key check failed with {len(violations)} violation(s): {preview}"
            )
        print("Post-load PRAGMA foreign_key_check: OK (0 violations)")

        index_sqls = create_secondary_indexes(
            sq, tables_columns, pks_by_table=pks_by_table, fks_by_table=fks_by_table
        )
        print(f"Created {len(index_sqls)} secondary indexes and ran ANALYZE")

        sq.execute("PRAGMA wal_checkpoint(FULL)")
        sq.execute("PRAGMA journal_mode=DELETE")
    finally:
        sq.close()
    print(f"\nSQLite database written to: {sqlite_db}")
    return tables


def generate_er_diagram(tables, output_path=ER_DIAGRAM_PATH):
    print("\nFetching foreign keys for ER diagram...")
    fks = get_foreign_keys()

    # Only include tables that have FKs or are referenced
    fk_tables = set()
    for t, c, rt, rc in fks:
        fk_tables.add(t)
        fk_tables.add(rt)

    # Exclude import/temp/report tables to keep the diagram readable
    exclude_prefixes = ('IMPORT_', 'TMP_', 'SPELL_', 'DB_', 'MONATSNAMEN')
    core_tables = [t for t in tables
                   if t in fk_tables
                   and not any(t.startswith(p) for p in exclude_prefixes)]

    lines = ['erDiagram']
    for t in sorted(core_tables):
        lines.append('    ' + t + ' {}')

    seen = set()
    for src_t, src_c, dst_t, dst_c in fks:
        if src_t not in set(core_tables) or dst_t not in set(core_tables):
            continue
        key = (src_t, dst_t, src_c)
        if key in seen:
            continue
        seen.add(key)
        lines.append(f'    {dst_t} ||--o{{ {src_t} : "{src_c}"')

    diagram = '\n'.join(lines)

    output_path = Path(output_path)
    with output_path.open('w', encoding='utf-8') as f:
        f.write('```mermaid\n')
        f.write(diagram)
        f.write('\n```\n')

    print(f"ER diagram written to: {output_path}")
    return diagram


def cleanup_sidecars(sqlite_db):
    sqlite_db = Path(sqlite_db)
    for suffix in ('-wal', '-shm'):
        sidecar = Path(str(sqlite_db) + suffix)
        if sidecar.exists():
            sidecar.unlink()


def run_validation(candidate_db, accepted_db):
    result = subprocess.run(
        [
            sys.executable,
            str(VALIDATION_SCRIPT),
            '--target-db',
            str(candidate_db),
            '--accepted-db',
            str(accepted_db),
            '--tbbackup',
            str(RUNTIME['tbbackup']),
            '--fb-host',
            str(RUNTIME['fb_host']),
            '--fb-user',
            str(RUNTIME['fb_user']),
            '--fb-pass',
            str(RUNTIME['fb_pass']),
            '--isql',
            str(RUNTIME['isql']),
        ],
        check=False,
    )
    return result.returncode


def promote_candidate(candidate_db, accepted_db):
    candidate_db = Path(candidate_db)
    accepted_db = Path(accepted_db)
    previous_db = Path(str(accepted_db) + '.previous')

    cleanup_sidecars(candidate_db)
    cleanup_sidecars(accepted_db)

    if previous_db.exists():
        previous_db.unlink()

    if accepted_db.exists():
        accepted_db.replace(previous_db)

    candidate_db.replace(accepted_db)
    print(f"Promoted validated SQLite database to: {accepted_db}")


def get_sqlite_pk_columns(con, table, schema='main'):
    """Return PK column names for a SQLite table; fall back to ['ID'] when present."""
    rows = con.execute(f'PRAGMA {schema}.table_info("{table}")').fetchall()
    pks = [row[1] for row in sorted((r for r in rows if r[5] > 0), key=lambda r: r[5])]
    if pks:
        return pks
    col_names = {row[1] for row in rows}
    return ['ID'] if 'ID' in col_names else []


def has_local_write_conflict(delta):
    """Return True when accepted DB has accepted-only (deleted) or modified rows at risk of loss."""
    return bool(delta.get('deleted') or delta.get('modified'))


def compare_sqlite_delta(candidate_path, accepted_path):
    """Compare candidate SQLite against accepted; return dict with new/deleted/modified/date_anomalies."""
    delta = {
        'new': {},
        'deleted': {},
        'modified': {},
        'date_anomalies': [],
        'skipped_large_tables': [],
    }

    cand_uri = Path(candidate_path).resolve().as_uri() + '?mode=ro'
    acc_uri = Path(accepted_path).resolve().as_uri() + '?mode=ro'
    con = sqlite3.connect(cand_uri, uri=True)
    try:
        con.execute('ATTACH DATABASE ? AS acc', (acc_uri,))

        def _user_tables(schema):
            return {
                row[0]
                for row in con.execute(
                    f"SELECT name FROM {schema}.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                )
            }

        cand_tables = _user_tables('main')
        acc_tables = _user_tables('acc')

        for table in sorted(cand_tables | acc_tables):
            in_cand = table in cand_tables
            in_acc = table in acc_tables

            if not in_cand:
                count = con.execute(f'SELECT COUNT(*) FROM acc."{table}"').fetchone()[0]
                delta['deleted'][table] = {'count': count, 'samples': []}
                continue
            if not in_acc:
                count = con.execute(f'SELECT COUNT(*) FROM main."{table}"').fetchone()[0]
                delta['new'][table] = {'count': count, 'samples': []}
                continue

            cand_cols = [r[1] for r in con.execute(f'PRAGMA main.table_info("{table}")')]
            acc_cols = [r[1] for r in con.execute(f'PRAGMA acc.table_info("{table}")')]
            acc_col_set = set(acc_cols)
            shared_cols = [c for c in cand_cols if c in acc_col_set]

            pks = get_sqlite_pk_columns(con, table, 'main')
            if not pks or not all(p in acc_col_set for p in pks):
                pks = get_sqlite_pk_columns(con, table, 'acc')
                if not pks or not all(p in set(cand_cols) for p in pks):
                    pks = []

            if not pks:
                cand_count = con.execute(f'SELECT COUNT(*) FROM main."{table}"').fetchone()[0]
                acc_count = con.execute(f'SELECT COUNT(*) FROM acc."{table}"').fetchone()[0]
                if cand_count > acc_count:
                    delta['new'][table] = {'count': cand_count - acc_count, 'samples': []}
                elif acc_count > cand_count:
                    delta['deleted'][table] = {'count': acc_count - cand_count, 'samples': []}
                continue

            pk_expr = ', '.join(f'"{p}"' for p in pks)
            single_pk = len(pks) == 1

            cand_pks = {
                row[0] if single_pk else row
                for row in con.execute(f'SELECT {pk_expr} FROM main."{table}"')
            }
            acc_pks = {
                row[0] if single_pk else row
                for row in con.execute(f'SELECT {pk_expr} FROM acc."{table}"')
            }

            try:
                new_pks = sorted(cand_pks - acc_pks)
                del_pks = sorted(acc_pks - cand_pks)
            except TypeError:
                new_pks = list(cand_pks - acc_pks)
                del_pks = list(acc_pks - cand_pks)

            if new_pks:
                delta['new'][table] = {'count': len(new_pks), 'samples': new_pks[:10]}
            if del_pks:
                delta['deleted'][table] = {'count': len(del_pks), 'samples': del_pks[:10]}

            # Full-table SQLite-native row diff across all shared non-PK columns (no row cap)
            pk_set = set(pks)
            non_pk_cols = [c for c in shared_cols if c not in pk_set]
            if not non_pk_cols:
                continue

            join_sql = ' AND '.join(f'c."{p}" = a."{p}"' for p in pks)
            diff_sql = ' OR '.join(f'c."{col}" IS NOT a."{col}"' for col in non_pk_cols)

            mod_count = con.execute(
                f'SELECT COUNT(*) FROM main."{table}" c '
                f'JOIN acc."{table}" a ON {join_sql} '
                f'WHERE ({diff_sql})'
            ).fetchone()[0]

            if mod_count > 0:
                pk_select = ', '.join(f'c."{p}"' for p in pks)
                c_select = ', '.join(f'c."{col}"' for col in non_pk_cols)
                a_select = ', '.join(f'a."{col}"' for col in non_pk_cols)
                sample_rows = con.execute(
                    f'SELECT {pk_select}, {c_select}, {a_select} '
                    f'FROM main."{table}" c '
                    f'JOIN acc."{table}" a ON {join_sql} '
                    f'WHERE ({diff_sql}) '
                    f'ORDER BY {pk_select} '
                    f'LIMIT 10'
                ).fetchall()

                n_pk = len(pks)
                n_cols = len(non_pk_cols)
                samples = []
                for srow in sample_rows:
                    pk_val = srow[0] if single_pk else tuple(srow[:n_pk])
                    c_vals = srow[n_pk:n_pk + n_cols]
                    a_vals = srow[n_pk + n_cols:]
                    diff = {
                        non_pk_cols[i]: (a_vals[i], c_vals[i])
                        for i in range(n_cols)
                        if c_vals[i] != a_vals[i]
                    }
                    samples.append({'pk': pk_val, 'changes': diff})

                delta['modified'][table] = {'count': mod_count, 'samples': samples}

        # Date anomaly detection: new BEGEHUNGEN with DATUM < MAX(accepted DATUM)
        if 'BEGEHUNGEN' in acc_tables and 'BEGEHUNGEN' in cand_tables:
            max_row = con.execute('SELECT MAX(DATUM) FROM acc."BEGEHUNGEN"').fetchone()
            max_datum = max_row[0] if max_row else None
            if max_datum:
                beg_pks = get_sqlite_pk_columns(con, 'BEGEHUNGEN', 'main')
                pk_col = beg_pks[0] if beg_pks else 'ID'
                acc_beg_pks = {
                    row[0] for row in con.execute(f'SELECT "{pk_col}" FROM acc."BEGEHUNGEN"')
                }
                anomalies = []
                for row in con.execute(
                    f'SELECT "{pk_col}", DATUM FROM main."BEGEHUNGEN" WHERE DATUM IS NOT NULL AND DATUM < ?',
                    (max_datum,),
                ):
                    if row[0] not in acc_beg_pks:
                        anomalies.append({'pk': row[0], 'DATUM': row[1], 'accepted_max_datum': max_datum})
                delta['date_anomalies'] = anomalies

    finally:
        con.close()

    return delta


def format_delta_report(delta):
    print('\n=== Migration Delta Report ===\n')

    if delta['new']:
        print('New Records:')
        for table, info in sorted(delta['new'].items()):
            print(f"  {table:<42} +{info['count']}")
    else:
        print('New Records: none')

    print('\n--- Anomalies ---')
    has_anomalies = delta['deleted'] or delta['modified'] or delta['date_anomalies']

    if not has_anomalies:
        print('  None detected.')
    else:
        if delta['deleted']:
            print('\nDeleted Records:')
            for table, info in sorted(delta['deleted'].items()):
                line = f"  {table:<42} -{info['count']}"
                samples = info.get('samples', [])
                if samples:
                    line += f'  (samples: {samples})'
                print(line)

        if delta['modified']:
            print('\nModified Records:')
            for table, info in sorted(delta['modified'].items()):
                count = info['count']
                samples = info.get('samples', [])
                print(f'  {table}: {count} changed row(s)')
                for change in samples[:10]:
                    for col, (old, new) in change['changes'].items():
                        print(f"    Row {change['pk']}: {col}: {old!r} -> {new!r}")

        if delta['date_anomalies']:
            print('\nDate Anomalies (retroactive ascents):')
            for anomaly in delta['date_anomalies'][:10]:
                print(f"  BEGEHUNGEN #{anomaly['pk']}  DATUM={anomaly['DATUM']}  (accepted max: {anomaly['accepted_max_datum']})")

    if delta.get('skipped_large_tables'):
        print(f"\nModified-record check skipped: {', '.join(delta['skipped_large_tables'])}")

    print()


def prompt_delta_acknowledgment(delta=None):
    if delta is not None and has_local_write_conflict(delta):
        del_total = sum(info['count'] for info in delta['deleted'].values())
        mod_total = sum(info['count'] for info in delta['modified'].values())
        print('WARNING: Potential local-write conflict detected in TB6.sqlite!')
        if del_total:
            print(f"  Accepted-only (deleted) records: {del_total} across {len(delta['deleted'])} table(s)")
        if mod_total:
            print(f"  Modified records:                {mod_total} across {len(delta['modified'])} table(s)")
        print('Promoting the candidate will OVERWRITE TB6.sqlite and lose any local writes')
        print('(a backup of the current file will be saved to TB6.sqlite.previous).')
        response = input("Type 'overwrite' to replace TB6.sqlite (anything else stops) [stop]: ").strip()
        return response.lower() == 'overwrite'

    response = input('Promote candidate to TB6.sqlite? [y/N]: ').strip()
    return response in ('y', 'Y')


def main(argv=None):
    args = parse_args(argv)
    runtime = configure_runtime(args)
    apply_runtime(runtime)

    if not preflight_diagnostics(runtime):
        raise SystemExit(2)

    accepted_db = Path(args.accepted_db)
    candidate_db = Path(args.candidate_db)

    try:
        tables = migrate(candidate_db)
    except RuntimeError as exc:
        print(f"\nMigration aborted: {exc}")
        raise SystemExit(1)

    if args.er_diagram:
        diagram = generate_er_diagram(tables, candidate_db.with_name(ER_DIAGRAM_PATH.name))
        print("\n--- ER Diagram (Mermaid) ---")
        print(diagram)

    validation_code = run_validation(candidate_db, accepted_db)
    if validation_code != 0:
        print(f"\nMigration fidelity validation failed. Candidate database kept at: {candidate_db}")
        print(f"Accepted SQLite database remains unchanged at: {accepted_db}")
        raise SystemExit(validation_code)

    if accepted_db.exists():
        print("\nComparing candidate against accepted database...")
        delta = compare_sqlite_delta(candidate_db, accepted_db)
        format_delta_report(delta)
        if not prompt_delta_acknowledgment(delta):
            print(f"Promotion aborted. Candidate retained at: {candidate_db}")
            raise SystemExit(1)

    promote_candidate(candidate_db, accepted_db)


if __name__ == '__main__':
    main()
