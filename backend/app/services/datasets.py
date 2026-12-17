import pandas as pd
from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.analytics.cleaning import clean
from app.analytics.files import read_table
from app.db.models import AnalysisRun, ChatMessage, Dataset, SalesRecord

PREVIEW_ROWS = 5
_MODULE_NEEDS = {
    "segmentation": ("customer_id", "customer"),
    "churn": ("customer_id", "customer"),
    "product analysis": ("product", "product"),
}


def create_dataset(db: Session, user_id: int, filename: str, data: bytes) -> Dataset:
    frame = read_table(filename, data)
    dataset = Dataset(
        user_id=user_id,
        filename=filename[-255:],
        columns=list(frame.columns),
        preview=frame.head(PREVIEW_ROWS).astype(str).to_dict("records"),
        row_count=len(frame),
        raw_file=data,
    )
    db.add(dataset)
    db.commit()
    return dataset


def list_datasets(db: Session, user_id: int) -> list[Dataset]:
    query = select(Dataset).where(Dataset.user_id == user_id).order_by(Dataset.id.desc())
    return list(db.scalars(query))


def find_dataset(db: Session, user_id: int, dataset_id: int, *, lock: str | None = None) -> Dataset | None:
    """`lock` is "write" to replace the rows, or "read" to stop them being replaced meanwhile."""
    query = select(Dataset).where(Dataset.id == dataset_id, Dataset.user_id == user_id)
    return db.scalar(query.with_for_update(read=lock == "read") if lock else query)


def import_rows(db: Session, dataset: Dataset, mapping: dict[str, str], date_order: str) -> Dataset:
    """Replace the dataset's rows. Nothing changes if the mapping is rejected."""
    rows, summary = clean(read_table(dataset.filename, dataset.raw_file), mapping, date_order)
    # Saved results describe the old rows.
    db.execute(delete(AnalysisRun).where(AnalysisRun.dataset_id == dataset.id))
    db.execute(delete(ChatMessage).where(ChatMessage.dataset_id == dataset.id))
    db.execute(delete(SalesRecord).where(SalesRecord.dataset_id == dataset.id))
    db.execute(insert(SalesRecord), [{**row, "dataset_id": dataset.id} for row in rows.to_dict("records")])
    dataset.mapping = mapping
    dataset.date_order = date_order
    dataset.summary = summary
    dataset.status = "ready"
    db.commit()
    return dataset


def load_records(db: Session, dataset_id: int) -> pd.DataFrame:
    fields = ("order_id", "order_date", "customer_id", "product", "category", "region", "amount")
    query = select(*(getattr(SalesRecord, f) for f in fields)).where(SalesRecord.dataset_id == dataset_id)
    frame = pd.DataFrame(db.execute(query).all(), columns=list(fields))
    frame["amount"] = frame["amount"].astype(float)
    return frame


def unavailable_modules(mapping: dict[str, str] | None) -> dict[str, str]:
    if mapping is None:
        return {}
    return {
        module: f"No {label} column was chosen"
        for module, (field, label) in _MODULE_NEEDS.items()
        if field not in mapping
    }
