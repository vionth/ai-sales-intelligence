from fastapi import Depends, FastAPI
from sqlalchemy import literal, select
from sqlalchemy.orm import Session

from app.api import analyses, auth, chat, datasets, reports
from app.core.errors import register_error_handlers
from app.core.limits import RequestSizeLimit
from app.core.logging import configure_logging
from app.db.session import get_db

configure_logging()
app = FastAPI(title="Sales Intelligence API")
register_error_handlers(app)
app.add_middleware(RequestSizeLimit)
app.include_router(auth.router)
app.include_router(datasets.router)
app.include_router(analyses.router)
app.include_router(chat.router)
app.include_router(reports.router)


@app.get("/api/health")
def health(db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(select(literal(1)))
    return {"status": "ok"}
