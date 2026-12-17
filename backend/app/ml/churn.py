"""Which active customers are likely to stop buying.

A customer is active on a date if they bought in the window before it, and has churned if they
buy nothing in the window after it. The model learns at one date and is tested at a later one.
"""
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_score, recall_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.analytics.charts import bar_trace, make_chart
from app.analytics.report import AnalysisError, money, report, table
from app.ml.customers import customer_figures, customer_sales

WINDOWS = (90, 60, 30)
MIN_PER_CLASS = 5
RULE = "Days since last order"
SEED = 42


def _snapshot(sales: pd.DataFrame, as_of: pd.Timestamp, window: pd.Timedelta) -> pd.DataFrame:
    figures = customer_figures(sales, as_of)
    return figures[figures["recency"] < window.days]


def _labelled(sales, as_of, window) -> tuple[pd.DataFrame, pd.Series]:
    features = _snapshot(sales, as_of, window)
    later = sales[(sales["day"] > as_of) & (sales["day"] <= as_of + window)]
    return features, pd.Series(~features.index.isin(later["customer_id"]), index=features.index).astype(int)


def _models() -> dict:
    recency_only = ColumnTransformer([("recency", StandardScaler(), ["recency"])])
    return {
        # The rule a shop would use anyway. A model has to do better to be picked.
        RULE: make_pipeline(recency_only, LogisticRegression()),
        "Logistic regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000)),
        "Random forest": RandomForestClassifier(n_estimators=200, min_samples_leaf=5, random_state=SEED),
    }


def churn(rows: pd.DataFrame) -> dict:
    sales = customer_sales(rows)
    first, last = sales["day"].min(), sales["day"].max()
    days = next((w for w in WINDOWS if (last - first).days >= 3 * w - 1), None)
    if days is None:
        raise AnalysisError(f"Churn prediction needs at least {3 * WINDOWS[-1]} days of history")
    window = pd.Timedelta(days=days)
    train_cutoff, test_cutoff = last - 2 * window, last - window
    train_x, train_y = _labelled(sales, train_cutoff, window)
    test_x, test_y = _labelled(sales, test_cutoff, window)
    for labels in (train_y, test_y):
        if min((labels == 0).sum(), (labels == 1).sum()) < MIN_PER_CLASS:
            raise AnalysisError(
                f"Churn prediction needs at least {MIN_PER_CLASS} customers who stopped and "
                f"{MIN_PER_CLASS} who stayed in each {days}-day window"
            )

    folds = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    models = _models()
    # Chosen on the training date only, so the test date stays unseen.
    chosen = max(models, key=lambda n: cross_val_score(models[n], train_x, train_y, cv=folds, scoring="roc_auc").mean())
    model = models[chosen].fit(train_x, train_y)
    probability = model.predict_proba(test_x)[:, 1]
    predicted = probability >= 0.5
    auc = float(roc_auc_score(test_y, probability))
    baseline = float(roc_auc_score(test_y, test_x["recency"]))
    precision = float(precision_score(test_y, predicted, zero_division=0))
    recall = float(recall_score(test_y, predicted, zero_division=0))

    # Learn from the newest complete window, then score customers active today.
    model.fit(test_x, test_y)
    today = _snapshot(sales, last, window)
    today = today.assign(risk=model.predict_proba(today)[:, 1]).sort_values("risk", ascending=False)

    bands = ["High (60% or more)", "Medium (30 to 60%)", "Low (under 30%)"]
    counts = [int((today["risk"] >= 0.6).sum()), int(today["risk"].between(0.3, 0.6, inclusive="left").sum()),
              int((today["risk"] < 0.3).sum())]
    summary = [
        f"Churn means no purchase in the next {days} days. {len(today):,} customers are active now.",
        f"Tested on a later period, the model ranked a leaver above a stayer {auc:.0%} of the time "
        f"(50% is guessing).",
    ]
    if chosen == RULE:
        summary.append("No model did better than ranking by days since the last order, so that rule is used.")
    else:
        summary.append(f"Ranking by days since the last order alone would score {baseline:.0%}.")
        if auc <= baseline:
            summary.append("The simple rule did at least as well on that period, so treat these risks with caution.")
    result = report(
        summary,
        [make_chart("churn", "Active customers by risk", [bar_trace(bands, counts)],
                    list(zip(bands, counts)), horizontal=True)],
        [
            table(
                "Customers most at risk",
                ["Customer", "Risk", "Days since last order", "Orders", "Spend"],
                [
                    [str(i), f"{r['risk']:.0%}", f"{r['recency']:,.0f}", f"{r['orders']:,.0f}", money(r["spend"])]
                    for i, r in today.head(20).iterrows()
                ],
            ),
            table(
                "Test results",
                ["Measure", "Value"],
                [
                    ["Model used", chosen],
                    ["Ranking score (ROC AUC)", f"{auc:.2f}"],
                    ["Of those flagged, how many left (precision)", f"{precision:.0%}" if predicted.any() else "None flagged"],
                    ["Of those who left, how many were flagged (recall)", f"{recall:.0%}"],
                    ["Customers tested", f"{len(test_y):,}"],
                ],
            ),
        ],
    )
    metrics = {
        "window_days": days, "chosen": chosen, "candidates": list(models), "test_auc": round(auc, 3), "recency_auc": round(baseline, 3),
        "train_cutoff": train_cutoff.date().isoformat(), "test_cutoff": test_cutoff.date().isoformat(),
    }
    return {"metrics": metrics, "report": result}
