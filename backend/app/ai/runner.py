"""Run a checked query as the read-only database user, limited to one dataset."""
from datetime import date, datetime
from decimal import Decimal

import psycopg
from psycopg import sql as psql

from app.ai.sql_guard import check_query
from app.core.config import get_settings

ROW_LIMIT = 200
COLUMN_LIMIT = 50


class QueryFailed(RuntimeError):
    pass


def _cell(value: object) -> str:
    if value is None:
        return "-"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, (Decimal, float)):
        return f"{value:,.2f}"
    if isinstance(value, datetime):
        value = value.date()
    return value.isoformat() if isinstance(value, date) else str(value)[:500]


def run_query(dataset_id: int, sql: str) -> tuple[list[str], list[list[str]], bool]:
    """Return column names, formatted rows and whether rows were left out."""
    query = check_query(sql)
    url = get_settings().ai_database_url.replace("+psycopg", "")
    try:
        with psycopg.connect(url, connect_timeout=5) as connection:
            connection.execute(psql.SQL("SET app.dataset_id = {}").format(psql.Literal(str(dataset_id))))
            # A server-side cursor fetches only what is shown, and accepts a single statement.
            with connection.cursor(name="assistant") as cursor:
                cursor.execute(query)
                columns = [column.name for column in cursor.description]
                if len(columns) > COLUMN_LIMIT:
                    raise QueryFailed(f"The result has more than {COLUMN_LIMIT} columns. Ask a narrower question")
                rows = cursor.fetchmany(ROW_LIMIT + 1)
    except psycopg.errors.QueryCanceled as exc:
        raise QueryFailed("That query took too long. Ask a narrower question") from exc
    except psycopg.Error as exc:
        raise QueryFailed("The query could not be run. Try rephrasing the question") from exc
    return columns, [[_cell(v) for v in row] for row in rows[:ROW_LIMIT]], len(rows) > ROW_LIMIT
