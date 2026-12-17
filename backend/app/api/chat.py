from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.ai.provider import ClaudeProvider, LLMError, LLMProvider
from app.ai.runner import QueryFailed
from app.ai.sql_guard import UnsafeQuery
from app.api.datasets import owned_dataset
from app.api.deps import get_current_user
from app.api.schemas import ChatOut, ChatRequest
from app.core.config import get_settings
from app.core.rate_limit import limit
from app.db.models import ChatMessage, User
from app.db.session import get_db
from app.services import chat

router = APIRouter(prefix="/api/datasets/{dataset_id}/chat", tags=["assistant"])


@lru_cache
def get_provider() -> LLMProvider:
    settings = get_settings()
    return ClaudeProvider(api_key=settings.anthropic_api_key, model=settings.llm_model)


@router.get("", response_model=list[ChatOut])
def history(dataset_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list:
    owned_dataset(db, user, dataset_id)
    return chat.list_messages(db, dataset_id)


@router.post("", status_code=201, response_model=ChatOut)
def ask(
    dataset_id: int,
    body: ChatRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    provider: LLMProvider = Depends(get_provider),
) -> ChatMessage:
    if owned_dataset(db, user, dataset_id).status != "ready":
        raise HTTPException(409, "Import the data first")
    # Every question is a paid API call.
    limit(f"chat:{user.id}", allowed=10, seconds=60)
    try:
        return chat.ask(db, provider, dataset_id, body.question)
    except LLMError as exc:
        raise HTTPException(503, str(exc))
    except (UnsafeQuery, QueryFailed) as exc:
        raise HTTPException(422, str(exc))
