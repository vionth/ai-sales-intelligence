import io

from openpyxl import load_workbook
from pypdf import PdfReader

from app.analytics.export import Section, to_excel, to_pdf

CHART = {"title": "Top products", "table": [{"label": "=HYPERLINK(1)", "value": 1500.5}, {"label": "Pen", "value": -3}]}
SECTION = Section(
    title="Dashboard: with [odd] / characters and a very long name",
    summary=["Revenue <b>is</b> & stays"],
    tables=[{"title": "Figures", "columns": ["Name", "Amount", "Code"],
             "rows": [["=1+1", "1,234.50", "00123"], ["bad\x07char", "-20.00", "@x"]]}],
    charts=[CHART],
)


def test_excel_keeps_uploaded_text_as_text_and_money_as_numbers():
    book = load_workbook(io.BytesIO(to_excel([SECTION, SECTION])))
    assert len(set(book.sheetnames)) == 2
    cells = [cell for row in book.worksheets[0].iter_rows() for cell in row if cell.value is not None]
    assert not [c for c in cells if c.data_type == "f"]
    values = [c.value for c in cells]
    assert {"=1+1", "=HYPERLINK(1)", "00123", "badchar", 1234.5, -20.0, 1500.5} <= set(values)


def test_pdf_contains_the_text_as_written():
    text = "".join(page.extract_text() for page in PdfReader(io.BytesIO(to_pdf("sales.csv", [SECTION]))).pages)
    for expected in ("sales.csv", "Revenue <b>is</b> & stays", "1,234.50", "00123", "Top products"):
        assert expected in text


def test_pdf_handles_long_tables_charts_and_values():
    long = Section(
        title="Long",
        tables=[{"title": "Rows", "columns": ["A"] * 6, "rows": [["x" * 200] * 6 for _ in range(300)]}],
        charts=[{"title": "Days", "table": [{"label": f"d{n}", "value": n} for n in range(800)]},
                {"title": "Empty", "table": []}, {"title": "Zeros", "table": [{"label": "a", "value": 0}]}],
    )
    assert len(PdfReader(io.BytesIO(to_pdf("x", [long]))).pages) > 3


def test_pdf_chart_labels_are_not_cut_short():
    name = "Segment B: not recent, infrequent, low spend"
    section = Section(title="S", charts=[{"title": "T", "table": [{"label": name, "value": 1}]}])
    assert name in PdfReader(io.BytesIO(to_pdf("x", [section]))).pages[0].extract_text()
