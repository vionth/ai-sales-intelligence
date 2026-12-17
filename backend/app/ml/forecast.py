"""Revenue forecasting with models chosen and scored on later, unseen periods."""
import warnings
from collections.abc import Callable

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from sklearn.linear_model import Ridge
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from app.analytics.charts import SECOND_COLOR, line_trace, make_chart, safe_labels
from app.analytics.report import AnalysisError, money, report, table

MIN_PERIODS = 12
# unit -> pandas frequency, periods in one season, periods to forecast
UNITS = {"month": ("M", 12, 6), "week": ("W", 52, 8), "day": ("D", 7, 30)}
BASELINE = "Last value"

Model = Callable[[np.ndarray, int, pd.PeriodIndex], np.ndarray]


def period_series(rows: pd.DataFrame) -> tuple[pd.Series, str]:
    """Revenue per complete period, using the coarsest unit with enough history."""
    days = pd.to_datetime(rows["order_date"])
    first, last = days.min(), days.max()
    for unit, (frequency, _, _) in UNITS.items():
        periods = pd.period_range(first, last, freq=frequency)
        # A period the data only partly covers would look like a drop in sales.
        complete = periods[(periods.start_time >= first) & (periods.end_time.normalize() <= last)]
        if len(complete) >= MIN_PERIODS:
            totals = rows["amount"].groupby(days.dt.to_period(frequency)).sum()
            filled = totals.reindex(complete)
            empty = int(filled.isna().sum())
            if empty > len(filled) / 2:
                raise AnalysisError(f"Forecasting cannot work here: {empty} of {len(filled)} {unit}s have no sales")
            return filled.fillna(0.0).astype(float), unit
    raise AnalysisError(f"Forecasting needs more history: at least {MIN_PERIODS} days of sales")


def _position_in_season(index: pd.PeriodIndex) -> np.ndarray:
    if index.freqstr.startswith("M"):
        return index.month.to_numpy() - 1
    if index.freqstr.startswith("W"):
        return index.week.to_numpy() % 52
    return index.day_of_week.to_numpy()


def _last_value(season: int) -> Model:
    return lambda y, steps, index: np.repeat(y[-1], steps)


def _same_as_last_season(season: int) -> Model:
    return lambda y, steps, index: np.array([y[-season + (i % season)] for i in range(steps)])


def _exponential_smoothing(season: int) -> Model:
    def predict(y: np.ndarray, steps: int, index: pd.PeriodIndex) -> np.ndarray:
        seasonal = "add" if len(y) >= 2 * season else None
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fitted = ExponentialSmoothing(
                y, trend="add", damped_trend=True, seasonal=seasonal,
                seasonal_periods=season if seasonal else None, initialization_method="estimated",
            ).fit()
        return np.asarray(fitted.forecast(steps))

    return predict


def _regression(season: int) -> Model:
    def predict(y: np.ndarray, steps: int, index: pd.PeriodIndex) -> np.ndarray:
        everything = index.append(pd.period_range(index[-1] + 1, periods=steps, freq=index.freq))
        features = (np.arange(len(everything)) / len(y)).reshape(-1, 1)
        if len(y) >= season:
            features = np.hstack([features, np.eye(season)[_position_in_season(everything)]])
        fitted = Ridge(alpha=0.1).fit(features[: len(y)], y)
        return fitted.predict(features[len(y) :])

    return predict


def _candidates(season: int, train_length: int) -> dict[str, Model]:
    models = {
        BASELINE: _last_value(season),
        "Exponential smoothing": _exponential_smoothing(season),
        "Linear regression": _regression(season),
    }
    if train_length >= season:
        models["Same period last season"] = _same_as_last_season(season)
    return models


def _range_by_step(model: Model, y: np.ndarray, index: pd.PeriodIndex, start: int, horizon: int) -> np.ndarray:
    """Half-width of the range at each step, from forecasts replayed at every later cut-off."""
    errors: list[list[float]] = [[] for _ in range(horizon)]
    for cut in range(start, len(y)):
        steps = min(horizon, len(y) - cut)
        for step, miss in enumerate(y[cut : cut + steps] - model(y[:cut], steps, index[:cut])):
            errors[step].append(miss)
    spread: list[float] = []
    for step, misses in enumerate(errors):
        previous = spread[-1] if spread else 0.0
        if len(misses) >= 2:
            measured = 1.96 * float(np.sqrt(np.mean(np.square(misses))))
        else:
            # Too few replays this far ahead: grow the last width as a random walk would.
            measured = previous * np.sqrt((step + 1) / step) if step else 1.96 * abs(misses[0])
        spread.append(max(previous, measured))
    return np.array(spread)


def forecast(rows: pd.DataFrame) -> dict:
    series, unit = period_series(rows)
    _, season, horizon = UNITS[unit]
    y, index = series.to_numpy(), series.index
    horizon = min(horizon, len(y) // 2)
    holdout = max(2, min(horizon, len(y) // 6))
    train = len(y) - 2 * holdout

    models = _candidates(season, train)
    scores = {}
    for name, model in models.items():
        # Choose on the first window, then score on the later one the choice never saw.
        validation = y[train:-holdout] - model(y[:train], holdout, index[:train])
        test = y[-holdout:] - model(y[:-holdout], holdout, index[:-holdout])
        total = np.abs(y[-holdout:]).sum()
        scores[name] = {
            "validation_mae": round(float(np.abs(validation).mean()), 2),
            "test_mae": round(float(np.abs(test).mean()), 2),
            "test_rmse": round(float(np.sqrt((test**2).mean())), 2),
            "test_error_percent": round(float(np.abs(test).sum() / total * 100), 1) if total else None,
        }

    chosen = min(scores, key=lambda name: scores[name]["validation_mae"])
    values = models[chosen](y, horizon, index)
    spread = _range_by_step(models[chosen], y, index, train, horizon)
    low, high = values - spread, values + spread
    if y.min() >= 0:
        values, low, high = (np.clip(v, 0, None) for v in (values, low, high))

    future = pd.period_range(index[-1] + 1, periods=horizon, freq=index.freq)
    metrics = {
        "unit": unit, "chosen": chosen, "models": scores,
        "train_periods": train, "validation_periods": holdout, "test_periods": holdout,
    }
    return {"metrics": metrics, "report": _report(series, unit, future, values, low, high, metrics)}


def _label(period: pd.Period, unit: str) -> str:
    start = period.start_time
    day = f"{start.day} {start:%b %Y}"
    return {"month": f"{start:%b %Y}", "week": f"Week of {day}", "day": day}[unit]


def _report(series, unit, future, values, low, high, metrics) -> dict:
    past = [_label(p, unit) for p in series.index]
    ahead = [_label(p, unit) for p in future]
    band_x = safe_labels(ahead + ahead[::-1])
    band = go.Scatter(
        x=band_x, y=[float(v) for v in [*high, *low[::-1]]], fill="toself", mode="lines",
        line={"width": 0}, fillcolor="rgba(138,79,208,0.15)", hoverinfo="skip", showlegend=False,
    )
    traces = [
        line_trace(past, series.tolist(), name="Actual"),
        band,
        line_trace(ahead, [float(v) for v in values], name="Forecast", color=SECOND_COLOR, dash="dash"),
    ]
    chart = make_chart(
        "forecast", f"Revenue forecast by {unit}", traces, list(zip(ahead, values)),
        note="The shaded area is a rough range from how far past forecasts missed. It is wider further ahead.",
    )
    chart["figure"]["layout"]["xaxis"]["categoryarray"] = safe_labels(past + ahead)

    chosen = metrics["chosen"]
    score, baseline = metrics["models"][chosen], metrics["models"][BASELINE]
    summary = [f"{chosen} was the most accurate model on the validation {unit}s."]
    empty = int((series == 0).sum())
    if empty:
        summary.append(f"{empty} of {len(series)} {unit}s had no sales and are counted as zero.")
    if score["test_error_percent"] is not None:
        summary.append(f"On the {metrics['test_periods']} latest {unit}s it missed by {score['test_error_percent']}%.")
    if chosen == BASELINE or score["test_mae"] >= baseline["test_mae"]:
        summary.append("It does not beat repeating the last value, so treat this forecast with caution.")
    elif baseline["test_error_percent"] is not None:
        summary.append(f"Repeating the last value would have missed by {baseline['test_error_percent']}%.")
    else:
        summary.append(
            f"Its average miss was {money(score['test_mae'])}, against {money(baseline['test_mae'])} "
            "for repeating the last value."
        )

    tables = [
        table(
            "Forecast", [unit.title(), "Forecast", "Low", "High"],
            [[a, money(v), money(lo), money(hi)] for a, v, lo, hi in zip(ahead, values, low, high)],
        ),
        table(
            "Model accuracy (average miss, lower is better)",
            ["Model", "Validation", "Test", "Test error"],
            [
                [
                    name + (" (used)" if name == chosen else ""),
                    money(m["validation_mae"]), money(m["test_mae"]),
                    "-" if m["test_error_percent"] is None else f"{m['test_error_percent']}%",
                ]
                for name, m in metrics["models"].items()
            ],
        ),
    ]
    return report(summary, [chart], tables)
