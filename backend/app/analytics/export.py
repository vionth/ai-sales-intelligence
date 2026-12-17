"""Turn report sections into a PDF or an Excel workbook."""
import io
import re
from dataclasses import dataclass, field
from xml.sax.saxutils import escape

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font
from reportlab.graphics.charts.barcharts import HorizontalBarChart, VerticalBarChart
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.analytics.charts import COLOR

_MONEY = re.compile(r"-?\d{1,3}(,\d{3})*\.\d{2}")
_WIDTH = A4[0] - 80
_MAX_HORIZONTAL_BARS = 15


@dataclass
class Section:
    title: str
    summary: list[str] = field(default_factory=list)
    tables: list[dict] = field(default_factory=list)
    charts: list[dict] = field(default_factory=list)


def _write(sheet, values: list, *, bold: bool = False) -> None:
    sheet.append([None] * len(values))
    for column, value in enumerate(values, start=1):
        cell = sheet.cell(sheet.max_row, column)
        if isinstance(value, str) and _MONEY.fullmatch(value):
            value = float(value.replace(",", ""))
        if isinstance(value, str):
            cell.value = ILLEGAL_CHARACTERS_RE.sub("", value)
            # Never a formula, whatever the uploaded file put at the start.
            cell.data_type = "s"
        else:
            cell.value = value
            cell.number_format = "#,##0.00"
        if bold:
            cell.font = Font(bold=True)


def to_excel(sections: list[Section]) -> bytes:
    book = Workbook()
    book.remove(book.active)
    for section in sections:
        sheet = book.create_sheet(re.sub(r"[\[\]:*?/\\]", " ", section.title)[:28])
        for line in section.summary:
            _write(sheet, [line])
        blocks = [*section.tables] + [
            {"title": c["title"], "columns": ["Item", "Value"], "rows": [[r["label"], r["value"]] for r in c["table"]]}
            for c in section.charts
            if c["table"]
        ]
        for block in blocks:
            sheet.append([])
            _write(sheet, [block["title"]], bold=True)
            _write(sheet, block["columns"], bold=True)
            for row in block["rows"]:
                _write(sheet, row)
        for letter in "ABCDE":
            sheet.column_dimensions[letter].width = 24
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def _bar_chart(rows: list[dict]) -> Drawing:
    values = [row["value"] for row in rows]
    horizontal = len(rows) <= _MAX_HORIZONTAL_BARS
    height = 30 + 18 * len(rows) if horizontal else 180
    chart = HorizontalBarChart() if horizontal else VerticalBarChart()
    labels = [str(row["label"])[:48] for row in rows]
    # Room on the left for the longest name beside its bar.
    chart.x, chart.y = (min(220, max(90, 5 * max(map(len, labels)))), 20) if horizontal else (50, 20)
    chart.width, chart.height = _WIDTH - chart.x - 10, height - 30
    chart.data = [values[::-1] if horizontal else values]
    chart.bars[0].fillColor = colors.HexColor(COLOR)
    chart.bars[0].strokeColor = None
    chart.valueAxis.valueMin = min(0, *values)
    chart.valueAxis.valueMax = max(0, *values) or 1
    chart.valueAxis.labelTextFormat = lambda v: f"{v:,.0f}"
    step = max(1, len(labels) // 8)
    chart.categoryAxis.categoryNames = (
        labels[::-1] if horizontal else [label if i % step == 0 else "" for i, label in enumerate(labels)]
    )
    chart.categoryAxis.labels.fontSize = chart.valueAxis.labels.fontSize = 7
    if horizontal:
        chart.categoryAxis.labels.dx = -4
    drawing = Drawing(_WIDTH, height)
    drawing.add(chart)
    return drawing


def to_pdf(filename: str, sections: list[Section]) -> bytes:
    styles = getSampleStyleSheet()
    cell = styles["BodyText"].clone("cell", fontSize=8, leading=10, wordWrap="CJK")

    def text(value: object, style) -> Paragraph:
        return Paragraph(escape(ILLEGAL_CHARACTERS_RE.sub("", str(value))), style)

    story = [text(f"Sales report: {filename}", styles["Title"])]
    for section in sections:
        story.append(text(section.title, styles["Heading1"]))
        story += [text(line, styles["BodyText"]) for line in section.summary]
        for chart in section.charts:
            if chart["table"]:
                # A heading must not be left behind on the page before its chart.
                story.append(KeepTogether([text(chart["title"], styles["Heading2"]), _bar_chart(chart["table"])]))
        for table in section.tables:
            story.append(text(table["title"], styles["Heading2"]))
            data = [[text(v, cell) for v in row] for row in [table["columns"], *table["rows"]]]
            grid = Table(data, colWidths=[_WIDTH / len(table["columns"])] * len(table["columns"]), repeatRows=1)
            grid.setStyle(TableStyle([
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#c9d6d0")),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8f0ec")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]))
            story += [grid, Spacer(1, 10)]
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, leftMargin=40, rightMargin=40).build(story)
    return buffer.getvalue()
