"""Per-customer figures shared by segmentation and churn."""
import pandas as pd

from app.analytics.report import AnalysisError

MIN_CUSTOMERS = 20


def customer_sales(rows: pd.DataFrame) -> pd.DataFrame:
    """Rows that name a customer, with `day` and a visit key: the order ID, else the date."""
    sales = rows[rows["customer_id"].notna()].copy()
    if sales["customer_id"].nunique() < MIN_CUSTOMERS:
        raise AnalysisError(f"This needs a customer column with at least {MIN_CUSTOMERS} different customers")
    sales["day"] = pd.to_datetime(sales["order_date"])
    sales["visit"] = sales["order_id"].where(sales["order_id"].notna(), sales["day"].astype(str))
    return sales


def customer_figures(sales: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    """One row per customer, using only what was known on `as_of`."""
    past = sales[sales["day"] <= as_of]
    grouped = past.groupby("customer_id")
    figures = pd.DataFrame(
        {
            "recency": (as_of - grouped["day"].max()).dt.days,
            "orders": grouped["visit"].nunique(),
            "spend": grouped["amount"].sum(),
            "tenure": (as_of - grouped["day"].min()).dt.days,
        }
    )
    figures["order_value"] = figures["spend"] / figures["orders"]
    figures["gap"] = (figures["tenure"] - figures["recency"]) / (figures["orders"] - 1).clip(lower=1)
    return figures
