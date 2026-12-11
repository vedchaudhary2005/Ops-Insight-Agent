import sqlite3
import pytest

from app.database.db import get_readonly_connection
from app.tools.sql_tool import read_only_sql


def test_valid_select_query_returns_rows():
    """Valid SELECT query returns structured rows and exact Chinook total revenue."""
    res = read_only_sql("SELECT ROUND(SUM(Total), 2) AS total_revenue FROM Invoice")
    assert res["status"] == "success"
    assert res["row_count"] == 1
    assert res["rows"][0]["total_revenue"] == 2328.6


def test_auto_limit_enforced_when_missing():
    """Queries without LIMIT automatically get capped at max row limit (100)."""
    res = read_only_sql("SELECT TrackId, Name FROM Track")
    assert res["status"] == "success"
    assert res["row_count"] == 100
    assert "LIMIT 100" in res["executed_sql"].upper()


@pytest.mark.parametrize(
    "malicious_sql",
    [
        "DELETE FROM Invoice WHERE InvoiceId = 1",
        "UPDATE Track SET UnitPrice = 0.0",
        "DROP TABLE Customer",
        "INSERT INTO Genre (Name) VALUES ('Hacked')",
        "PRAGMA writable_schema = ON",
        "ATTACH DATABASE 'evil.db' AS evil",
        "SELECT * FROM Artist; DROP TABLE Artist;",
    ],
)
def test_write_and_ddl_queries_blocked(malicious_sql):
    """AST parser and SQLite authorizer reject all non-SELECT or stacked queries."""
    res = read_only_sql(malicious_sql)
    assert res["status"] == "blocked"
    assert "Security guardrail blocked query" in res["error"]


def test_column_named_created_or_updated_not_falsely_blocked():
    """Valid SELECT with words like 'update' or 'delete' inside aliases/strings is not falsely blocked."""
    res = read_only_sql(
        "SELECT FirstName AS updated_name, LastName AS deleted_flag FROM Customer LIMIT 2"
    )
    assert res["status"] == "success"
    assert res["row_count"] == 2


def test_sqlite_ro_uri_enforces_db_level_readonly():
    """Even if AST check were bypassed, SQLite mode=ro + authorizer raises DatabaseError on write."""
    conn = get_readonly_connection()
    try:
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute("DELETE FROM Genre WHERE GenreId = 1")
    finally:
        conn.close()