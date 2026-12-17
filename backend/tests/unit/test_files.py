import io
from datetime import datetime

import pytest
from openpyxl import Workbook

from app.analytics.files import FileError, read_table


def test_reads_csv_keeping_text_as_written():
    frame = read_table("s.csv", b"id,amount\n00123,10\n")
    assert frame.to_dict("records") == [{"id": "00123", "amount": "10"}]


def test_reads_semicolon_and_non_utf8_csv():
    frame = read_table("s.csv", "name;amount\nCafé;5\n".encode("cp1252"))
    assert frame.to_dict("records") == [{"name": "Café", "amount": "5"}]


def test_reads_excel():
    book = Workbook()
    book.active.append(["date", "amount"])
    book.active.append([datetime(2026, 1, 5), 12.5])
    buffer = io.BytesIO()
    book.save(buffer)
    frame = read_table("s.xlsx", buffer.getvalue())
    assert frame.iloc[0]["date"] == datetime(2026, 1, 5)


@pytest.mark.parametrize(
    "name,data",
    [
        ("s.pdf", b"x"),
        ("s.csv", b""),
        ("s.csv", b"a,b\n"),
        ("s.xlsx", b"not a workbook"),
        ("s.csv", b"a,a\n1,2\n"),
    ],
    ids=["type", "empty", "header-only", "corrupt", "duplicate-headers"],
)
def test_rejects_unusable_files(name, data):
    with pytest.raises(FileError):
        read_table(name, data)


def test_rejects_too_many_rows(monkeypatch):
    monkeypatch.setattr("app.analytics.files.MAX_ROWS", 2)
    with pytest.raises(FileError):
        read_table("s.csv", b"a,b\n1,2\n1,2\n1,2\n")


def test_reads_utf16_text_and_rejects_binary():
    frame = read_table("s.csv", "a\tb\n1\t2\n".encode("utf-16"))
    assert frame.to_dict("records") == [{"a": "1", "b": "2"}]
    with pytest.raises(FileError):
        read_table("s.csv", b"a,b\n1,\x002\n")


def test_trailing_commas_do_not_shift_columns():
    frame = read_table("s.csv", b"date,amount\n2026-01-05,100,\n")
    assert frame.to_dict("records") == [{"date": "2026-01-05", "amount": "100"}]


def test_a_row_with_extra_values_is_reported_not_truncated():
    with pytest.raises(FileError, match="Row 2"):
        read_table("s.csv", b"date,amount\n2026-01-05,1,200\n")


def test_rejects_too_many_columns():
    book = Workbook()
    book.active.append([f"c{n}" for n in range(201)])
    book.active.append([1] * 201)
    buffer = io.BytesIO()
    book.save(buffer)
    with pytest.raises(FileError, match="columns"):
        read_table("s.xlsx", buffer.getvalue())


def test_rejects_a_workbook_that_unpacks_too_large(monkeypatch):
    monkeypatch.setattr("app.analytics.files.MAX_UNPACKED_BYTES", 100)
    book = Workbook()
    book.active.append(["a"])
    buffer = io.BytesIO()
    book.save(buffer)
    with pytest.raises(FileError, match="large"):
        read_table("s.xlsx", buffer.getvalue())
