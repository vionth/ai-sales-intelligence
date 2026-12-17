import io

import pytest
from openpyxl import load_workbook

from tests.integration.test_analyses import imported


@pytest.mark.parametrize(
    "kind,start,media",
    [("pdf", b"%PDF", "application/pdf"), ("xlsx", b"PK", "spreadsheetml")],
)
def test_report_downloads(client, sign_in, kind, start, media):
    headers = sign_in()
    url = imported(client, headers)
    r = client.get(f"{url}/report?format={kind}", headers=headers)
    assert r.status_code == 200
    assert r.content.startswith(start) and media in r.headers["content-type"]
    assert f".{kind}" in r.headers["content-disposition"]


def test_saved_analyses_are_included(client, sign_in):
    headers = sign_in()
    url = imported(client, headers)
    before = load_workbook(io.BytesIO(client.get(f"{url}/report?format=xlsx", headers=headers).content)).sheetnames
    client.post(f"{url}/analyses/forecast", headers=headers)
    after = load_workbook(io.BytesIO(client.get(f"{url}/report?format=xlsx", headers=headers).content)).sheetnames
    assert before == ["Dashboard"] and after == ["Dashboard", "Sales forecast"]


def test_report_is_private_and_needs_a_known_format(client, sign_in):
    owner, other = sign_in(), sign_in("ravi@example.com")
    url = imported(client, owner)
    assert client.get(f"{url}/report?format=pdf", headers=other).status_code == 404
    assert client.get(f"{url}/report?format=docx", headers=owner).status_code == 422
