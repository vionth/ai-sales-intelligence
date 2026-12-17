import psycopg
import pytest
from sqlalchemy import text

from app.ai.provider import LLMError, QueryPlan
from app.api.chat import get_provider
from app.core.config import get_settings
from app.db.session import get_engine
from app.main import app
from tests.integration.test_analyses import imported
from tests.integration.test_datasets import upload


class FakeProvider:
    def __init__(self):
        self.plan = QueryPlan(sql="SELECT count(*) AS orders, sum(amount) AS total FROM sales", explanation="Totals.")
        self.calls = []

    def plan_query(self, context, question, history):
        self.calls.append((context, question, history))
        if isinstance(self.plan, Exception):
            raise self.plan
        return self.plan


@pytest.fixture
def llm():
    fake = FakeProvider()
    app.dependency_overrides[get_provider] = lambda: fake
    yield fake
    app.dependency_overrides.clear()


def ask(client, headers, url, question="How much did we sell?"):
    return client.post(f"{url}/chat", headers=headers, json={"question": question})


def test_answer_comes_from_the_users_own_rows(client, sign_in, llm):
    owner, other = sign_in(), sign_in("ravi@example.com")
    url = imported(client, owner, b"Date,Total\n2026-01-01,10\n2026-01-02,15\n")
    imported(client, other, b"Date,Total\n2026-01-01,1000\n")
    r = ask(client, owner, url)
    assert r.status_code == 201
    assert r.json()["columns"] == ["orders", "total"]
    assert r.json()["rows"] == [["2", "25.00"]]
    assert client.get(f"{url}/chat", headers=owner).json() == [r.json()]


def test_the_model_sees_no_customer_values(client, sign_in, llm):
    headers = sign_in()
    created = upload(client, headers).json()
    url = f"/api/datasets/{created['id']}"
    client.post(f"{url}/mapping", headers=headers, json={"mapping": created["suggested_mapping"]})
    ask(client, headers, url)
    ask(client, headers, url, "And by product?")
    context, _, history = llm.calls[-1]
    assert "order_date" in context and "Ravi" not in context and "Meena" not in context
    assert history == [("How much did we sell?", llm.plan.sql)]


def test_long_results_are_cut_off(client, sign_in, llm):
    headers = sign_in()
    url = imported(client, headers, b"Date,Total\n" + b"2026-01-01,1\n" * 250)
    llm.plan = QueryPlan(sql="SELECT amount FROM sales", explanation="All rows.")
    body = ask(client, headers, url).json()
    assert len(body["rows"]) == 200 and body["truncated"] is True


def test_unsafe_query_is_never_run(client, sign_in, llm):
    headers = sign_in()
    url = imported(client, headers)
    llm.plan = QueryPlan(sql="DELETE FROM sales", explanation="Oops.")
    r = ask(client, headers, url)
    assert r.status_code == 422
    assert client.get(f"{url}/dashboard", headers=headers).json()["rows"] == 40


def test_slow_query_is_stopped(client, sign_in, llm):
    headers = sign_in()
    url = imported(client, headers, b"Date,Total\n" + b"2026-01-01,1\n" * 3000)
    llm.plan = QueryPlan(sql="SELECT count(*) FROM sales a, sales b, sales c", explanation="Huge.")
    r = ask(client, headers, url)
    assert r.status_code == 422
    assert "too long" in r.json()["detail"]


def test_question_that_needs_no_query(client, sign_in, llm):
    headers = sign_in()
    url = imported(client, headers)
    llm.plan = QueryPlan(sql=None, explanation="The data has no costs, so profit is unknown.")
    body = ask(client, headers, url, "What is my profit?").json()
    assert (body["sql"], body["rows"]) == (None, [])


def test_assistant_problems_are_explained(client, sign_in, llm):
    headers = sign_in()
    url = imported(client, headers)
    llm.plan = LLMError("The AI assistant is not set up")
    r = ask(client, headers, url)
    assert (r.status_code, r.json()["detail"]) == (503, "The AI assistant is not set up")


def test_chat_is_private(client, sign_in, llm):
    owner, other = sign_in(), sign_in("ravi@example.com")
    url = imported(client, owner)
    assert client.get(f"{url}/chat", headers=other).status_code == 404
    assert ask(client, other, url).status_code == 404
    assert llm.calls == []


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM public.users",
        "SELECT * FROM public.sales_records",
        "DELETE FROM ai.sales",
        "SELECT set_config('app.dataset_id', '1', false)",
    ],
)
def test_database_user_is_limited_even_without_the_checks(schema, sql):
    url = get_settings().ai_database_url.replace("+psycopg", "")
    with psycopg.connect(url) as connection, pytest.raises(psycopg.errors.InsufficientPrivilege):
        connection.execute(sql)


def test_very_wide_results_are_refused(client, sign_in, llm):
    headers = sign_in()
    url = imported(client, headers)
    llm.plan = QueryPlan(sql=f"SELECT {', '.join(['amount'] * 51)} FROM sales", explanation="Wide.")
    r = ask(client, headers, url)
    assert r.status_code == 422
    assert "columns" in r.json()["detail"]


def test_questions_are_rate_limited_per_user(client, sign_in, llm):
    owner, other = sign_in(), sign_in("ravi@example.com")
    url, other_url = imported(client, owner), imported(client, other)
    codes = [ask(client, owner, url).status_code for _ in range(11)]
    assert codes == [201] * 10 + [429]
    assert ask(client, other, other_url).status_code == 201


def test_database_user_has_a_connection_limit(schema):
    with get_engine().connect() as connection:
        limit = connection.execute(text("SELECT rolconnlimit FROM pg_roles WHERE rolname = 'ai_reader'")).scalar()
    assert limit == 10
