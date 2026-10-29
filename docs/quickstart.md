# Quickstart

## A simple figure

```python
import plothero.graph_objects as go

fig = go.Figure()
fig.add_trace(go.Scatter(x=[1, 2, 3, 4], y=[0.1, 0.4, 0.2, 0.9], name="raw"))
fig.update_layout(title="My first plot", xaxis_title="x", yaxis_title="y")
fig.show()  # opens in the default browser
```

In Jupyter, just evaluate `fig` in a cell — `Figure` implements
`_repr_html_` and renders inline automatically.

Outside Jupyter, `show()` serves the figure from a local HTTP server
(`http://127.0.0.1:<port>`, a random free port each call) instead of
writing a temp file to disk. The server runs on a background thread that
keeps your program itself alive for as long as it's serving — so in a
plain script, `show()` won't let the script exit at its last line while a
tab is still open; press <kbd>Ctrl+C</kbd> once you're done with it. This
is invisible in a notebook or REPL, whose process was already staying
alive on its own. It matters most for the dynamic zoom re-downsampling
described below, which needs that server to still be running by the time
you actually zoom.

## A large signal

```python
import numpy as np
import plothero.graph_objects as go

t = np.linspace(0, 60, 5_000_000)  # 5M points
y = np.sin(2 * np.pi * 1.2 * t) + 0.1 * np.random.randn(len(t))

fig = go.Figure()
fig.add_trace(go.Scatter(
    x=t, y=y, mode="lines", name="PPG",
    line=dict(color="#e41a1c", width=1),
))
fig.update_layout(title="PPG Signal", xaxis_title="Time (s)", yaxis_title="Amplitude")
fig.show()
```

Traces with more than 5 000 points (`downsample_threshold`) are
automatically decimated before being handed to Plotly.js — see
[Downsampling](guide/downsampling.md) for how to tune this.

Zooming or panning into a decimated trace looks like a real signal, not a
decimation artifact: `fig.show()`'s local server re-downsamples just the
visible x-range from the full-resolution data on every zoom/pan, so the
detail you see is the real underlying data. This only happens for
`fig.show()` — static exports (`to_html()`/`write_html()`) show the
original fixed decimation at whatever zoom level, since there's no server
for the page to call back into.

### The same figure with real Plotly

Only the import changes — but rendering 5M raw points client-side is slow
to pan/zoom (or crashes the tab entirely) without plothero's downsampling:

```python
import numpy as np
import plotly.graph_objects as go   # <- the only line that changes

t = np.linspace(0, 60, 5_000_000)  # 5M points
y = np.sin(2 * np.pi * 1.2 * t) + 0.1 * np.random.randn(len(t))

fig = go.Figure()
fig.add_trace(go.Scatter(
    x=t, y=y, mode="lines", name="PPG",
    line=dict(color="#e41a1c", width=1),
))
fig.update_layout(title="PPG Signal", xaxis_title="Time (s)", yaxis_title="Amplitude")
fig.show()
```

## Datetime x-axes

`x` accepts numeric arrays, `datetime64`, or a pandas `DatetimeIndex` —
handling is automatic, exactly like real Plotly:

```python
import pandas as pd

ts = pd.date_range("2024-01-01", periods=1_000_000, freq="4ms")
fig = go.Figure()
fig.add_trace(go.Scatter(x=ts, y=y[: len(ts)], name="signal"))
fig.update_layout(xaxis_title="Datetime")
fig.show()
```

## Multi-panel figures

```python
from plothero.subplots import make_subplots

fig = make_subplots(rows=1, cols=2, subplot_titles=("Raw", "Filtered"))
fig.add_trace(go.Scatter(x=t, y=y, name="raw"), row=1, col=1)
fig.add_trace(go.Scatter(x=t, y=y, name="filtered"), row=1, col=2)
fig.show()
```

See [Subplots](guide/subplots.md) for `row`/`col` targeting, shared axes,
and custom panel sizing.

## Exporting

```python
html = fig.to_html()                 # HTML string, e.g. for a dashboard
fig.write_html("figure.html")        # write directly to a file
spec = fig.to_dict()                 # Plotly JSON spec as a Python dict
plotly_fig = fig.to_plotly_figure()  # a real plotly.graph_objects.Figure (requires `pip install plotly`)
```

## Walkthrough

For a hands-on tour on a real 2-million-sample signal, run the scripts in
[`examples/walkthrough/`](https://github.com/matteo-serafino/plothero/tree/main/examples/walkthrough).
They cover every feature, from building the Rust extension to interactive
zoom:

```bash
pip install -e ".[dev,examples]"
maturin develop --release
python examples/walkthrough/01_check_install.py
python examples/walkthrough/02_overview.py   # and so on, up to 09
```

Next: [Figures and traces](guide/figures-and-traces.md) for the full API,
or [Migrating from Plotly](guide/migrating-from-plotly.md) if you're porting
existing code.
