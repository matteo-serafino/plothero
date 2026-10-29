"""Plotly-compatible ``make_subplots``: build multi-panel figure grids.

Mirrors ``plotly.subplots.make_subplots`` closely enough that most code
written for it works unchanged after swapping the import to
``from plothero.subplots import make_subplots``. ``make_subplots`` is also
exported by the top-level package, which is the recommended style::

    import plothero as ph

    fig = ph.make_subplots(rows=1, cols=2, subplot_titles=("Raw", "Filtered"))
    fig.add_trace(ph.Scatter(x=t, y=raw, name="raw"), row=1, col=1)
    fig.add_trace(ph.Scatter(x=t, y=filtered, name="filtered"), row=1, col=2)
    fig.update_layout(title="Signal")
    fig.show()

Row 1 is the top row (Plotly convention), and ``row``/``col`` are 1-indexed.
"""

from __future__ import annotations

from typing import Any, Optional, Sequence

from plothero.graph_objects import Figure, _axis_suffix

# Plotly's own defaults: enough gap to read axis labels without eating too
# much plot area as the grid grows.
DEFAULT_HORIZONTAL_SPACING_FACTOR = 0.2
DEFAULT_VERTICAL_SPACING_FACTOR = 0.3


def _normalized_weights(weights: Optional[Sequence[float]], n: int, name: str) -> list[float]:
    if weights is None:
        return [1.0 / n] * n
    if len(weights) != n:
        raise ValueError(f"{name} must have length {n}, got {len(weights)}")
    if any(w <= 0 for w in weights):
        raise ValueError(f"{name} must be all positive, got {list(weights)}")
    total = sum(weights)
    return [w / total for w in weights]


def make_subplots(
    rows: int = 1,
    cols: int = 1,
    shared_xaxes: bool = False,
    shared_yaxes: bool = False,
    horizontal_spacing: Optional[float] = None,
    vertical_spacing: Optional[float] = None,
    column_widths: Optional[Sequence[float]] = None,
    row_heights: Optional[Sequence[float]] = None,
    subplot_titles: Optional[Sequence[Optional[str]]] = None,
    **layout_kwargs: Any,
) -> Figure:
    """Build a ``Figure`` pre-populated with a ``rows`` x ``cols`` axis grid.

    Args:
        rows: Number of subplot rows.
        cols: Number of subplot columns.
        shared_xaxes: If ``True``, every column shares its x-axis range with
            the bottom row's x-axis and hides tick labels on the other rows.
        shared_yaxes: If ``True``, every row shares its y-axis range with
            the leftmost column's y-axis and hides tick labels elsewhere.
        horizontal_spacing: Gap between columns, as a fraction of the figure
            width. Defaults to ``0.2 / cols``, matching Plotly.
        vertical_spacing: Gap between rows, as a fraction of the figure
            height. Defaults to ``0.3 / rows``, matching Plotly.
        column_widths: Relative width of each column (``cols`` values,
            normalized to sum to 1). Defaults to equal widths.
        row_heights: Relative height of each row, top to bottom (``rows``
            values, normalized to sum to 1). Defaults to equal heights.
        subplot_titles: Titles for each cell, in row-major order (row 1 col
            1, row 1 col 2, ..., row 2 col 1, ...). Use ``None``/``""`` for
            a cell without a title. Rendered as layout annotations.
        **layout_kwargs: Passed straight to ``Figure(layout=..., **kwargs)``
            (e.g. ``title=``, magic-underscore kwargs).

    Returns:
        A ``Figure`` with no traces yet. Place traces into specific panels
        with ``fig.add_trace(trace, row=..., col=...)`` (1-indexed) or the
        ``fig.add_scatter(row=..., col=..., ...)`` shortcut.
    """
    if rows < 1 or cols < 1:
        raise ValueError("rows and cols must both be >= 1")

    h_spacing = (
        DEFAULT_HORIZONTAL_SPACING_FACTOR / cols if horizontal_spacing is None else horizontal_spacing
    )
    v_spacing = (
        DEFAULT_VERTICAL_SPACING_FACTOR / rows if vertical_spacing is None else vertical_spacing
    )

    if h_spacing < 0:
        raise ValueError(f"horizontal_spacing must be >= 0, got {h_spacing}")
    if v_spacing < 0:
        raise ValueError(f"vertical_spacing must be >= 0, got {v_spacing}")

    col_weights = _normalized_weights(column_widths, cols, "column_widths")
    row_weights = _normalized_weights(row_heights, rows, "row_heights")

    total_h_spacing = h_spacing * (cols - 1)
    total_v_spacing = v_spacing * (rows - 1)
    if total_h_spacing >= 1:
        raise ValueError("horizontal_spacing is too large for the number of columns")
    if total_v_spacing >= 1:
        raise ValueError("vertical_spacing is too large for the number of rows")

    col_domains: list[tuple[float, float]] = []
    cursor = 0.0
    for w in col_weights:
        width = w * (1 - total_h_spacing)
        col_domains.append((round(cursor, 10), round(cursor + width, 10)))
        cursor += width + h_spacing

    # Row 1 is the top row, but the y-axis domain runs bottom (0) to top (1).
    row_domains: list[tuple[float, float]] = []
    cursor = 1.0
    for w in row_weights:
        height = w * (1 - total_v_spacing)
        row_domains.append((round(cursor - height, 10), round(cursor, 10)))
        cursor -= height + v_spacing

    if subplot_titles is not None and len(subplot_titles) != rows * cols:
        raise ValueError(
            f"subplot_titles must have length rows*cols={rows * cols}, got {len(subplot_titles)}"
        )

    layout: dict = {}
    axis_map: dict[tuple[int, int], tuple[str, str]] = {}
    annotations: list[dict] = []

    for row in range(1, rows + 1):
        y0, y1 = row_domains[row - 1]
        for col in range(1, cols + 1):
            x0, x1 = col_domains[col - 1]
            index = (row - 1) * cols + col
            suffix = _axis_suffix(index)
            xref, yref = f"x{suffix}", f"y{suffix}"

            xaxis_spec: dict = {"domain": [x0, x1], "anchor": yref}
            yaxis_spec: dict = {"domain": [y0, y1], "anchor": xref}

            if shared_xaxes and row != rows:
                bottom_suffix = _axis_suffix((rows - 1) * cols + col)
                xaxis_spec["matches"] = f"x{bottom_suffix}"
                xaxis_spec["showticklabels"] = False
            if shared_yaxes and col != 1:
                left_suffix = _axis_suffix((row - 1) * cols + 1)
                yaxis_spec["matches"] = f"y{left_suffix}"
                yaxis_spec["showticklabels"] = False

            layout[f"xaxis{suffix}"] = xaxis_spec
            layout[f"yaxis{suffix}"] = yaxis_spec
            axis_map[(row, col)] = (xref, yref)

            title = subplot_titles[index - 1] if subplot_titles else None
            if title:
                annotations.append(
                    {
                        "text": title,
                        "x": (x0 + x1) / 2,
                        "y": y1,
                        "xref": "paper",
                        "yref": "paper",
                        "xanchor": "center",
                        "yanchor": "bottom",
                        "showarrow": False,
                        "font": {"size": 16},
                    }
                )

    extra_annotations = layout_kwargs.pop("annotations", None)
    if extra_annotations:
        annotations = annotations + list(extra_annotations)
    if annotations:
        layout["annotations"] = annotations

    fig = Figure(layout=layout, **layout_kwargs)
    fig._subplot_grid = {"rows": rows, "cols": cols, "axis_map": axis_map}
    return fig
