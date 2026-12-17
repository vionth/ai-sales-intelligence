from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.schemas import LoginRequest, RegisterRequest, TokenOut, UserOut
from app.core.rate_limit import limit
from app.core.security import create_token
from app.db.models import User
from app.db.session import get_db
from app.services import auth

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", status_code=201, response_model=UserOut)
def register(body: RegisterRequest, db: Session = Depends(get_db)) -> User:
    try:
        return auth.register_user(db, body.email, body.password)
    except auth.EmailTaken:
        raise HTTPException(409, "Email already registered")


@router.post("/login", response_model=TokenOut)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenOut:
    # Slows password guessing against one account.
    limit(f"login:{body.email}", allowed=10, seconds=300)
    user = auth.authenticate(db, body.email, body.password)
    if user is None:
        raise HTTPException(401, "Wrong email or password")
    return TokenOut(access_token=create_token(user.id))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user
