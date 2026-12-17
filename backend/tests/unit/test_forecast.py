from datetime import date

import pandas as pd
import pytest

from app.analytics.report import AnalysisError
from app.ml.forecast import forecast, period_series


def rows(dates, amounts):
    return pd.DataFrame({"order_date": [d.date() for d in dates], "amount": amounts})


def monthly(values, start="2023-01-01"):
    """One sale on the first and last day of each month, so every month is complete."""
    firsts = pd.date_range(start, periods=len(values), freq="MS")
    ends = firsts + pd.offsets.MonthEnd(0)
    return rows([*firsts, *ends], [v / 2 for v in values] * 2)


SEASONAL = [100 + 10 * i + (80 if i % 12 in (9, 10) else 0) for i in range(36)]


def test_partial_first_and_last_months_are_left_out():
    dates = pd.date_range("2025-01-15", "2026-03-10", freq="D")
    series, unit = period_series(rows(dates, [1.0] * len(dates)))
    assert unit == "month"
    assert (str(series.index[0]), str(series.index[-1])) == ("2025-02", "2026-02")


def test_shorter_histories_use_weeks_then_days():
    for days, expected in ((120, "week"), (40, "day")):
        dates = pd.date_range("2026-01-05", periods=days, freq="D")
        assert period_series(rows(dates, [1.0] * days))[1] == expected


def test_too_little_history_is_refused():
    dates = pd.date_range("2026-01-01", periods=10, freq="D")
    with pytest.raises(AnalysisError, match="history"):
        forecast(rows(dates, [1.0] * 10))


def test_model_is_chosen_on_one_window_and_scored_on_a_later_one():
    result = forecast(monthly(SEASONAL))
    accuracy = result["metrics"]
    assert accuracy["test_periods"] == 6
    assert accuracy["train_periods"] == 24
    assert accuracy["chosen"] in accuracy["models"]
    best = min(accuracy["models"], key=lambda name: accuracy["models"][name]["validation_mae"])
    assert accuracy["chosen"] == best
    assert accuracy["models"][best]["test_mae"] < accuracy["models"]["Last value"]["test_mae"]


def test_forecast_continues_the_series_with_a_range():
    result = forecast(monthly(SEASONAL))
    table = result["report"]["tables"][0]
    assert table["columns"] == ["Month", "Forecast", "Low", "High"]
    assert [row[0] for row in table["rows"]][:2] == ["Jan 2026", "Feb 2026"]
    assert len(table["rows"]) == 6
    for _, value, low, high in table["rows"]:
        number = lambda text: float(text.replace(",", ""))
        assert 0 <= number(low) <= number(value) <= number(high)
    traces = result["report"]["charts"][0]["figure"]["data"]
    assert [t["name"] for t in traces if t.get("showlegend", True)] == ["Actual", "Forecast"]


def test_future_values_do_not_change_the_model_choice_window():
    changed = SEASONAL[:-6] + [5000] * 6
    first, second = forecast(monthly(SEASONAL))["metrics"], forecast(monthly(changed))["metrics"]
    assert {n: m["validation_mae"] for n, m in first["models"].items()} == {
        n: m["validation_mae"] for n, m in second["models"].items()
    }


def number(text: str) -> float:
    return float(text.replace(",", ""))


def test_range_widens_further_ahead():
    noise = [(-1) ** i * (i % 5) * 7 for i in range(36)]
    result = forecast(monthly([v + n for v, n in zip(SEASONAL, noise)]))
    widths = [number(high) - number(low) for _, _, low, high in result["report"]["tables"][0]["rows"]]
    assert widths == sorted(widths)
    assert widths[-1] > widths[0]


def test_summary_never_prints_none():
    summary = " ".join(forecast(monthly(SEASONAL[:22] + [0, 0]))["report"]["summary"])
    assert "None" not in summary
    assert "miss" in summary


def test_months_without_sales_are_reported():
    frame = monthly(SEASONAL)
    gap = frame[~frame["order_date"].map(lambda d: (d.year, d.month) in {(2024, 3), (2024, 4)})]
    assert "2 of 36 months had no sales" in " ".join(forecast(gap)["report"]["summary"])


def test_mostly_empty_history_is_refused():
    dates = pd.to_datetime(["2020-01-01", "2020-01-31", "2025-12-01", "2025-12-31"])
    with pytest.raises(AnalysisError, match="no sales"):
        forecast(rows(dates, [1.0] * 4))
