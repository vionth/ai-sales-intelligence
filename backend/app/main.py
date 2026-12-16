from fastapi import Depends, FastAPI
from sqlalchemy import literal, select
from sqlalchemy.orm import Session

from app.api import auth
from app.core.errors import register_error_handlers
from app.core.logging import configure_logging
from app.db.session import get_db

configure_logging()
app = FastAPI(title="Sales Intelligence API")
register_error_handlers(app)
app.include_router(auth.router)


@app.get("/api/health")
def health(db: Session = Depends(get_db)) -> dict[str, str]:
    db.execute(select(literal(1)))
    return {"status": "ok"}
