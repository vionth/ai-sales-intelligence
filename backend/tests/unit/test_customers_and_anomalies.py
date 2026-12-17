from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from app.analytics.report import AnalysisError
from app.ml.anomalies import anomalies
from app.ml.churn import churn
from app.ml.segments import segments

START = date(2025, 1, 1)


def sales(records):
    """records: (customer, day number, amount)"""
    return pd.DataFrame(
        [
            {"order_id": f"o{i}", "order_date": START + timedelta(days=day), "customer_id": customer,
             "product": "Pen", "amount": float(amount)}
            for i, (customer, day, amount) in enumerate(records)
        ]
    )


def two_kinds_of_customer():
    big = [(f"big{c}", day, 1000 + c) for c in range(20) for day in range(0, 360, 15)]
    small = [(f"small{c}", day, 20 + c) for c in range(20) for day in (5, 40)]
    return sales(big + small)


def test_segments_separate_clearly_different_customers():
    result = segments(two_kinds_of_customer())
    assert result["metrics"]["segments"] == 2
    assert result["metrics"]["silhouette"] > 0.5
    table = result["report"]["tables"][0]
    assert [row[1] for row in table["rows"]] == ["20", "20"]
    assert "high spend" in table["rows"][0][0] and "low spend" in table["rows"][1][0]


def quitting_customers():
    """Frequent buyers stay. Customers whose purchases are thinning out stop for good."""
    rng = np.random.default_rng(1)
    records = []
    for c in range(200):
        quits = int(rng.integers(40, 420)) if c % 2 else 540
        gap = 25 if c % 2 else 12
        records += [(f"c{c}", int(day), 100) for day in range(int(rng.integers(0, gap)), quits, gap)]
    return sales(records)


def test_churn_is_tested_on_a_later_window_than_it_learned_from():
    result = churn(quitting_customers())
    metrics = result["metrics"]
    assert metrics["window_days"] == 90
    assert metrics["train_cutoff"] < metrics["test_cutoff"]
    assert metrics["test_auc"] > 0.7
    at_risk = result["report"]["tables"][0]["rows"]
    assert at_risk and all(row[0].startswith("c") for row in at_risk)


def test_churn_window_shrinks_for_short_histories_and_refuses_tiny_ones():
    short = quitting_customers()
    short = short[short["order_date"] < START + timedelta(days=200)]
    assert churn(short)["metrics"]["window_days"] == 60
    with pytest.raises(AnalysisError, match="history"):
        churn(sales([(f"c{i}", i, 1) for i in range(30)]))


@pytest.mark.parametrize("analysis", [segments, churn])
def test_customer_analyses_need_customers(analysis):
    rows = two_kinds_of_customer().assign(customer_id=None)
    with pytest.raises(AnalysisError, match="customer"):
        analysis(rows)


def steady_days(days=120):
    rng = np.random.default_rng(2)
    return [("a", day, float(100 + rng.normal(0, 5))) for day in range(days)]


def test_a_spike_and_a_huge_sale_are_found():
    records = steady_days()
    records[60] = ("a", 60, 900.0)
    result = anomalies(sales(records))
    days = result["report"]["tables"][0]["rows"]
    assert days[0][0] == "2 Mar 2025"
    assert len(days) <= 3
    assert result["report"]["tables"][1]["rows"][0][2] == "900.00"


def test_steady_sales_report_nothing_unusual():
    result = anomalies(sales([("a", day, 100.0) for day in range(60)]))
    assert result["report"]["tables"] == []
    assert "Nothing unusual" in result["report"]["summary"][0]


def test_anomalies_need_enough_days():
    with pytest.raises(AnalysisError, match="28"):
        anomalies(sales(steady_days(10)))


def test_the_simple_recency_rule_competes_with_the_models():
    result = churn(quitting_customers())
    assert "Days since last order" in result["metrics"]["candidates"]
    assert result["metrics"]["chosen"] in result["metrics"]["candidates"]


def test_segment_labels_describe_the_typical_customer_not_the_average():
    frequent = [(f"big{c}", day, 1000) for c in range(40) for day in range(0, 360, 10)]
    # One long-gone big spender must not make the whole group read as "not recent".
    frequent += [("gone", day, 1000) for day in range(0, 30)]
    occasional = [(f"small{c}", day, 20) for c in range(10) for day in (5, 40)]
    table = segments(sales(frequent + occasional))["report"]["tables"][0]
    assert table["rows"][0][0].startswith("Segment A: recent")


def test_segments_explain_when_customers_are_all_alike():
    rows = sales([(f"c{i}", i % 2 * 60, 100) for i in range(30)])
    with pytest.raises(AnalysisError, match="alike"):
        segments(rows)
