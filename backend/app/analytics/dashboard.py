"""KPIs and Plotly charts, computed from a dataset's imported rows."""
from datetime import date, timedelta

import pandas as pd

from app.analytics.charts import bar_trace, line_trace, make_chart

DAILY_UP_TO_DAYS = 62
TOP = 10


def build_kpis(rows: pd.DataFrame) -> dict:
    amount = rows["amount"]
    # An order that nets to zero or less is a return, not an order.
    order_totals = rows.groupby("order_id")["amount"].sum()
    order_totals = order_totals[order_totals > 0]
    orders = len(order_totals) or None
    customers = rows["customer_id"].nunique() or None
    return {
        "revenue": round(float(amount.sum()), 2),
        "returns": round(float(amount[amount < 0].sum()), 2),
        "rows": len(rows),
        "orders": orders,
        "average_order_value": round(float(order_totals.mean()), 2) if orders else None,
        "customers": customers,
        "date_from": min(rows["order_date"]),
        "date_to": max(rows["order_date"]),
    }


def _day(value: date) -> str:
    return f"{value.day} {value:%b %Y}"


def _chart(chart_id: str, title: str, series: pd.Series, *, line: bool, note: str | None = None) -> dict:
    labels = [str(label) for label in series.index]
    values = [round(float(value), 2) for value in series]
    trace = line_trace(labels, values) if line else bar_trace(labels, values)
    return make_chart(chart_id, title, [trace], list(zip(labels, values)), horizontal=not line, note=note)


def _trend(rows: pd.DataFrame) -> dict:
    days = pd.to_datetime(rows["order_date"])
    first, last = days.min(), days.max()
    daily = (last - first).days <= DAILY_UP_TO_DAYS
    frequency = "D" if daily else "M"
    totals = rows["amount"].groupby(days.dt.to_period(frequency)).sum()
    totals = totals.reindex(pd.period_range(first, last, freq=frequency), fill_value=0.0)
    totals.index = [_day(p) if daily else f"{p:%b %Y}" for p in totals.index]
    notes = []
    if not daily and first.day != 1:
        notes.append(f"{first:%b %Y} is not complete: data starts on {_day(first)}")
    if not daily and (last + timedelta(days=1)).month == last.month:
        notes.append(f"{last:%b %Y} is not complete: data runs to {_day(last)}")
    note = ". ".join(notes) or None
    return _chart("trend", "Revenue by day" if daily else "Revenue by month", totals, line=True, note=note)


def _breakdown(rows: pd.DataFrame, field: str, title: str, *, with_other: bool) -> dict:
    totals = rows["amount"].groupby(rows[field].fillna("Not given")).sum().sort_values(ascending=False)
    if len(totals) > TOP:
        rest = totals.iloc[TOP:].sum() if with_other else None
        totals = totals.iloc[:TOP]
        if with_other:
            totals = pd.concat([totals, pd.Series({"Other": rest})])
    return _chart(field, title, totals, line=False)


def build_charts(rows: pd.DataFrame) -> list[dict]:
    charts = [_trend(rows)]
    for field, title, with_other in (
        ("product", "Top products", False),
        ("category", "Revenue by category", True),
        ("region", "Revenue by region", True),
    ):
        if rows[field].notna().any():
            charts.append(_breakdown(rows, field, title, with_other=with_other))
    return charts
