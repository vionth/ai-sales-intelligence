from typing import Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.analytics.export import to_excel, to_pdf
from app.api.datasets import imported_rows, owned_dataset
from app.api.deps import get_current_user
from app.db.models import User
from app.db.session import get_db
from app.services.reports import build_sections

router = APIRouter(prefix="/api/datasets/{dataset_id}/report", tags=["reports"])

_MEDIA = {
    "pdf": "application/pdf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


@router.get("")
def download(
    dataset_id: int,
    kind: Literal["pdf", "xlsx"] = Query(alias="format"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    rows = imported_rows(db, user, dataset_id, lock="read")
    sections = build_sections(db, dataset_id, rows)
    filename = owned_dataset(db, user, dataset_id).filename
    content = to_pdf(filename, sections) if kind == "pdf" else to_excel(sections)
    return Response(
        content,
        media_type=_MEDIA[kind],
        headers={"Content-Disposition": f'attachment; filename="sales-report-{dataset_id}.{kind}"'},
    )
