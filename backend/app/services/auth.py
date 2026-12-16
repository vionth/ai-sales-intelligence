from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.db.models import User

# Checked when the email is unknown, so both failures take the same time.
_DUMMY_HASH = hash_password("no-such-user")


class EmailTaken(Exception):
    pass


def find_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def register_user(db: Session, email: str, password: str) -> User:
    if find_by_email(db, email):
        raise EmailTaken
    user = User(email=email, password_hash=hash_password(password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise EmailTaken from exc
    return user


def authenticate(db: Session, email: str, password: str) -> User | None:
    user = find_by_email(db, email)
    valid = verify_password(password, user.password_hash if user else _DUMMY_HASH)
    return user if valid else None
