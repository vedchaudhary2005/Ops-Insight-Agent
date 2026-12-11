import sqlite3
from pathlib import Path
from typing import Any

from app.config import CHINOOK_DB_PATH, SQL_TIMEOUT_SECONDS

ALLOWED_SQLITE_ACTIONS = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
}


def _readonly_authorizer(
    action_code: int,
    arg1: str | None,
    arg2: str | None,
    db_name: str | None,
    trigger_name: str | None,
) -> int:
    if action_code in ALLOWED_SQLITE_ACTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def get_readonly_connection(db_path: Path = CHINOOK_DB_PATH) -> sqlite3.Connection:
    """Opens a SQLite connection strictly in URI read-only mode with a C-level authorizer."""
    if not db_path.exists():
        raise FileNotFoundError(f"Chinook database not found at {db_path}")

    uri = f"{db_path.resolve().as_uri()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=SQL_TIMEOUT_SECONDS)
    conn.row_factory = sqlite3.Row
    conn.set_authorizer(_readonly_authorizer)
    return conn


def execute_readonly_query(
    normalized_sql: str, db_path: Path = CHINOOK_DB_PATH
) -> dict[str, Any]:
    """Executes an already-validated SELECT SQL query and returns columns and row dicts."""
    conn = get_readonly_connection(db_path=db_path)
    try:
        cursor = conn.cursor()
        cursor.execute(normalized_sql)
        rows_raw = cursor.fetchall()
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        rows = [dict(row) for row in rows_raw]
        return {
            "columns": columns,
            "rows": rows,
            "row_count": len(rows),
        }
    finally:
        conn.close()