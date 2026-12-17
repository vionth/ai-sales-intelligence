"""Customer segments from recency, order count and spend (RFM) with k-means."""
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from app.analytics.charts import bar_trace, make_chart
from app.analytics.report import AnalysisError, money, report, table
from app.ml.customers import customer_figures, customer_sales

MAX_SEGMENTS = 5
SEED = 42


def _describe(group: pd.Series, typical: pd.Series) -> str:
    return ", ".join(
        [
            "recent" if group["recency"] <= typical["recency"] else "not recent",
            "frequent" if group["orders"] > typical["orders"] else "infrequent",
            "high spend" if group["spend"] > typical["spend"] else "low spend",
        ]
    )


def segments(rows: pd.DataFrame) -> dict:
    sales = customer_sales(rows)
    figures = customer_figures(sales, sales["day"].max())
    # Logs stop a few very large customers from deciding the clusters on their own.
    features = StandardScaler().fit_transform(np.log1p(figures[["recency", "orders", "spend"]].clip(lower=0)))

    best = None
    for count in range(2, min(MAX_SEGMENTS, len(np.unique(features, axis=0)) - 1) + 1):
        labels = KMeans(n_clusters=count, n_init=10, random_state=SEED).fit_predict(features)
        score = silhouette_score(features, labels, sample_size=min(5000, len(features)), random_state=SEED)
        if best is None or score > best[0]:
            best = (float(score), labels)
    if best is None:
        raise AnalysisError("The customers are too alike to split into segments")
    score, labels = best

    figures["cluster"] = labels
    typical = figures[["recency", "orders", "spend"]].median()
    groups = figures.groupby("cluster").agg(
        customers=("spend", "size"), recency=("recency", "median"), orders=("orders", "median"),
        spend=("spend", "median"), revenue=("spend", "sum"),
    ).sort_values("spend", ascending=False)
    names = {
        cluster: f"Segment {chr(ord('A') + position)}: {_describe(group, typical)}"
        for position, (cluster, group) in enumerate(groups.iterrows())
    }
    labels_in_order = [names[cluster] for cluster in groups.index]
    revenue = [round(float(v), 2) for v in groups["revenue"]]

    top = figures.sort_values("spend", ascending=False).head(20)
    result = report(
        [
            f"{len(figures):,} customers fall into {len(groups)} segments.",
            "The separation between segments is "
            + ("clear." if score >= 0.5 else "moderate." if score >= 0.25 else "weak, so treat them as rough."),
        ],
        [make_chart("segments", "Revenue by segment", [bar_trace(labels_in_order, revenue)],
                    list(zip(labels_in_order, revenue)), horizontal=True)],
        [
            table(
                "Segments",
                ["Segment", "Customers", "Days since last order", "Typical orders", "Typical spend"],
                [
                    [names[c], f"{g['customers']:,.0f}", f"{g['recency']:,.0f}", f"{g['orders']:,.1f}", money(g["spend"])]
                    for c, g in groups.iterrows()
                ],
            ),
            table(
                "Top customers",
                ["Customer", "Segment", "Orders", "Spend"],
                [[str(i), names[r["cluster"]], f"{r['orders']:,.0f}", money(r["spend"])] for i, r in top.iterrows()],
            ),
        ],
    )
    return {"metrics": {"segments": len(groups), "silhouette": round(score, 3)}, "report": result}
