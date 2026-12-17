"""The one place Plotly figures are styled."""
import json
from html import escape

import plotly.graph_objects as go

# Validated as a pair for color-blind readers.
COLOR = "#0a7d55"
SECOND_COLOR = "#8a4fd0"
_GRID = {"gridcolor": "#e1e8e5", "zerolinecolor": "#9db0a8", "automargin": True}
_CATEGORY = {"type": "category", "automargin": True, "showgrid": False}


def safe_labels(labels: list[str]) -> list[str]:
    """Plotly renders some HTML in labels, and these come from an uploaded file."""
    return [escape(label) for label in labels]


def make_chart(
    chart_id: str,
    title: str,
    traces: list,
    table: list[tuple[str, float]],
    *,
    horizontal: bool = False,
    note: str | None = None,
) -> dict:
    """Wrap traces in the shared layout, with the same numbers available as a table."""
    figure = go.Figure(traces)
    values = {**_GRID, "rangemode": "tozero"}
    figure.update_layout(
        template="none",
        margin={"l": 70, "r": 20, "t": 10, "b": 50},
        height=320,
        bargap=0.3,
        showlegend=len(traces) > 1,
        legend={"orientation": "h", "y": 1.15},
        xaxis={**_GRID} if horizontal else _CATEGORY,
        # Largest bar on top.
        yaxis={**_CATEGORY, "autorange": "reversed"} if horizontal else values,
    )
    return {
        "id": chart_id,
        "title": title,
        "note": note,
        "figure": json.loads(figure.to_json()),
        "table": [{"label": label, "value": round(float(value), 2)} for label, value in table],
    }


def line_trace(
    labels: list[str], values: list, *, name: str = "", color: str = COLOR, dash: str = "solid",
    mode: str = "lines+markers",
):
    return go.Scatter(
        x=safe_labels(labels), y=values, name=name, mode=mode,
        line={"color": color, "width": 2, "dash": dash}, marker={"size": 8},
        hovertemplate="%{x}: %{y:,.2f}<extra></extra>",
    )


def bar_trace(labels: list[str], values: list):
    """Horizontal bars, so long names stay readable."""
    return go.Bar(
        x=values, y=safe_labels(labels), orientation="h", marker={"color": COLOR},
        hovertemplate="%{y}: %{x:,.2f}<extra></extra>",
    )
