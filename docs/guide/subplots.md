# Subplots

`plothero.subplots.make_subplots` mirrors `plotly.subplots.make_subplots`:
it builds a `Figure` pre-populated with a grid of axes, and `row`/`col`
(1-indexed, row 1 = top) route traces and axis updates to a specific panel.

```python
from plothero.subplots import make_subplots
import plothero.graph_objects as go

fig = make_subplots(rows=1, cols=2, subplot_titles=("Raw", "Filtered"))
fig.add_trace(go.Scatter(x=t, y=raw, name="raw"), row=1, col=1)
fig.add_trace(go.Scatter(x=t, y=filtered, name="filtered"), row=1, col=2)
fig.update_xaxes(title="Time (s)", row=1, col=1)
fig.update_xaxes(title="Time (s)", row=1, col=2)
fig.update_layout(title="Signal processing")
fig.show()
```

The `fig.add_scatter(row=..., col=..., ...)` shortcut works the same way as
`add_trace`. A trace added without `row`/`col` falls back to the default
`xaxis`/`yaxis` (useful for annotations-only cells or single-panel figures).

## `make_subplots` parameters

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `rows` / `cols` | `int` | `1` | Grid size. |
| `shared_xaxes` | `bool` | `False` | Every column shares its x-axis range with the bottom row; other rows hide tick labels. |
| `shared_yaxes` | `bool` | `False` | Every row shares its y-axis range with the leftmost column; other columns hide tick labels. |
| `horizontal_spacing` / `vertical_spacing` | `float` | `0.2/cols` / `0.3/rows` | Gap between panels, as a fraction of figure width/height. |
| `column_widths` / `row_heights` | `list[float]` | equal | Relative panel sizes (must be positive), normalized to sum to 1. `row_heights` is given top to bottom. |
| `subplot_titles` | `list[str \| None]` | `None` | One title per cell, row-major order (row 1 col 1, row 1 col 2, ..., row 2 col 1, ...). Rendered as layout annotations. |
| `**layout_kwargs` | | | Passed straight to `Figure(layout=..., **kwargs)` — `title=`, magic-underscore kwargs, etc. |

## Targeting a panel

Both `add_trace`/`add_scatter` and `update_xaxes`/`update_yaxes` accept
`row`/`col`:

```python
fig = make_subplots(rows=2, cols=1, shared_xaxes=True)
fig.add_scatter(x=t, y=y1, row=1, col=1)
fig.add_scatter(x=t, y=y2, row=2, col=1)
fig.update_yaxes(title="Channel 1", row=1, col=1)
fig.update_yaxes(title="Channel 2", row=2, col=1)
```

Internally, `row`/`col` resolve to the axis pair Plotly assigns that cell
(`row=1, col=1` -> `xaxis`/`yaxis`, `row=1, col=2` -> `xaxis2`/`yaxis2`, ...,
numbered row-major) and set the trace's `xaxis`/`yaxis` references (or the
matching `layout.xaxisN`/`layout.yaxisN` entry for axis updates) accordingly.
If you set `xaxis=`/`yaxis=` explicitly on a trace yourself, that takes
priority over the `row`/`col` assignment.

Passing `row`/`col` to a `Figure` that wasn't created with `make_subplots()`
raises `ValueError` — same for a `(row, col)` outside the grid.

### Updating every panel at once

Calling `update_xaxes()`/`update_yaxes()` **without** `row`/`col` updates
*every* x-/y-axis in the figure (all panels on a subplot grid, or the
single axis on a non-subplot figure) — matching Plotly:

```python
fig = make_subplots(rows=2, cols=2)
fig.update_xaxes(showgrid=False)  # applies to all four panels
fig.update_xaxes(title="Only this one", row=1, col=2)  # this panel only
```

## Downsampling still applies per trace

Each `Scatter` trace placed into a subplot still downsamples independently
based on its own `downsample_threshold`/`downsample_method` — see
[Downsampling](downsampling.md). There's nothing subplot-specific to
configure there.
