from datetime import date

import pandas as pd
import pytest

from app.analytics.cleaning import CleaningError, clean, suggest_mapping

MAPPING = {"order_date": "Date", "amount": "Total"}


def table(*rows, columns=("Date", "Total")):
    return pd.DataFrame(rows, columns=list(columns))


def test_suggests_mapping_from_common_headers():
    assert suggest_mapping(["Order ID", "Order Date", "Customer Name", "Sales", "Qty", "Colour"]) == {
        "order_id": "Order ID",
        "order_date": "Order Date",
        "customer_id": "Customer Name",
        "amount": "Sales",
        "quantity": "Qty",
    }


@pytest.mark.parametrize("order,expected", [("dmy", date(2026, 1, 5)), ("mdy", date(2026, 5, 1))])
def test_date_order_applies_only_to_ambiguous_dates(order, expected):
    rows, _ = clean(table(["05/01/2026", "1"], ["2026-01-05", "1"]), MAPPING, order)
    assert list(rows["order_date"]) == [expected, date(2026, 1, 5)]


def test_reads_money_and_counts_what_is_not_a_number():
    rows, summary = clean(
        table(["2026-01-05", "₹1,23,456.50"], ["2026-01-05", "(20)"], ["2026-01-05", "N/A"]),
        MAPPING,
    )
    assert list(rows["amount"]) == [123456.50, -20.0]
    assert summary["removed"]["bad_amount"] == 1
    assert summary["negative_amounts"] == 1


def test_counts_what_it_removes():
    rows, summary = clean(table(["2026-01-05", "10"], ["", ""], ["31/02/2026", "10"]), MAPPING)
    assert summary["rows_read"] == 3
    assert summary["rows_imported"] == len(rows) == 1
    assert summary["removed"] == {"empty": 1, "total_row": 0, "duplicate": 0, "bad_date": 1, "bad_amount": 0}


def test_duplicates_are_removed_only_with_an_order_id():
    frame = table(["1", "2026-01-05", "10"], ["1", "2026-01-05", "10"], columns=("No", "Date", "Total"))
    kept, summary = clean(frame, MAPPING)
    assert len(kept) == 2 and summary["duplicates_kept"] == 1
    removed, summary = clean(frame, {**MAPPING, "order_id": "No"})
    assert len(removed) == 1 and summary["removed"]["duplicate"] == 1


def test_computes_amount_from_quantity_and_price():
    frame = table(["2026-01-05", "3", "2.5"], columns=("Date", "Qty", "Price"))
    rows, _ = clean(frame, {"order_date": "Date", "quantity": "Qty", "unit_price": "Price"})
    assert rows.iloc[0]["amount"] == 7.5


def test_blank_text_becomes_none():
    frame = table(["2026-01-05", "1", "  "], columns=("Date", "Total", "Who"))
    rows, _ = clean(frame, {**MAPPING, "customer_id": "Who"})
    assert rows.iloc[0]["customer_id"] is None


@pytest.mark.parametrize(
    "mapping",
    [
        {"amount": "Total"},
        {"order_date": "Date"},
        {**MAPPING, "region": "Nope"},
        {**MAPPING, "colour": "Total"},
    ],
    ids=["no-date", "no-amount", "unknown-column", "unknown-field"],
)
def test_rejects_bad_mapping(mapping):
    with pytest.raises(CleaningError):
        clean(table(["2026-01-05", "1"]), mapping)


def test_rejects_a_file_with_no_usable_rows():
    with pytest.raises(CleaningError):
        clean(table(["nonsense", "1"]), MAPPING)


@pytest.mark.parametrize("value", ["12,50", "1,23", "12,345,67", "1.234,56", "1.234.567"])
def test_rejects_a_column_written_with_decimal_commas(value):
    with pytest.raises(CleaningError, match="Total"):
        clean(table(["2026-01-05", "10.50"], ["2026-01-05", value]), MAPPING)


def test_rejects_money_that_could_be_dotted_thousands():
    with pytest.raises(CleaningError, match="Total"):
        clean(table(["2026-01-05", "1.234"], ["2026-01-05", "980"]), MAPPING)


def test_reads_western_and_indian_grouping():
    rows, _ = clean(table(["2026-01-05", "1,234,567"], ["2026-01-05", "12,34,567.5"]), MAPPING)
    assert list(rows["amount"]) == [1234567.0, 1234567.5]


@pytest.mark.parametrize("chosen,dates", [("dmy", ["1/5/2026", "1/13/2026"]), ("mdy", ["5/1/2026", "13/1/2026"])])
def test_rejects_the_wrong_date_order(chosen, dates):
    with pytest.raises(CleaningError, match="first"):
        clean(table(*[[d, "1"] for d in dates]), MAPPING, chosen)


def test_one_impossible_date_among_many_is_just_a_bad_row():
    frame = table(["25/01/2026", "1"], ["26/01/2026", "1"], ["01/13/2026", "1"])
    _, summary = clean(frame, MAPPING)
    assert summary["removed"]["bad_date"] == 1


@pytest.mark.parametrize("amount", ["999999999999.999", 999999999999.999])
def test_amount_that_would_round_past_the_column_is_rejected(amount):
    _, summary = clean(table(["2026-01-05", amount], ["2026-01-05", "1"]), MAPPING)
    assert summary["removed"]["bad_amount"] == 1


ITEM = {**MAPPING, "product": "Item"}


@pytest.mark.parametrize("label", ["Total", "GRAND TOTAL:", "Sub-total", "subtotal"])
def test_total_rows_are_not_counted_as_sales(label):
    frame = table(["2026-01-05", "10", "Pen"], ["2026-01-05", "10", label], columns=("Date", "Total", "Item"))
    rows, summary = clean(frame, ITEM)
    assert list(rows["amount"]) == [10.0]
    assert summary["removed"]["total_row"] == 1
    assert summary["removed"]["bad_date"] == 0


@pytest.mark.parametrize(
    "footer",
    [["2026-01-05 Total", "10", ""], ["", "10", "Pen Total"]],
    ids=["by-date", "by-product"],
)
def test_excel_group_subtotals_are_not_counted_as_sales(footer):
    frame = table(["2026-01-05", "10", "Pen"], footer, columns=("Date", "Total", "Item"))
    rows, summary = clean(frame, ITEM)
    assert list(rows["amount"]) == [10.0]
    assert summary["removed"]["total_row"] == 1


@pytest.mark.parametrize(
    "mapping,row",
    [
        ({**MAPPING, "product": "Item"}, ["2026-01-05", "10", "Colgate Total", ""]),
        ({**MAPPING, "product": "Item", "order_id": "No"}, ["2026-01-05", "10", "TOTAL", "7"]),
        (MAPPING, ["2026-01-05", "10", "Total", ""]),
        ({**MAPPING, "product": "Item"}, ["2026-01-05", "10", "Total Care Shampoo", ""]),
    ],
    ids=["name-ends-in-total", "has-an-order-id", "unmapped-column", "name-starts-with-total"],
)
def test_real_sales_that_mention_total_are_kept(mapping, row):
    rows, _ = clean(table(row, columns=("Date", "Total", "Item", "No")), mapping)
    assert len(rows) == 1


@pytest.mark.parametrize("bad", ["0202-01-05", "9999-12-31", "05/01/2099", "2026-01-05 approx"])
def test_impossible_years_and_trailing_text_are_bad_dates(bad):
    _, summary = clean(table(["2026-01-05 14:30", "1"], [bad, "1"]), MAPPING)
    assert summary["removed"]["bad_date"] == 1
