import os
from pathlib import Path

import pytest
from dotenv import dotenv_values
from sqlalchemy.engine import make_url

BACKEND = Path(__file__).resolve().parents[1]
env = {**dotenv_values(BACKEND.parent / ".env"), **os.environ}
# Tests only ever touch the test database, never the development one.
os.environ["DATABASE_URL"] = env["TEST_DATABASE_URL"]
os.environ["JWT_SECRET"] = env["JWT_SECRET"]
test_database = make_url(env["TEST_DATABASE_URL"]).database
os.environ["AI_DATABASE_URL"] = make_url(env["AI_DATABASE_URL"]).set(database=test_database).render_as_string(False)


@pytest.fixture(scope="session")
def schema():
    from alembic import command
    from alembic.config import Config

    command.upgrade(Config(str(BACKEND / "alembic.ini")), "head")


@pytest.fixture
def client(schema):
    from fastapi.testclient import TestClient
    from sqlalchemy import text

    from app.core.rate_limit import reset_limits
    from app.db.session import get_engine
    from app.main import app

    reset_limits()

    with get_engine().begin() as conn:
        conn.execute(text("TRUNCATE users RESTART IDENTITY CASCADE"))
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def sign_in(client):
    def _sign_in(email: str = "asha@example.com") -> dict[str, str]:
        creds = {"email": email, "password": "correct-horse-1"}
        client.post("/api/auth/register", json=creds)
        token = client.post("/api/auth/login", json=creds).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return _sign_in
