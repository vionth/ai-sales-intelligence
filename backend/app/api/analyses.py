from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.analytics.report import AnalysisError
from app.api.datasets import imported_rows, owned_dataset
from app.api.deps import get_current_user
from app.api.schemas import AnalysisOut
from app.db.models import AnalysisRun, User
from app.db.session import get_db
from app.services import analyses

router = APIRouter(prefix="/api/datasets/{dataset_id}/analyses", tags=["analyses"])


def known_kind(kind: str) -> str:
    if kind not in analyses.ANALYSES:
        raise HTTPException(404, "Unknown analysis")
    return kind


@router.post("/{kind}", status_code=201, response_model=AnalysisOut)
def run(
    dataset_id: int,
    kind: str = Depends(known_kind),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisRun:
    # Held until the result is saved, so it cannot describe rows that were replaced meanwhile.
    rows = imported_rows(db, user, dataset_id, lock="read")
    try:
        return analyses.run_analysis(db, dataset_id, kind, rows)
    except AnalysisError as exc:
        raise HTTPException(422, str(exc))


@router.get("/{kind}", response_model=AnalysisOut | None)
def latest(
    dataset_id: int,
    kind: str = Depends(known_kind),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalysisRun | None:
    owned_dataset(db, user, dataset_id)
    return analyses.latest_run(db, dataset_id, kind)
