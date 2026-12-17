from datetime import date

import pandas as pd

from app.analytics.dashboard import build_charts, build_kpis

COLUMNS = ["order_id", "order_date", "customer_id", "product", "category", "region", "amount"]


def frame(*rows):
    return pd.DataFrame(rows, columns=COLUMNS)


SALES = frame(
    ["1", date(2026, 1, 1), "a", "Pen", "Stationery", "TN", 100.0],
    ["1", date(2026, 1, 1), "a", "Book", "Stationery", "TN", 50.0],
    ["2", date(2026, 3, 5), "b", "Pen", "Stationery", None, 300.0],
    ["3", date(2026, 3, 6), "b", "Pen", "Stationery", "KA", -30.0],
)


def test_kpis_come_from_the_rows():
    assert build_kpis(SALES) == {
        "revenue": 420.0,
        "returns": -30.0,
        "rows": 4,
        "orders": 2,
        "average_order_value": 225.0,
        "customers": 2,
        "date_from": date(2026, 1, 1),
        "date_to": date(2026, 3, 6),
    }


def test_kpis_without_order_or_customer_columns_are_left_empty():
    kpis = build_kpis(SALES.assign(order_id=None, customer_id=None))
    assert (kpis["orders"], kpis["average_order_value"], kpis["customers"]) == (None, None, None)


def chart(charts, chart_id):
    return next(c for c in charts if c["id"] == chart_id)


def test_trend_is_monthly_with_empty_months_and_notes_a_partial_one():
    trend = chart(build_charts(SALES), "trend")
    assert trend["table"] == [
        {"label": "Jan 2026", "value": 150.0},
        {"label": "Feb 2026", "value": 0.0},
        {"label": "Mar 2026", "value": 270.0},
    ]
    assert trend["figure"]["data"][0]["y"] == [150.0, 0.0, 270.0]
    assert trend["note"] == "Mar 2026 is not complete: data runs to 6 Mar 2026"


def test_short_ranges_are_shown_by_day():
    trend = chart(build_charts(SALES.iloc[2:]), "trend")
    assert [row["label"] for row in trend["table"]] == ["5 Mar 2026", "6 Mar 2026"]
    assert trend["note"] is None


def test_breakdowns_are_ranked_and_name_missing_values():
    charts = build_charts(SALES)
    assert chart(charts, "product")["table"] == [{"label": "Pen", "value": 370.0}, {"label": "Book", "value": 50.0}]
    assert chart(charts, "region")["table"][0] == {"label": "Not given", "value": 300.0}


def test_long_tails_are_top_ten_products_and_an_other_region():
    rows = frame(*[[None, date(2026, 1, 1), None, f"p{n}", None, f"r{n}", float(n)] for n in range(1, 14)])
    charts = build_charts(rows)
    assert len(chart(charts, "product")["table"]) == 10
    assert chart(charts, "region")["table"][-1] == {"label": "Other", "value": 6.0}
    assert [c["id"] for c in charts] == ["trend", "product", "region"]


def test_markup_in_names_is_not_passed_to_the_chart():
    charts = build_charts(SALES.assign(product="<a href='x'>Pen</a>"))
    assert "<a" not in chart(charts, "product")["figure"]["data"][0]["y"][0]


def test_trend_axis_starts_at_zero():
    assert chart(build_charts(SALES), "trend")["figure"]["layout"]["yaxis"]["rangemode"] == "tozero"


def test_a_partial_first_month_is_noted():
    trend = chart(build_charts(SALES.assign(order_date=[date(2026, 1, 28)] * 2 + [date(2026, 4, 30)] * 2)), "trend")
    assert trend["note"] == "Jan 2026 is not complete: data starts on 28 Jan 2026"
