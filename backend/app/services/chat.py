from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.provider import LLMProvider
from app.ai.runner import run_query
from app.db.models import ChatMessage, SalesRecord

HISTORY = 5
MAX_VALUES = 30


def describe_dataset(db: Session, dataset_id: int) -> str:
    """Column names and summaries for the model. No customer, order or row-level values."""
    mine = SalesRecord.dataset_id == dataset_id
    first, last, rows = db.execute(
        select(func.min(SalesRecord.order_date), func.max(SalesRecord.order_date), func.count()).where(mine)
    ).one()

    lines = [
        "Table sales(order_id text, order_date date, customer_id text, product text, category text,",
        "region text, quantity numeric, unit_price numeric, amount numeric). Returns have negative amounts.",
        "Columns the file did not provide are NULL.",
        f"{rows} rows from {first} to {last}.",
    ]
    for name, column in (("category", SalesRecord.category), ("region", SalesRecord.region)):
        values = db.scalars(select(column).where(mine, column.is_not(None)).distinct().limit(MAX_VALUES)).all()
        if values:
            lines.append(f"Some {name} values: {', '.join(value[:60] for value in values)}")
    return "\n".join(lines)


def list_messages(db: Session, dataset_id: int) -> list[ChatMessage]:
    return list(db.scalars(select(ChatMessage).where(ChatMessage.dataset_id == dataset_id).order_by(ChatMessage.id)))


def ask(db: Session, provider: LLMProvider, dataset_id: int, question: str) -> ChatMessage:
    recent = (
        select(ChatMessage.question, ChatMessage.sql)
        .where(ChatMessage.dataset_id == dataset_id, ChatMessage.sql.is_not(None))
        .order_by(ChatMessage.id.desc())
        .limit(HISTORY)
    )
    earlier = [(q, sql) for q, sql in reversed(db.execute(recent).all())]
    plan = provider.plan_query(describe_dataset(db, dataset_id), question, earlier)
    columns, rows, truncated = run_query(dataset_id, plan.sql) if plan.sql else ([], [], False)
    message = ChatMessage(
        dataset_id=dataset_id, question=question, sql=plan.sql, explanation=plan.explanation,
        columns=columns, rows=rows, truncated=truncated,
    )
    db.add(message)
    db.commit()
    return message
