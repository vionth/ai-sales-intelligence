import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import SalesRecord
from app.db.session import get_engine

CSV = b"""Order ID,Order Date,Customer,Product,Sales
1,05/01/2026,Ravi,Pen,"1,200.50"
2,06/01/2026,Meena,Book,300
3,bad,Meena,Book,300
"""


def upload(client, headers, data=CSV, name="sales.csv"):
    return client.post("/api/datasets", headers=headers, files={"file": (name, data, "text/csv")})


def stored_rows() -> int:
    with Session(get_engine()) as db:
        return db.scalar(select(func.count()).select_from(SalesRecord))


def test_upload_returns_columns_preview_and_suggestion(client, sign_in):
    r = upload(client, sign_in())
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "uploaded"
    assert body["columns"] == ["Order ID", "Order Date", "Customer", "Product", "Sales"]
    assert body["preview"][0]["Sales"] == "1,200.50"
    assert body["suggested_mapping"]["amount"] == "Sales"
    assert body["row_count"] == 3


def test_mapping_imports_clean_rows_and_can_be_redone(client, sign_in):
    headers = sign_in()
    created = upload(client, headers).json()
    url = f"/api/datasets/{created['id']}/mapping"
    for _ in range(2):
        r = client.post(url, headers=headers, json={"mapping": created["suggested_mapping"]})
        assert r.status_code == 200
        assert r.json()["status"] == "ready"
        assert r.json()["summary"]["rows_imported"] == 2
        assert r.json()["summary"]["removed"]["bad_date"] == 1
        assert stored_rows() == 2


def test_missing_customer_column_switches_modules_off(client, sign_in):
    headers = sign_in()
    dataset_id = upload(client, headers).json()["id"]
    r = client.post(
        f"/api/datasets/{dataset_id}/mapping",
        headers=headers,
        json={"mapping": {"order_date": "Order Date", "amount": "Sales"}},
    )
    assert set(r.json()["unavailable"]) == {"segmentation", "churn", "product analysis"}


def test_failed_remap_keeps_the_imported_rows(client, sign_in):
    headers = sign_in()
    created = upload(client, headers).json()
    url = f"/api/datasets/{created['id']}/mapping"
    client.post(url, headers=headers, json={"mapping": created["suggested_mapping"]})
    r = client.post(url, headers=headers, json={"mapping": {"order_date": "Product", "amount": "Sales"}})
    assert r.status_code == 422
    assert stored_rows() == 2
    assert client.get(f"/api/datasets/{created['id']}", headers=headers).json()["status"] == "ready"


def test_bad_file_is_422_with_a_message(client, sign_in):
    r = upload(client, sign_in(), data=b"junk", name="notes.pdf")
    assert r.status_code == 422
    assert r.json() == {"detail": "Upload a .csv or .xlsx file"}


def test_oversized_file_is_rejected(client, sign_in, monkeypatch):
    monkeypatch.setattr("app.api.datasets.MAX_BYTES", 10)
    assert upload(client, sign_in()).status_code == 413


def test_other_users_cannot_see_or_map_a_dataset(client, sign_in):
    owner, other = sign_in(), sign_in("ravi@example.com")
    dataset_id = upload(client, owner).json()["id"]
    assert client.get("/api/datasets", headers=other).json() == []
    assert client.get(f"/api/datasets/{dataset_id}", headers=other).status_code == 404
    mapping = {"mapping": {"order_date": "Order Date", "amount": "Sales"}}
    r = client.post(f"/api/datasets/{dataset_id}/mapping", headers=other, json=mapping)
    assert r.status_code == 404
    assert [d["id"] for d in client.get("/api/datasets", headers=owner).json()] == [dataset_id]


def test_datasets_need_a_login(client):
    assert client.get("/api/datasets").status_code == 401


def test_unmapped_columns_are_stored_as_null(client, sign_in):
    headers = sign_in()
    dataset_id = upload(client, headers).json()["id"]
    mapping = {"mapping": {"order_date": "Order Date", "amount": "Sales"}}
    client.post(f"/api/datasets/{dataset_id}/mapping", headers=headers, json=mapping)
    with Session(get_engine()) as db:
        record = db.scalars(select(SalesRecord)).first()
    assert (record.order_id, record.customer_id, record.product) == (None, None, None)
    assert (record.quantity, record.unit_price) == (None, None)


def test_huge_request_is_refused_before_it_is_read(client, sign_in, monkeypatch):
    headers = sign_in()
    monkeypatch.setattr("app.core.limits.MAX_REQUEST_BYTES", 100)
    r = upload(client, headers)
    assert r.status_code == 413
    assert r.json() == {"detail": "The request is too large"}


def test_dashboard_and_charts_use_the_imported_rows(client, sign_in):
    headers = sign_in()
    created = upload(client, headers).json()
    url = f"/api/datasets/{created['id']}"
    assert client.get(f"{url}/dashboard", headers=headers).status_code == 409
    client.post(f"{url}/mapping", headers=headers, json={"mapping": created["suggested_mapping"]})
    kpis = client.get(f"{url}/dashboard", headers=headers).json()
    assert (kpis["revenue"], kpis["orders"], kpis["customers"]) == (1500.5, 2, 2)
    charts = client.get(f"{url}/charts", headers=headers).json()
    assert [c["id"] for c in charts] == ["trend", "product"]


@pytest.mark.parametrize("path", ["dashboard", "charts"])
def test_dashboard_is_private(client, sign_in, path):
    owner, other = sign_in(), sign_in("ravi@example.com")
    dataset_id = upload(client, owner).json()["id"]
    assert client.get(f"/api/datasets/{dataset_id}/{path}", headers=other).status_code == 404
