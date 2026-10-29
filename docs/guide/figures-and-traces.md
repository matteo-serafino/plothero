# Figures and traces

## `Figure`

```python
import plothero as ph

fig = ph.Figure()               # empty figure
fig = ph.Figure(data=[...])     # from a list of Scatter instances or dicts
fig = ph.Figure(data=[...], layout={"title": "T"})
```

| Method | Description |
|--------|-------------|
| `add_trace(trace)` | Add a `Scatter`/`Bar`/`Heatmap` instance or a plain dict (e.g. `{"type": "scatter", "x": ..., "y": ...}`). Returns `self`. |
| `add_traces([...])` | Add several traces at once. |
| `add_scatter(**kwargs)` | Shortcut for `add_trace(Scatter(**kwargs))`. |
| `add_bar(**kwargs)` | Shortcut for `add_trace(Bar(**kwargs))`. |
| `add_heatmap(**kwargs)` | Shortcut for `add_trace(Heatmap(**kwargs))`. |
| `update_layout(**kwargs)` | Update layout — supports magic-underscore kwargs. Returns `self`. |
| `update_xaxes(**kwargs)` / `update_yaxes(**kwargs)` | Update axis properties directly. |
| `.data` | Tuple of the figure's traces. |
| `.layout` | The figure's `Layout` object. |
| `to_dict()` / `to_json()` | The Plotly JSON spec, as a dict or a JSON string. |
| `to_html(full_html, include_plotlyjs)` | Render to an HTML string. |
| `write_html(path)` | Write the figure straight to an HTML file. |
| `show(*, detached=True)` | Serve the figure from a local HTTP server (`http://127.0.0.1:<port>`) and open it in the default browser. By default the server runs in a separate background process, so your script can exit while the figure stays interactive. Pass `detached=False` to serve from the current process instead. |
| `to_plotly_figure()` | Convert to a real `plotly.graph_objects.Figure` (requires `pip install plotly`) — useful for interop, e.g. exporting to PNG via `kaleido`. |

`Figure` also implements `_repr_html_`, so it renders inline in Jupyter
without calling `.show()`.

### `show()` and the viewer process

`show()` does not keep your script running. It starts a small viewer
process in the background, hands it the figure, opens the browser, and
returns. Your script can finish while the figure stays open and keeps
re-downsampling on zoom.

- **When the viewer stops:** shortly after the last browser tab showing
  the figure is closed (the page sends a beacon when it goes away, and a
  heartbeat while it is open). It also stops if no browser connects within
  about two minutes.
- **Each call is independent:** every `show()` starts its own viewer, so
  several figures can stay open at once.
- **In-process opt-out:** `show(detached=False)` serves the figure from a
  thread inside your own process, as earlier versions did. The script then
  does not exit at its last line until you press <kbd>Ctrl+C</kbd>.

```python
import plothero as ph

fig = ph.Figure()
fig.add_trace(ph.Scatter(y=[0.1, 0.4, 0.2, 0.9]))
fig.show()                  # detached (default)
fig.show(detached=False)    # served from this process
```

Calling `add_trace` with an unsupported trace type dict (anything other than
`"scatter"`, `"bar"`, or `"heatmap"`) raises `NotImplementedError` — see
[Roadmap](../roadmap.md) for planned trace types.

## `Scatter`

Accepts the same keywords as `plotly.graph_objects.Scatter`:

```python
ph.Scatter(
    x=x, y=y,
    mode="lines",                       # "lines", "markers", "lines+markers"
    name="trace 0",
    line=dict(color="firebrick", width=2),
    marker=dict(size=6, color="blue"),
    opacity=0.8,
)
```

Anything not explicitly modeled (`text`, `fill`, `hovertemplate`,
`hoverinfo`, `connectgaps`, ...) is passed straight through into the
Plotly.js trace spec unchanged.

### Magic-underscore shortcuts

Like real Plotly, nested properties can be set with a flat keyword instead
of a `dict`:

```python
ph.Scatter(x=x, y=y, line_color="red", line_width=2, marker_size=8)
# equivalent to:
ph.Scatter(x=x, y=y, line=dict(color="red", width=2), marker=dict(size=8))
```

See [`expand_underscore`][plothero.graph_objects.expand_underscore] for the
exact expansion rules (and which top-level keys are deliberately left flat,
e.g. `plot_bgcolor`).

### Default mode

If `mode` isn't given, it follows Plotly.js's own heuristic: `"lines+markers"`
for traces with 20 points or fewer, `"lines"` otherwise.

### x-axis values

`x` accepts:

- Numeric arrays (or `None`, in which case an implicit `0..len(y)-1` index is used, matching Plotly)
- `datetime64` arrays
- A pandas `DatetimeIndex`, or anything `pandas.to_datetime` can parse

Datetime detection is automatic — no separate "time series" trace type is
needed, exactly like real Plotly.

### Downsampling knobs

Two extra keywords control the Rust-accelerated downsampling. They are
**not** part of real Plotly — additive only, so code written for real
Plotly still works unchanged and gets sane defaults:

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `downsample_threshold` | `int` | `5000` | Downsample when `len(x) > threshold`. |
| `downsample_method` | `DownsampleMethod` | `MINMAX` | See [Downsampling](downsampling.md). |

## `Bar`

Accepts the same keywords as `plotly.graph_objects.Bar`:

```python
ph.Bar(
    x=["a", "b", "c"], y=[10, 20, 15],
    name="trace 0",
    orientation="v",                    # "v" or "h"
    marker=dict(color="#377eb8"),
)
```

Requires at least one of `x` or `y`. Values are passed through as-is (no
numeric/datetime coercion, no downsampling) since bar traces are typically
categorical rather than dense signals. Magic-underscore shortcuts
(`marker_color=`, ...) and passthrough of unmodeled keywords work the same
way as `Scatter`.

## `Heatmap`

Accepts the same keywords as `plotly.graph_objects.Heatmap`:

```python
ph.Heatmap(
    z=[[1, 20, 30], [20, 1, 60], [30, 60, 1]],
    x=["a", "b", "c"], y=["x", "y", "z"],
    colorscale="Viridis",
)
```

Requires `z` (a 2D array). `x` and `y` are optional and, if omitted, default
to Plotly.js's own index-based behavior. Magic-underscore shortcuts
(`colorbar_title=`, ...) and passthrough of unmodeled keywords work the same
way as `Scatter`.

## `Layout`

```python
import plothero as ph

layout = ph.Layout(title="My Plot", xaxis_title="Time")
layout.update(yaxis_title="Amplitude")   # deep-merges into existing keys
```

`update_layout()` on `Figure` delegates to `Layout.update()`, so the same
magic-underscore rules and deep-merge behavior apply — calling
`update_layout(xaxis_title=...)` twice with different keys merges into the
same `xaxis` dict rather than overwriting it.
