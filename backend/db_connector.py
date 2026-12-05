from pathlib import Path
from typing import List, Dict, Optional, Any, Iterable

import config


SUPPORTED_DB_TYPES = ['mssql', 'mysql', 'postgresql', 'sqlite']

# ── Type maps ──────────────────────────────────────────────────────────────────

MSSQL_TYPE_MAP = {
    'int': 'integer', 'bigint': 'integer', 'smallint': 'integer', 'tinyint': 'integer',
    'float': 'float', 'real': 'float', 'decimal': 'float', 'numeric': 'float',
    'money': 'float', 'smallmoney': 'float',
    'varchar': 'string', 'nvarchar': 'string', 'char': 'string', 'nchar': 'string',
    'text': 'string', 'ntext': 'string', 'xml': 'string',
    'bit': 'boolean',
    'datetime': 'string', 'datetime2': 'string', 'date': 'string', 'time': 'string',
    'datetimeoffset': 'string', 'smalldatetime': 'string',
    'uniqueidentifier': 'string',
    'binary': 'string', 'varbinary': 'string', 'image': 'string',
}

MYSQL_TYPE_MAP = {
    'tinyint': 'integer', 'smallint': 'integer', 'mediumint': 'integer',
    'int': 'integer', 'integer': 'integer', 'bigint': 'integer',
    'float': 'float', 'double': 'float', 'decimal': 'float', 'numeric': 'float', 'real': 'float',
    'char': 'string', 'varchar': 'string', 'tinytext': 'string', 'text': 'string',
    'mediumtext': 'string', 'longtext': 'string', 'enum': 'string', 'set': 'string',
    'json': 'string',
    'bool': 'boolean', 'boolean': 'boolean',
    'date': 'string', 'datetime': 'string', 'timestamp': 'string', 'time': 'string', 'year': 'string',
    'binary': 'string', 'varbinary': 'string', 'tinyblob': 'string', 'blob': 'string',
    'mediumblob': 'string', 'longblob': 'string',
}

POSTGRESQL_TYPE_MAP = {
    'smallint': 'integer', 'integer': 'integer', 'bigint': 'integer',
    'int': 'integer', 'int2': 'integer', 'int4': 'integer', 'int8': 'integer',
    'serial': 'integer', 'bigserial': 'integer', 'smallserial': 'integer',
    'real': 'float', 'double precision': 'float', 'float4': 'float', 'float8': 'float',
    'numeric': 'float', 'decimal': 'float', 'money': 'float',
    'character varying': 'string', 'varchar': 'string', 'character': 'string',
    'char': 'string', 'text': 'string', 'name': 'string', 'uuid': 'string',
    'json': 'string', 'jsonb': 'string', 'xml': 'string',
    'boolean': 'boolean', 'bool': 'boolean',
    'date': 'string', 'timestamp': 'string', 'timestamp without time zone': 'string',
    'timestamp with time zone': 'string', 'timestamptz': 'string',
    'time': 'string', 'time without time zone': 'string', 'time with time zone': 'string',
    'interval': 'string', 'bytea': 'string',
}

SQLITE_TYPE_MAP = {
    'integer': 'integer', 'int': 'integer', 'tinyint': 'integer', 'smallint': 'integer',
    'mediumint': 'integer', 'bigint': 'integer', 'int2': 'integer', 'int8': 'integer',
    'real': 'float', 'double': 'float', 'double precision': 'float', 'float': 'float',
    'numeric': 'float', 'decimal': 'float',
    'character': 'string', 'varchar': 'string', 'varying character': 'string',
    'nchar': 'string', 'native character': 'string', 'nvarchar': 'string',
    'text': 'string', 'clob': 'string',
    'boolean': 'boolean', 'bool': 'boolean',
    'date': 'string', 'datetime': 'string',
    'blob': 'string',
}

TYPE_MAPS = {
    'mssql': MSSQL_TYPE_MAP,
    'mysql': MYSQL_TYPE_MAP,
    'postgresql': POSTGRESQL_TYPE_MAP,
    'sqlite': SQLITE_TYPE_MAP,
}


def map_sql_type(sql_type: str, db_type: str = 'mssql') -> str:
    type_map = TYPE_MAPS.get(db_type, MSSQL_TYPE_MAP)
    return type_map.get(sql_type.lower(), 'string')


# ── Connection factories ───────────────────────────────────────────────────────

def _odbc_value(value: Optional[str]) -> str:
    """含有 ODBC 分隔字元的值要用 {} 包起來，避免注入額外的連線屬性。"""
    text = "" if value is None else str(value)
    if any(ch in text for ch in ";{}=") or text != text.strip():
        return "{" + text.replace("}", "}}") + "}"
    return text


def _connect_mssql(server: str, port: Optional[int], database: str,
                   username: Optional[str], password: Optional[str],
                   auth_type: str = "sql"):
    try:
        import pyodbc
    except ImportError:
        raise ImportError("pyodbc 未安裝，請執行：pip install pyodbc")

    drivers = [
        "ODBC Driver 18 for SQL Server",
        "ODBC Driver 17 for SQL Server",
        "ODBC Driver 13 for SQL Server",
        "SQL Server",
    ]
    server_str = _odbc_value(f"{server},{port}" if port else server)
    database_str = _odbc_value(database)
    last_error = None

    try:
        available = set(pyodbc.drivers())
        installed = [d for d in drivers if d in available]
    except Exception:
        installed = []
    # 能查到已安裝的驅動時只試一個，避免主機無法連線時重複等待 4 次逾時
    candidates = installed[:1] or drivers

    for driver in candidates:
        try:
            if auth_type == "windows":
                conn_str = (
                    f"DRIVER={{{driver}}};SERVER={server_str};DATABASE={database_str};"
                    "Trusted_Connection=yes;TrustServerCertificate=yes;"
                )
            else:
                conn_str = (
                    f"DRIVER={{{driver}}};SERVER={server_str};DATABASE={database_str};"
                    f"UID={_odbc_value(username)};PWD={_odbc_value(password)};TrustServerCertificate=yes;"
                )
            return pyodbc.connect(conn_str, timeout=10)
        except pyodbc.Error as e:
            last_error = e
            continue

    raise Exception(f"無法連線到 MS SQL Server: {last_error}")


def _connect_mysql(server: str, port: Optional[int], database: str,
                   username: Optional[str], password: Optional[str]):
    try:
        import pymysql
    except ImportError:
        raise ImportError("pymysql 未安裝，請執行：pip install pymysql")

    return pymysql.connect(
        host=server,
        port=port or 3306,
        database=database,
        user=username or '',
        password=password or '',
        connect_timeout=10,
        charset='utf8mb4',
    )


def _connect_postgresql(server: str, port: Optional[int], database: str,
                        username: Optional[str], password: Optional[str]):
    try:
        import psycopg2
    except ImportError:
        raise ImportError("psycopg2 未安裝，請執行：pip install psycopg2-binary")

    return psycopg2.connect(
        host=server,
        port=port or 5432,
        dbname=database,
        user=username or '',
        password=password or '',
        connect_timeout=10,
    )


def _resolve_sqlite_path(database: str) -> Path:
    """驗證使用者指定的路徑：必須是既有的本機 SQLite 檔案。"""
    if database.startswith(("\\\\", "//")):
        raise ValueError("不支援網路路徑 (UNC)")
    path = Path(database).resolve()
    if config.SQLITE_ROOT and not path.is_relative_to(Path(config.SQLITE_ROOT).resolve()):
        raise ValueError("SQLite 檔案不在允許的目錄內")
    if not path.is_file():
        raise ValueError("找不到 SQLite 資料庫檔案")
    with open(path, "rb") as handle:
        header = handle.read(16)
    if header and header != b"SQLite format 3\x00":
        raise ValueError("不是有效的 SQLite 資料庫檔案")
    return path


def _connect_sqlite(database: str):
    import sqlite3
    if database == ":memory:":
        return sqlite3.connect(database)
    # 唯讀開啟：匯入結構不需要寫入，也不會因打錯路徑而建立新檔
    return sqlite3.connect(_resolve_sqlite_path(database).as_uri() + "?mode=ro", uri=True)


def get_connection(db_type: str, server: str, port: Optional[int], database: str,
                   username: Optional[str], password: Optional[str],
                   auth_type: str = "sql"):
    if db_type == 'mssql':
        return _connect_mssql(server, port, database, username, password, auth_type)
    elif db_type == 'mysql':
        return _connect_mysql(server, port, database, username, password)
    elif db_type == 'postgresql':
        return _connect_postgresql(server, port, database, username, password)
    elif db_type == 'sqlite':
        return _connect_sqlite(database)
    else:
        raise ValueError(f"不支援的資料庫類型: {db_type}，支援類型: {', '.join(SUPPORTED_DB_TYPES)}")


# ── get_tables ─────────────────────────────────────────────────────────────────

def _get_tables_mssql(conn) -> List[Dict[str, str]]:
    cursor = conn.cursor()
    cursor.execute("""
        SELECT TABLE_SCHEMA, TABLE_NAME,
               TABLE_SCHEMA + '.' + TABLE_NAME AS full_name
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_TYPE = 'BASE TABLE'
        ORDER BY TABLE_SCHEMA, TABLE_NAME
    """)
    return [
        {"schema": row[0], "table_name": row[1], "full_name": row[2]}
        for row in cursor.fetchall()
    ]


def _get_tables_mysql(conn) -> List[Dict[str, str]]:
    cursor = conn.cursor()
    cursor.execute("""
        SELECT TABLE_SCHEMA, TABLE_NAME, TABLE_NAME
        FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = DATABASE() AND TABLE_TYPE = 'BASE TABLE'
        ORDER BY TABLE_NAME
    """)
    return [
        {"schema": row[0], "table_name": row[1], "full_name": row[2]}
        for row in cursor.fetchall()
    ]


def _get_tables_postgresql(conn) -> List[Dict[str, str]]:
    cursor = conn.cursor()
    cursor.execute("""
        SELECT schemaname, tablename,
               schemaname || '.' || tablename AS full_name
        FROM pg_tables
        WHERE schemaname NOT IN ('pg_catalog', 'information_schema')
        ORDER BY schemaname, tablename
    """)
    return [
        {"schema": row[0], "table_name": row[1], "full_name": row[2]}
        for row in cursor.fetchall()
    ]


def _get_tables_sqlite(conn) -> List[Dict[str, str]]:
    cursor = conn.cursor()
    cursor.execute("""
        SELECT name FROM sqlite_master
        WHERE type='table' AND name NOT LIKE 'sqlite_%'
        ORDER BY name
    """)
    return [
        {"schema": "main", "table_name": row[0], "full_name": row[0]}
        for row in cursor.fetchall()
    ]


def get_tables(conn, db_type: str = 'mssql') -> List[Dict[str, str]]:
    if db_type == 'mssql':
        return _get_tables_mssql(conn)
    elif db_type == 'mysql':
        return _get_tables_mysql(conn)
    elif db_type == 'postgresql':
        return _get_tables_postgresql(conn)
    elif db_type == 'sqlite':
        return _get_tables_sqlite(conn)
    else:
        raise ValueError(f"不支援的資料庫類型: {db_type}")


# ── get_columns ────────────────────────────────────────────────────────────────

def _get_columns_mssql(conn, full_table_name: str) -> List[Dict[str, Any]]:
    if '.' in full_table_name:
        schema, tbl = full_table_name.split('.', 1)
    else:
        schema, tbl = 'dbo', full_table_name

    cursor = conn.cursor()
    cursor.execute("""
        SELECT
            c.COLUMN_NAME,
            c.DATA_TYPE,
            c.IS_NULLABLE,
            c.CHARACTER_MAXIMUM_LENGTH,
            CASE WHEN pk.COLUMN_NAME IS NOT NULL THEN 1 ELSE 0 END AS IS_PRIMARY_KEY
        FROM INFORMATION_SCHEMA.COLUMNS c
        LEFT JOIN (
            SELECT ku.COLUMN_NAME
            FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc
            JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE ku
                ON tc.CONSTRAINT_NAME = ku.CONSTRAINT_NAME
                AND tc.TABLE_SCHEMA = ku.TABLE_SCHEMA
                AND tc.TABLE_NAME = ku.TABLE_NAME
            WHERE tc.TABLE_SCHEMA = ? AND tc.TABLE_NAME = ?
              AND tc.CONSTRAINT_TYPE = 'PRIMARY KEY'
        ) pk ON c.COLUMN_NAME = pk.COLUMN_NAME
        WHERE c.TABLE_SCHEMA = ? AND c.TABLE_NAME = ?
        ORDER BY c.ORDINAL_POSITION
    """, schema, tbl, schema, tbl)

    return [
        {
            "name": row[0],
            "sql_type": row[1],
            "service_type": map_sql_type(row[1], 'mssql'),
            "is_nullable": row[2] == "YES",
            "max_length": row[3],
            "is_primary_key": bool(row[4]),
        }
        for row in cursor.fetchall()
    ]


def _get_columns_mysql(conn, table_name: str) -> List[Dict[str, Any]]:
    cursor = conn.cursor()
    cursor.execute("""
        SELECT
            c.COLUMN_NAME,
            c.DATA_TYPE,
            c.IS_NULLABLE,
            c.CHARACTER_MAXIMUM_LENGTH,
            IF(c.COLUMN_KEY = 'PRI', 1, 0) AS IS_PRIMARY_KEY
        FROM information_schema.COLUMNS c
        WHERE c.TABLE_SCHEMA = DATABASE() AND c.TABLE_NAME = %s
        ORDER BY c.ORDINAL_POSITION
    """, (table_name,))

    return [
        {
            "name": row[0],
            "sql_type": row[1],
            "service_type": map_sql_type(row[1], 'mysql'),
            "is_nullable": row[2] == "YES",
            "max_length": row[3],
            "is_primary_key": bool(row[4]),
        }
        for row in cursor.fetchall()
    ]


def _get_columns_postgresql(conn, full_table_name: str) -> List[Dict[str, Any]]:
    if '.' in full_table_name:
        schema, tbl = full_table_name.split('.', 1)
    else:
        schema, tbl = 'public', full_table_name

    cursor = conn.cursor()
    cursor.execute("""
        SELECT
            c.column_name,
            c.data_type,
            c.is_nullable,
            c.character_maximum_length,
            CASE WHEN kcu.column_name IS NOT NULL THEN true ELSE false END AS is_primary_key
        FROM information_schema.columns c
        LEFT JOIN (
            SELECT kcu.column_name
            FROM information_schema.table_constraints tc
            JOIN information_schema.key_column_usage kcu
                ON tc.constraint_name = kcu.constraint_name
                AND tc.table_schema = kcu.table_schema
                AND tc.table_name = kcu.table_name
            WHERE tc.table_schema = %s AND tc.table_name = %s
              AND tc.constraint_type = 'PRIMARY KEY'
        ) kcu ON c.column_name = kcu.column_name
        WHERE c.table_schema = %s AND c.table_name = %s
        ORDER BY c.ordinal_position
    """, (schema, tbl, schema, tbl))

    return [
        {
            "name": row[0],
            "sql_type": row[1],
            "service_type": map_sql_type(row[1], 'postgresql'),
            "is_nullable": row[2] == "YES",
            "max_length": row[3],
            "is_primary_key": bool(row[4]),
        }
        for row in cursor.fetchall()
    ]


def _sqlite_column(row) -> Dict[str, Any]:
    # row: cid, name, type, notnull, dflt_value, pk
    sql_type = (row[2].split('(')[0].strip().lower()) if row[2] else 'text'
    return {
        "name": row[1],
        "sql_type": sql_type,
        "service_type": map_sql_type(sql_type, 'sqlite'),
        "is_nullable": not bool(row[3]),
        "max_length": None,
        "is_primary_key": bool(row[5]),
    }


def _get_columns_sqlite(conn, table_name: str) -> List[Dict[str, Any]]:
    cursor = conn.cursor()
    cursor.execute(
        'SELECT cid, name, type, "notnull", dflt_value, pk FROM pragma_table_info(?)', (table_name,)
    )
    return [_sqlite_column(row) for row in cursor.fetchall()]


def get_columns(conn, full_table_name: str, db_type: str = 'mssql') -> List[Dict[str, Any]]:
    if db_type == 'mssql':
        return _get_columns_mssql(conn, full_table_name)
    elif db_type == 'mysql':
        return _get_columns_mysql(conn, full_table_name)
    elif db_type == 'postgresql':
        return _get_columns_postgresql(conn, full_table_name)
    elif db_type == 'sqlite':
        return _get_columns_sqlite(conn, full_table_name)
    else:
        raise ValueError(f"不支援的資料庫類型: {db_type}")


# ── get_columns_bulk ───────────────────────────────────────────────────────────
# 一次查詢取回多張資料表，資料庫往返次數由 O(資料表數) 降為 O(資料表數 / BATCH_SIZE)

BATCH_SIZE = 400  # MSSQL 單一查詢最多 2100 個參數


def _batches(items: List[str]) -> Iterable[List[str]]:
    for start in range(0, len(items), BATCH_SIZE):
        yield items[start:start + BATCH_SIZE]


def _split_name(full_name: str, default_schema: str):
    if '.' in full_name:
        return tuple(full_name.split('.', 1))
    return default_schema, full_name


def _info_column(row, db_type: str) -> Dict[str, Any]:
    # row: name, data_type, is_nullable, max_length, is_primary_key
    return {
        "name": row[0],
        "sql_type": row[1],
        "service_type": map_sql_type(row[1], db_type),
        "is_nullable": row[2] == "YES",
        "max_length": row[3],
        "is_primary_key": bool(row[4]),
    }


def _bulk_sqlite(cursor, names: List[str], result: Dict[str, list]) -> None:
    marks = ",".join("?" * len(names))
    cursor.execute(
        'SELECT m.name, p.cid, p.name, p.type, p."notnull", p.dflt_value, p.pk '
        'FROM sqlite_master AS m JOIN pragma_table_info(m.name) AS p '
        f"WHERE m.type = 'table' AND m.name IN ({marks}) "  # nosec B608 - 只插入 ? 佔位符
        'ORDER BY m.name, p.cid',
        names,
    )
    for row in cursor.fetchall():
        result[row[0]].append(_sqlite_column(row[1:]))


def _bulk_mysql(cursor, names: List[str], result: Dict[str, list]) -> None:
    marks = ",".join(["%s"] * len(names))
    cursor.execute(
        "SELECT TABLE_NAME, COLUMN_NAME, DATA_TYPE, IS_NULLABLE, CHARACTER_MAXIMUM_LENGTH, "
        "IF(COLUMN_KEY = 'PRI', 1, 0) FROM information_schema.COLUMNS "
        f"WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME IN ({marks}) "  # nosec B608 - 只插入佔位符
        "ORDER BY TABLE_NAME, ORDINAL_POSITION",
        names,
    )
    for row in cursor.fetchall():
        if row[0] in result:
            result[row[0]].append(_info_column(row[1:], 'mysql'))


def _bulk_information_schema(cursor, names: List[str], result: Dict[str, list], db_type: str) -> None:
    """MSSQL 與 PostgreSQL 共用的 INFORMATION_SCHEMA 查詢。"""
    mark = "?" if db_type == 'mssql' else "%s"
    default_schema = 'dbo' if db_type == 'mssql' else 'public'
    requested = {_split_name(name, default_schema): name for name in names}
    pair_params = [part for pair in requested for part in pair]

    def condition(alias: str) -> str:
        one = f"({alias}.TABLE_SCHEMA = {mark} AND {alias}.TABLE_NAME = {mark})"
        return "(" + " OR ".join([one] * len(requested)) + ")"

    query = f"""
        SELECT c.TABLE_SCHEMA, c.TABLE_NAME, c.COLUMN_NAME, c.DATA_TYPE, c.IS_NULLABLE,
               c.CHARACTER_MAXIMUM_LENGTH,
               CASE WHEN pk.COLUMN_NAME IS NOT NULL THEN 1 ELSE 0 END
        FROM INFORMATION_SCHEMA.COLUMNS c
        LEFT JOIN (
            SELECT ku.TABLE_SCHEMA, ku.TABLE_NAME, ku.COLUMN_NAME
            FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc
            JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE ku
                ON tc.CONSTRAINT_NAME = ku.CONSTRAINT_NAME
                AND tc.TABLE_SCHEMA = ku.TABLE_SCHEMA
                AND tc.TABLE_NAME = ku.TABLE_NAME
            WHERE tc.CONSTRAINT_TYPE = 'PRIMARY KEY' AND {condition('tc')}
        ) pk ON c.TABLE_SCHEMA = pk.TABLE_SCHEMA AND c.TABLE_NAME = pk.TABLE_NAME
            AND c.COLUMN_NAME = pk.COLUMN_NAME
        WHERE {condition('c')}
        ORDER BY c.TABLE_SCHEMA, c.TABLE_NAME, c.ORDINAL_POSITION
    """  # nosec B608 - 只插入固定條件樣板
    params = pair_params + pair_params
    if db_type == 'mssql':
        cursor.execute(query, *params)
    else:
        cursor.execute(query, tuple(params))

    # MSSQL 預設不分大小寫，回傳的名稱大小寫可能與要求的不同
    folded = {(s.lower(), t.lower()): name for (s, t), name in requested.items()}
    for row in cursor.fetchall():
        name = requested.get((row[0], row[1])) or folded.get((row[0].lower(), row[1].lower()))
        if name is not None:
            result[name].append(_info_column(row[2:], db_type))


def get_columns_bulk(conn, table_names: List[str], db_type: str = 'mssql') -> Dict[str, List[Dict[str, Any]]]:
    """回傳 {資料表: 欄位清單}，順序與輸入相同；查無資料表時為空清單。"""
    if db_type not in SUPPORTED_DB_TYPES:
        raise ValueError(f"不支援的資料庫類型: {db_type}")
    result: Dict[str, List[Dict[str, Any]]] = {name: [] for name in table_names}
    cursor = conn.cursor()
    for names in _batches(list(result)):
        if db_type == 'sqlite':
            _bulk_sqlite(cursor, names, result)
        elif db_type == 'mysql':
            _bulk_mysql(cursor, names, result)
        else:
            _bulk_information_schema(cursor, names, result, db_type)
    return result
