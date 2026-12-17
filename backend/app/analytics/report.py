"""The shape every analysis returns, so one screen and one export can show any of them."""


class AnalysisError(ValueError):
    """The data cannot support this analysis. The message is shown to the user."""


def money(value: float) -> str:
    return f"{value:,.2f}"


def table(title: str, columns: list[str], rows: list[list[str]]) -> dict:
    return {"title": title, "columns": columns, "rows": rows}


def report(summary: list[str], charts: list[dict], tables: list[dict]) -> dict:
    return {"summary": summary, "charts": charts, "tables": tables}
