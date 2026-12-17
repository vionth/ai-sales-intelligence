from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.core.config import get_settings
from app.core.security import create_token

CREDS = {"email": "asha@example.com", "password": "correct-horse-1"}


def signed_token(user_id: int, secret: str, minutes: int = 5) -> str:
    exp = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    return jwt.encode({"sub": str(user_id), "exp": exp}, secret, algorithm="HS256")


def expired_token(user_id: int) -> str:
    return signed_token(user_id, get_settings().jwt_secret, minutes=-1)


def test_register_login_me(client):
    assert client.post("/api/auth/register", json=CREDS).status_code == 201
    token = client.post("/api/auth/login", json=CREDS).json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == "asha@example.com"


def test_email_is_case_and_space_insensitive(client):
    client.post("/api/auth/register", json=CREDS)
    again = {**CREDS, "email": " Asha@Example.com "}
    assert client.post("/api/auth/register", json=again).status_code == 409
    assert client.post("/api/auth/login", json=again).status_code == 200


def test_duplicate_that_slips_past_the_lookup_is_409(client, monkeypatch):
    client.post("/api/auth/register", json=CREDS)
    monkeypatch.setattr("app.services.auth.find_by_email", lambda db, email: None)
    assert client.post("/api/auth/register", json=CREDS).status_code == 409


@pytest.mark.parametrize("password", ["short", "x" * 129])
def test_password_length_is_enforced(client, password):
    r = client.post("/api/auth/register", json={**CREDS, "password": password})
    assert r.status_code == 422
    assert isinstance(r.json()["detail"], str)


def test_wrong_password_and_unknown_email_look_the_same(client):
    client.post("/api/auth/register", json=CREDS)
    wrong = client.post("/api/auth/login", json={**CREDS, "password": "wrong-password"})
    unknown = client.post("/api/auth/login", json={**CREDS, "email": "no@example.com"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


@pytest.mark.parametrize(
    "make_token",
    [
        lambda user_id: "garbage",
        expired_token,
        lambda user_id: signed_token(user_id, "another-secret-of-at-least-32-characters"),
        lambda user_id: create_token(user_id + 1),
    ],
    ids=["garbage", "expired", "wrong-secret", "deleted-user"],
)
def test_bad_tokens_are_rejected(client, make_token):
    user_id = client.post("/api/auth/register", json=CREDS).json()["id"]
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {make_token(user_id)}"})
    assert r.status_code == 401


def test_missing_token_is_rejected(client):
    assert client.get("/api/auth/me").status_code == 401


def test_password_guessing_is_slowed_down(client):
    client.post("/api/auth/register", json=CREDS)
    wrong = {**CREDS, "password": "wrong-password"}
    codes = [client.post("/api/auth/login", json=wrong).status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]
    assert client.post("/api/auth/login", json={**CREDS, "email": "other@example.com"}).status_code == 401
