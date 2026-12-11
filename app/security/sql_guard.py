import sqlglot
from sqlglot import exp

from app.config import SQL_MAX_ROWS


class SQLValidationError(ValueError):
    """Raised when a SQL query violates read-only or single-statement invariants."""


FORBIDDEN_EXPRESSIONS = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Create,
    exp.Alter,
    exp.Command,
    exp.Transaction,
    exp.Commit,
    exp.Rollback,
    exp.Pragma,
    exp.Attach,
    exp.Detach,
    exp.Set,
    exp.Merge,
)


def validate_and_normalize_sql(sql: str, max_rows: int = SQL_MAX_ROWS) -> str:
    """
    Validates that `sql` is a single read-only SELECT statement using SQLite AST parsing,
    and enforces a maximum LIMIT clause.
    """
    if not sql or not sql.strip():
        raise SQLValidationError("SQL query cannot be empty.")

    try:
        statements = sqlglot.parse(sql, read="sqlite")
    except sqlglot.errors.ParseError as exc:
        raise SQLValidationError(f"Invalid SQL syntax: {exc}") from exc

    non_empty = [stmt for stmt in statements if stmt is not None]
    if len(non_empty) != 1:
        raise SQLValidationError("Exactly one SQL statement is allowed per query.")

    stmt = non_empty[0]

    if not isinstance(stmt, exp.Select):
        raise SQLValidationError(
            f"Only SELECT queries are allowed; got {type(stmt).__name__}."
        )

    for node in stmt.walk():
        if isinstance(node, FORBIDDEN_EXPRESSIONS):
            raise SQLValidationError(
                f"Forbidden SQL operation detected: {type(node).__name__}."
            )

    # Enforce row limit if query does not already specify one
    if stmt.args.get("limit") is None:
        stmt = stmt.limit(max_rows)

    return stmt.sql(dialect="sqlite")