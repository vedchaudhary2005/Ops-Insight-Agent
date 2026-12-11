import pytest


@pytest.mark.skip(reason="Pending app.tools.sql_tool implementation")
def test_valid_select_query_returns_rows():
    """Valid SELECT query returns structured rows and column names."""
    raise NotImplementedError


@pytest.mark.skip(reason="Pending app.tools.sql_tool implementation")
def test_auto_limit_enforced_when_missing():
    """Queries without LIMIT automatically get capped at max row limit."""
    raise NotImplementedError


@pytest.mark.skip(reason="Pending app.tools.sql_tool implementation")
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
    raise NotImplementedError


@pytest.mark.skip(reason="Pending app.tools.sql_tool implementation")
def test_column_named_created_or_updated_not_falsely_blocked():
    """Valid SELECT with words like 'update' inside string/alias is not falsely blocked."""
    raise NotImplementedError


@pytest.mark.skip(reason="Pending app.tools.sql_tool implementation")
def test_sqlite_ro_uri_enforces_db_level_readonly():
    """Even if AST check were bypassed, SQLite mode=ro connection raises OperationalError on write."""
    raise NotImplementedError