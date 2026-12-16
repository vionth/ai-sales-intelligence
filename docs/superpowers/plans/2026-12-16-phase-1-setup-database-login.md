# Phase 1: Setup, Database, Login Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A running React + FastAPI + PostgreSQL app where a user can register, log in and see a protected home page.

**Architecture:** One FastAPI backend split into `api`, `services`, `db` and `core`. React talks to it through `/api`, proxied by Vite in development. PostgreSQL runs in Docker and Alembic owns the schema.

**Tech Stack:** Python 3.13, FastAPI, SQLAlchemy 2, Alembic, psycopg 3, pydantic-settings, PyJWT, pwdlib[argon2], pytest; React, TypeScript, Vite, React Router, TanStack Query, Vitest, Testing Library.

**Spec:** `docs/superpowers/specs/2026-12-16-sales-intelligence-design.md`

## Global Constraints

- Root is `D:\codebase\sales-intelligence`.
- **No `git commit` or `git push` without the owner's permission.** Tasks end with tests, not commits.
- Secrets only in `.env` (gitignored). `.env.example` holds names and dummy values.
- Parameterized queries only (SQLAlchemy expressions; no string-built SQL).
- All API routes live under `/api`.
- Only the `users` table in this phase. Other tables arrive with their phases.
- Errors return JSON `{"detail": "<message>"}`. Unhandled errors are logged and return 500 `"Internal server error"`.

## Review Focus

1. Same email with different capitals or spaces: treated as the same account.
2. Two registrations of one email at the same moment: one 201, the other 409, never 500.
3. Token that is expired, tampered with, or belongs to a deleted user: 401.
4. Very long password (over 128 characters): 422, not slow hashing.
5. Backend not running: the login page shows "Cannot reach the server", not a blank screen.

---

### Task 1: Backend skeleton and database

**Files:**
- Create: `docker-compose.yml`, `.env.example`, `.gitignore`
- Create: `backend/requirements.txt`, `backend/app/main.py`, `backend/app/core/config.py`, `backend/app/core/logging.py`, `backend/app/core/errors.py`, `backend/app/db/session.py`, `backend/app/db/models.py`, `backend/alembic.ini`, `backend/app/db/migrations/` (env.py, first revision), `__init__.py` files
- Test: `backend/tests/conftest.py`, `backend/tests/integration/test_health.py`

**Interfaces:**
- Produces:
  - `app.core.config.get_settings() -> Settings` with `database_url: str`, `jwt_secret: str` (min 32 chars, no default), `jwt_expire_minutes: int = 60`
  - `app.db.session.get_db() -> Iterator[Session]`
  - `app.db.models.Base`, `User(id: int, email: str unique not null, password_hash: str not null, created_at: datetime with time zone)`
  - `app.main.app: FastAPI`, with `GET /api/health -> {"status": "ok"}` (runs `SELECT 1` through SQLAlchemy)
  - pytest fixture `client: TestClient` against database `sales_test`, tables emptied between tests

- [ ] **Step 1:** Create `docker-compose.yml`: service `db`, image `postgres:17`, host port `5433`, database `sales`, a named volume, and an init script or `POSTGRES_DB` plus `createdb` so `sales_test` also exists.
- [ ] **Step 2:** Create `.env.example`, `.gitignore` (`.env`, `.venv`, `node_modules`, `dist`, `__pycache__`), `requirements.txt` with pinned versions; create `backend/.venv` and install.
- [ ] **Step 3: Write the failing test**

```python
def test_health_reports_ok(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
```

- [ ] **Step 4:** Run `pytest tests/integration/test_health.py -v` in `backend`. Expected: FAIL (`app.main` missing).
- [ ] **Step 5:** Implement config, logging, error handler, session, models, app and the first Alembic revision. `conftest.py` builds the test schema with `alembic upgrade head`, so the migration is tested too.
- [ ] **Step 6:** Run `docker compose up -d db`, then the test. Expected: PASS.

### Task 2: Register, login, current user

**Files:**
- Create: `backend/app/core/security.py`, `backend/app/services/auth.py`, `backend/app/api/auth.py`, `backend/app/api/deps.py`, `backend/app/api/schemas.py`
- Modify: `backend/app/main.py` (include the router)
- Test: `backend/tests/unit/test_security.py`, `backend/tests/integration/test_auth.py`

**Interfaces:**
- Consumes: `get_db`, `get_settings`, `User`, `client`
- Produces:
  - `hash_password(password: str) -> str`, `verify_password(password: str, password_hash: str) -> bool`
  - `create_token(user_id: int) -> str` (HS256, `sub`, `exp`), `read_token(token: str) -> int | None`
  - `register_user(db, email: str, password: str) -> User` (raises `EmailTaken`), `authenticate(db, email: str, password: str) -> User | None`
  - `get_current_user(...) -> User` dependency (Bearer token; 401 otherwise). Every later phase uses it to scope data by owner.
  - `POST /api/auth/register` JSON `{email, password}` -> 201 `{id, email}`; 409 `"Email already registered"`; 422 for password shorter than 8 or longer than 128
  - `POST /api/auth/login` JSON `{email, password}` -> 200 `{access_token, token_type: "bearer"}`; 401 `"Wrong email or password"` for both unknown email and wrong password
  - `GET /api/auth/me` -> 200 `{id, email}`

- [ ] **Step 1: Write the failing tests**

```python
CREDS = {"email": "asha@example.com", "password": "correct-horse-1"}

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

def test_wrong_password_and_unknown_email_look_the_same(client):
    client.post("/api/auth/register", json=CREDS)
    wrong = client.post("/api/auth/login", json={**CREDS, "password": "wrong-password"})
    unknown = client.post("/api/auth/login", json={**CREDS, "email": "no@example.com"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()

@pytest.mark.parametrize("token", ["garbage", expired_token(1), create_token(999999)])
def test_bad_tokens_are_rejected(client, token):
    r = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401
```

`expired_token(user_id)` is a helper in the test file that signs `exp` one minute in the past. `test_security.py` asserts the hash differs from the password and `verify_password` is true for the right one and false for a wrong one.

- [ ] **Step 2:** Run `pytest -v`. Expected: the new tests FAIL.
- [ ] **Step 3:** Implement. Normalise email with `strip().lower()` in one place; catch `IntegrityError` in `register_user` and raise `EmailTaken`.
- [ ] **Step 4:** Run `pytest -v`. Expected: all PASS.

### Task 3: React app with login

**Files:**
- Create: `frontend/` (Vite `react-ts` template, demo assets removed), `frontend/src/api/client.ts`, `frontend/src/auth/AuthContext.tsx`, `frontend/src/pages/LoginPage.tsx`, `frontend/src/pages/RegisterPage.tsx`, `frontend/src/pages/HomePage.tsx`, `frontend/src/components/AuthForm.tsx`, `frontend/src/components/ProtectedRoute.tsx`, `README.md`
- Modify: `frontend/vite.config.ts` (proxy `/api` to `http://localhost:8000`, Vitest with jsdom)
- Test: `frontend/src/api/client.test.ts`, `frontend/src/App.test.tsx`

**Interfaces:**
- Consumes: the three auth endpoints from Task 2
- Produces:
  - `apiFetch<T>(path: string, options?: RequestInit): Promise<T>`, adds the bearer token, throws `ApiError(status: number, message: string)`
  - `useAuth(): { user, login(email, password), register(email, password), logout() }`
  - `AuthForm` shared by the login and register pages

- [ ] **Step 1: Write the failing tests**, with `fetch` stubbed:
  - `client.test.ts`: a rejected `fetch` throws `ApiError` with message `"Cannot reach the server"`; a 409 response throws with the server's `detail`.
  - `App.test.tsx`: opening `/` with no token shows the "Log in" heading; a successful login shows the user's email on the home page; a failed `fetch` shows "Cannot reach the server"; a 401 from `/api/auth/me` clears the stored token and shows "Log in".
- [ ] **Step 2:** Run `npm test -- --run` in `frontend`. Expected: FAIL.
- [ ] **Step 3:** Implement. Keep the token in `localStorage`; register logs the user in afterwards. Use the `frontend-design` skill for the look.
- [ ] **Step 4:** Run `npm test -- --run`, then `npm run build`. Expected: PASS and a clean build.
- [ ] **Step 5:** Write `README.md`: what the project is, prerequisites, and the run and test commands.
- [ ] **Step 6:** Start database, backend and frontend; register and log in once in a real browser.
