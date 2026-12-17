"""Accept only a single read-only SELECT over the `sales` view."""
from sqlglot import exp, parse
from sqlglot.errors import SqlglotError

VIEW = "sales"
# Functions are allowed by name: anything not listed, including every unknown one, is refused.
_FUNCTIONS = (
    exp.Abs, exp.And, exp.Or, exp.Avg, exp.Case, exp.Cast, exp.Ceil, exp.Coalesce, exp.Concat, exp.Count,
    exp.CurrentDate, exp.DenseRank, exp.Extract, exp.FirstValue, exp.Floor, exp.If, exp.Lag, exp.LastValue,
    exp.Lead, exp.Lower, exp.Max, exp.Min, exp.Nullif, exp.PercentileCont, exp.Rank, exp.Round, exp.RowNumber,
    exp.Stddev, exp.StddevPop, exp.StddevSamp, exp.Substring, exp.Sum, exp.TimeToStr, exp.TimestampTrunc,
    exp.DateTrunc, exp.Trim, exp.Upper, exp.Length, exp.Ntile, exp.CumeDist, exp.PercentRank,
)


class UnsafeQuery(ValueError):
    pass


def check_query(sql: str) -> str:
    try:
        statements = [s for s in parse(sql, read="postgres") if s is not None]
    except SqlglotError as exc:
        raise UnsafeQuery("The query could not be understood") from exc
    if len(statements) != 1 or not isinstance(statements[0], exp.Query):
        raise UnsafeQuery("Only a single SELECT is allowed")
    query = statements[0]

    if any(query.find_all(exp.DML, exp.DDL, exp.Into, exp.Lock, exp.Command)):
        raise UnsafeQuery("Only reading is allowed")
    if any(with_.args.get("recursive") for with_ in query.find_all(exp.With)):
        raise UnsafeQuery("Recursive queries are not allowed")

    local_names = {cte.alias_or_name for cte in query.find_all(exp.CTE)}
    for table in query.find_all(exp.Table):
        if table.db or table.catalog or table.name not in {VIEW, *local_names}:
            raise UnsafeQuery("The query may only read the sales table")
    for function in query.find_all(exp.Func):
        if not isinstance(function, _FUNCTIONS):
            raise UnsafeQuery("The query uses a function that is not allowed")
    return sql.strip().rstrip(";")
