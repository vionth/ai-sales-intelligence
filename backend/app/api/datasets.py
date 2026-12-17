import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.analytics.cleaning import CleaningError, suggest_mapping
from app.analytics.dashboard import build_charts, build_kpis
from app.analytics.files import MAX_BYTES, FileError
from app.api.deps import get_current_user
from app.api.schemas import Chart, DatasetDetail, DatasetOut, Kpis, MappingRequest
from app.db.models import Dataset, User
from app.db.session import get_db
from app.services import datasets

router = APIRouter(prefix="/api/datasets", tags=["datasets"])


def _detail(dataset: Dataset) -> DatasetDetail:
    return DatasetDetail(
        **DatasetOut.model_validate(dataset).model_dump(),
        columns=dataset.columns,
        preview=dataset.preview,
        suggested_mapping=suggest_mapping(dataset.columns),
        mapping=dataset.mapping,
        date_order=dataset.date_order,
        summary=dataset.summary,
        unavailable=datasets.unavailable_modules(dataset.mapping),
    )


def owned_dataset(db: Session, user: User, dataset_id: int, *, lock: str | None = None) -> Dataset:
    dataset = datasets.find_dataset(db, user.id, dataset_id, lock=lock)
    if dataset is None:
        raise HTTPException(404, "Dataset not found")
    return dataset


def imported_rows(db: Session, user: User, dataset_id: int, *, lock: str | None = None) -> pd.DataFrame:
    if owned_dataset(db, user, dataset_id, lock=lock).status != "ready":
        raise HTTPException(409, "Import the data first")
    return datasets.load_records(db, dataset_id)


@router.post("", status_code=201, response_model=DatasetDetail)
def upload(
    file: UploadFile, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> DatasetDetail:
    if (file.size or 0) > MAX_BYTES:
        raise HTTPException(413, "The file is larger than 20 MB")
    try:
        dataset = datasets.create_dataset(db, user.id, file.filename or "", file.file.read())
    except FileError as exc:
        raise HTTPException(422, str(exc))
    return _detail(dataset)


@router.get("", response_model=list[DatasetOut])
def list_all(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[Dataset]:
    return datasets.list_datasets(db, user.id)


@router.get("/{dataset_id}", response_model=DatasetDetail)
def detail(
    dataset_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> DatasetDetail:
    return _detail(owned_dataset(db, user, dataset_id))


@router.post("/{dataset_id}/mapping", response_model=DatasetDetail)
def set_mapping(
    dataset_id: int,
    body: MappingRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DatasetDetail:
    dataset = owned_dataset(db, user, dataset_id, lock="write")
    try:
        datasets.import_rows(db, dataset, body.mapping, body.date_order)
    except (FileError, CleaningError) as exc:
        raise HTTPException(422, str(exc))
    return _detail(dataset)


@router.get("/{dataset_id}/dashboard", response_model=Kpis)
def dashboard(dataset_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    return build_kpis(imported_rows(db, user, dataset_id))


@router.get("/{dataset_id}/charts", response_model=list[Chart])
def charts(dataset_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list:
    return build_charts(imported_rows(db, user, dataset_id))
