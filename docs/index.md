<p align="center">
  <img src="assets/logo.png" alt="plothero" width="480">
</p>

Plotly-compatible plotting for heavy signals — Rust core, Python API.

plothero is not a replacement for Plotly. It's a drop-in for the specific
case where your traces are too large for Plotly.js to pan and zoom
smoothly. For everything else, use Plotly directly.

`plothero.graph_objects` mirrors `plotly.graph_objects` closely enough that
most `Figure`/`Scatter` code works after just swapping the import. The
whole public API is also available from the top-level package, so the
examples use `import plothero as ph`. The difference: traces above a size
threshold (default 5 000 points) are automatically decimated with a
Rust-accelerated LTTB, Min/Max, or M4 algorithm before being handed to
Plotly.js, so a 5-million-point signal still pans and zooms smoothly in the
browser.

```python
import numpy as np
import plothero as ph

t = np.linspace(0, 60, 5_000_000)  # 5M points
y = np.sin(2 * np.pi * 1.2 * t) + 0.1 * np.random.randn(len(t))

fig = ph.Figure()
fig.add_trace(ph.Scatter(x=t, y=y, mode="lines", name="PPG",
                          line=dict(color="#e41a1c", width=1)))
fig.update_layout(title="PPG Signal", xaxis_title="Time (s)", yaxis_title="Amplitude")
fig.show()
```

## Where to go next

- [Installation](installation.md) — install a prebuilt package or set up the Rust toolchain
- [Quickstart](quickstart.md) — build your first figure
- [Guide → Figures and traces](guide/figures-and-traces.md) — the `Figure`/`Scatter`/`Layout` API in depth
- [Guide → Subplots](guide/subplots.md) — multi-panel figures with `make_subplots`
- [Guide → Downsampling](guide/downsampling.md) — how LTTB, Min/Max, and M4 decimation work and when to use each
- [Guide → Migrating from Plotly](guide/migrating-from-plotly.md) — what's compatible, what isn't yet
- [API reference](api/graph-objects.md) — full parameter and method listing
- [Development](development.md) — build the Rust extension and run the test suite

## Why not just use Plotly?

Plotly.js renders every point it's given. Past a few tens of thousands of
points, pan/zoom in the browser gets sluggish, and multi-million-point
signals (biomedical waveforms, sensor logs) can hang the tab outright.
plothero keeps the Plotly.js rendering and JSON spec you already know, but
decimates large traces with a Rust-accelerated algorithm first — LTTB for
smooth visual fidelity, Min/Max to preserve peaks and troughs (important
for biomedical signals where a downsampler that just skips points can hide a
spike entirely), or M4 to preserve those same peaks and troughs while also
keeping each bucket's boundary samples.

## Support plothero

plothero is free and open source. If it saves you time, you can support its
development through [GitHub Sponsors](https://github.com/sponsors/matteo-serafino).
