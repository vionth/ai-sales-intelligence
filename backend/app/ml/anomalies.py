"""Days and single sales far from what is usual, measured with medians so outliers do not hide."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go

from app.analytics.charts import SECOND_COLOR, line_trace, make_chart, safe_labels
from app.analytics.report import AnalysisError, money, report, table

MIN_DAYS = 28
THRESHOLD = 3.5
ROW_THRESHOLD = 5.0
MIN_ROWS_PER_PRODUCT = 20


def _day(value) -> str:
    return f"{value.day} {value:%b %Y}"


def _scores(residuals: pd.Series) -> pd.Series:
    """Robust z-scores. Flat data has no spread, so nothing in it is unusual."""
    scale = 1.4826 * residuals.abs().median()
    if scale == 0:
        scale = 1.2533 * residuals.abs().mean()
    return residuals / scale if scale > 0 else residuals * 0.0


def _unusual_days(rows: pd.DataFrame) -> pd.DataFrame:
    totals = rows.groupby(pd.to_datetime(rows["order_date"]))["amount"].sum()
    totals = totals.reindex(pd.date_range(totals.index.min(), totals.index.max()), fill_value=0.0)
    if len(totals) < MIN_DAYS:
        raise AnalysisError(f"Finding unusual days needs at least {MIN_DAYS} days of sales")
    overall = totals.median()
    if overall <= 0:
        raise AnalysisError("Most days have no sales, so there is no usual level to compare with")
    # A quiet Sunday is normal if Sundays are always quiet.
    factor = (totals.groupby(totals.index.dayofweek).transform("median") / overall).replace(0, np.nan)
    level = (totals / factor).rolling(29, center=True, min_periods=7).median()
    days = pd.DataFrame({"revenue": totals, "expected": (level * factor).fillna(0.0)})
    days["score"] = _scores(days["revenue"] - days["expected"])
    return days


def _unusual_sales(rows: pd.DataFrame) -> pd.DataFrame:
    sales = rows[rows["amount"] > 0].assign(product=lambda r: r["product"].fillna("All products"))
    sales = sales[sales.groupby("product")["amount"].transform("size") >= MIN_ROWS_PER_PRODUCT]
    if sales.empty:
        return sales.assign(typical=[], score=[])
    typical = sales.groupby("product")["amount"].transform("median")
    score = (sales["amount"] - typical).groupby(sales["product"], group_keys=False).apply(_scores)
    sales = sales.assign(typical=typical, score=score)
    return sales[sales["score"] > ROW_THRESHOLD].sort_values("score", ascending=False).head(20)


def anomalies(rows: pd.DataFrame) -> dict:
    days = _unusual_days(rows)
    flagged = days[days["score"].abs() > THRESHOLD].sort_values("score", key=np.abs, ascending=False)
    large = _unusual_sales(rows)

    labels = [_day(d) for d in days.index]
    traces = [line_trace(labels, [round(float(v), 2) for v in days["revenue"]], name="Revenue", mode="lines")]
    if len(flagged):
        marked = sorted(flagged.index)
        traces.append(
            go.Scatter(
                x=safe_labels([_day(d) for d in marked]),
                y=[round(float(days.at[d, "revenue"]), 2) for d in marked],
                name="Unusual day", mode="markers",
                marker={"color": SECOND_COLOR, "size": 10, "symbol": "diamond"},
                hovertemplate="%{x}: %{y:,.2f}<extra></extra>",
            )
        )
    chart = make_chart(
        "anomalies", "Daily revenue", traces, [(_day(d), flagged.at[d, "revenue"]) for d in flagged.index]
    )

    tables = []
    if len(flagged):
        tables.append(table(
            "Unusual days", ["Date", "Revenue", "Usual for that day", "Direction"],
            [
                [_day(d), money(r["revenue"]), money(r["expected"]), "Higher" if r["score"] > 0 else "Lower"]
                for d, r in flagged.head(30).iterrows()
            ],
        ))
    if len(large):
        tables.append(table(
            "Unusually large sales", ["Date", "Product", "Amount", "Usual for that product"],
            [
                [_day(r["order_date"]), str(r["product"]), money(r["amount"]), money(r["typical"])]
                for _, r in large.iterrows()
            ],
        ))
    summary = (
        [f"{len(flagged)} unusual days and {len(large)} unusually large sales were found."]
        if len(flagged) or len(large)
        else ["Nothing unusual was found."]
    )
    return {
        "metrics": {"days": len(flagged), "sales": len(large), "threshold": THRESHOLD},
        "report": report(summary, [chart], tables),
    }
