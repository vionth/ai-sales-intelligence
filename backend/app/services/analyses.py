from collections.abc import Callable

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AnalysisRun
from app.ml.anomalies import anomalies
from app.ml.churn import churn
from app.ml.forecast import forecast
from app.ml.segments import segments

# Each takes the imported rows and returns {"metrics": ..., "report": ...}.
ANALYSES: dict[str, Callable[[pd.DataFrame], dict]] = {
    "forecast": forecast,
    "segments": segments,
    "churn": churn,
    "anomalies": anomalies,
}


def run_analysis(db: Session, dataset_id: int, kind: str, rows: pd.DataFrame) -> AnalysisRun:
    run = AnalysisRun(dataset_id=dataset_id, type=kind, **ANALYSES[kind](rows))
    db.add(run)
    db.commit()
    return run


def latest_run(db: Session, dataset_id: int, kind: str) -> AnalysisRun | None:
    query = select(AnalysisRun).where(AnalysisRun.dataset_id == dataset_id, AnalysisRun.type == kind)
    return db.scalar(query.order_by(AnalysisRun.id.desc()).limit(1))
