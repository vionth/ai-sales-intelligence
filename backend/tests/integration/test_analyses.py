from datetime import date, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.db.session import get_engine
from app.services import analyses
from tests.integration.test_datasets import upload

DAILY = b"Date,Total\n" + b"".join(
    f"{date(2026, 1, 1) + timedelta(days=n)},{100 + n % 7 * 10}\n".encode() for n in range(40)
)


def imported(client, headers, data=DAILY) -> str:
    dataset_id = upload(client, headers, data=data).json()["id"]
    url = f"/api/datasets/{dataset_id}"
    mapping = {"mapping": {"order_date": "Date", "amount": "Total"}}
    assert client.post(f"{url}/mapping", headers=headers, json=mapping).status_code == 200
    return url


def test_forecast_runs_and_is_kept(client, sign_in):
    headers = sign_in()
    url = imported(client, headers)
    assert client.get(f"{url}/analyses/forecast", headers=headers).json() is None
    r = client.post(f"{url}/analyses/forecast", headers=headers)
    assert r.status_code == 201
    assert r.json()["report"]["charts"][0]["id"] == "forecast"
    assert client.get(f"{url}/analyses/forecast", headers=headers).json() == r.json()


def test_importing_again_discards_old_results(client, sign_in):
    headers = sign_in()
    url = imported(client, headers)
    client.post(f"{url}/analyses/forecast", headers=headers)
    mapping = {"mapping": {"order_date": "Date", "amount": "Total"}}
    client.post(f"{url}/mapping", headers=headers, json=mapping)
    assert client.get(f"{url}/analyses/forecast", headers=headers).json() is None


def test_too_little_data_is_explained(client, sign_in):
    headers = sign_in()
    url = imported(client, headers, b"Date,Total\n2026-01-01,5\n2026-01-03,5\n")
    r = client.post(f"{url}/analyses/forecast", headers=headers)
    assert r.status_code == 422
    assert "history" in r.json()["detail"]


def test_unknown_analysis_and_unimported_data(client, sign_in):
    headers = sign_in()
    url = imported(client, headers)
    assert client.post(f"{url}/analyses/astrology", headers=headers).status_code == 404
    fresh = upload(client, headers, data=DAILY).json()["id"]
    assert client.post(f"/api/datasets/{fresh}/analyses/forecast", headers=headers).status_code == 409


@pytest.mark.parametrize("method", ["get", "post"])
def test_analyses_are_private(client, sign_in, method):
    owner, other = sign_in(), sign_in("ravi@example.com")
    url = imported(client, owner)
    client.post(f"{url}/analyses/forecast", headers=owner)
    assert getattr(client, method)(f"{url}/analyses/forecast", headers=other).status_code == 404


def test_data_cannot_be_replaced_while_an_analysis_runs(client, sign_in, monkeypatch):
    headers = sign_in()
    url = imported(client, headers)

    def try_to_lock(rows):
        with get_engine().connect() as other, pytest.raises(OperationalError):
            other.execute(text("SELECT id FROM datasets FOR UPDATE NOWAIT"))
        return {"metrics": {}, "report": {"summary": [], "charts": [], "tables": []}}

    monkeypatch.setitem(analyses.ANALYSES, "forecast", try_to_lock)
    assert client.post(f"{url}/analyses/forecast", headers=headers).status_code == 201
