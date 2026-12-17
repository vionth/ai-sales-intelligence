import pandas as pd
from sqlalchemy.orm import Session

from app.analytics.dashboard import build_charts, build_kpis
from app.analytics.export import Section
from app.analytics.report import money, table
from app.services.analyses import ANALYSES, latest_run

_TITLES = {
    "forecast": "Sales forecast",
    "segments": "Customer segments",
    "churn": "Churn risk",
    "anomalies": "Unusual sales",
}


def _dashboard_section(rows: pd.DataFrame) -> Section:
    kpis = build_kpis(rows)
    figures = [
        ("Revenue (net of returns)", money(kpis["revenue"])),
        ("Returns", money(kpis["returns"])),
        ("Orders", kpis["orders"]),
        ("Average order value", None if kpis["average_order_value"] is None else money(kpis["average_order_value"])),
        ("Customers", kpis["customers"]),
        ("Sales rows", kpis["rows"]),
    ]
    return Section(
        title="Dashboard",
        summary=[f"Sales from {kpis['date_from']:%d %b %Y} to {kpis['date_to']:%d %b %Y}."],
        tables=[table("Key figures", ["Figure", "Value"], [[n, str(v)] for n, v in figures if v is not None])],
        charts=build_charts(rows),
    )


def build_sections(db: Session, dataset_id: int, rows: pd.DataFrame) -> list[Section]:
    """The dashboard, followed by every analysis the user has run."""
    sections = [_dashboard_section(rows)]
    for kind in ANALYSES:
        run = latest_run(db, dataset_id, kind)
        if run:
            sections.append(Section(title=_TITLES[kind], **run.report))
    return sections
