"""Accept only a single read-only SELECT over the `sales` view."""
from sqlglot import exp, parse
from sqlglot.errors import SqlglotError
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers

VIEW = "sales"
VIEW_COLUMNS = frozenset(
    {"order_id", "order_date", "customer_id", "product", "category", "region", "quantity", "unit_price", "amount"}
)
# Functions are allowed by name: anything not listed, including every unknown one, is refused.
_FUNCTIONS = (
    exp.Abs, exp.And, exp.Or, exp.Avg, exp.Case, exp.Cast, exp.Ceil, exp.Coalesce, exp.Count,
    exp.CurrentDate, exp.DenseRank, exp.Extract, exp.FirstValue, exp.Floor, exp.If, exp.Lag, exp.LastValue,
    exp.Lead, exp.Lower, exp.Max, exp.Min, exp.Nullif, exp.PercentileCont, exp.Rank, exp.Round, exp.RowNumber,
    exp.Stddev, exp.StddevPop, exp.StddevSamp, exp.Substring, exp.Sum, exp.TimeToStr, exp.TimestampTrunc,
    exp.DateTrunc, exp.Trim, exp.Upper, exp.Length, exp.Ntile, exp.CumeDist, exp.PercentRank,
)


class UnsafeQuery(ValueError):
    pass


def _check_qualified_columns(query: exp.Query) -> None:
    """Postgres reads `row.name` as `name(row)` when there is no such column, which calls any function.

    So `alias.name` must be a column that every source using that alias really has.
    """
    ctes = {cte.alias_or_name: set(cte.this.named_selects) for cte in query.find_all(exp.CTE)}
    sources: dict[str, list[set[str]]] = {}
    for table in query.find_all(exp.Table):
        columns = ctes.get(table.name, VIEW_COLUMNS)
        sources.setdefault(table.alias_or_name, []).append(set(columns))
    for subquery in query.find_all(exp.Subquery):
        if subquery.alias:
            sources.setdefault(subquery.alias, []).append(set(subquery.this.named_selects))

    for column in query.find_all(exp.Column):
        if not column.table or isinstance(column.this, exp.Star):
            continue
        known = set.intersection(*sources.get(column.table, [set()]))
        if column.db or column.name not in known:
            raise UnsafeQuery("The query refers to a column that does not exist")


def check_query(sql: str) -> str:
    try:
        statements = [s for s in parse(sql, read="postgres") if s is not None]
    except SqlglotError as exc:
        raise UnsafeQuery("The query could not be understood") from exc
    if len(statements) != 1 or not isinstance(statements[0], exp.Query):
        raise UnsafeQuery("Only a single SELECT is allowed")
    # Fold unquoted names to lower case, as Postgres will.
    query = normalize_identifiers(statements[0], dialect="postgres")

    if any(query.find_all(exp.DML, exp.DDL, exp.Into, exp.Lock, exp.Command)):
        raise UnsafeQuery("Only reading is allowed")
    if any(with_.args.get("recursive") for with_ in query.find_all(exp.With)):
        raise UnsafeQuery("Recursive queries are not allowed")

    if any(query.find_all(exp.Dot, exp.DPipe)):
        # DPipe joins text, which can be chained until a single value fills the server's memory.
        raise UnsafeQuery("The query uses an operator that is not allowed")
    # "AS t(a)" renames columns, which would make the column check below compare the wrong names.
    if any(alias.columns for alias in query.find_all(exp.TableAlias)):
        raise UnsafeQuery("Renaming columns in an alias is not allowed")
    local_names = {cte.alias_or_name for cte in query.find_all(exp.CTE)}
    # System catalogs are always visible in Postgres, whatever a CTE elsewhere is called.
    names = local_names | {table.name for table in query.find_all(exp.Table)}
    if any(name.lower().startswith("pg_") for name in names):
        raise UnsafeQuery("The query may only read the sales table")
    for table in query.find_all(exp.Table):
        if table.db or table.catalog or table.name not in {VIEW, *local_names}:
            raise UnsafeQuery("The query may only read the sales table")
    for function in query.find_all(exp.Func):
        if not isinstance(function, _FUNCTIONS):
            raise UnsafeQuery("The query uses a function that is not allowed")
    _check_qualified_columns(query)
    return sql.strip().rstrip(";")
