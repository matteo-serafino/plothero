import numpy as np
import plotly.graph_objects as go

import plothero as ph

print("Rust extension loaded:", ph.rust_available())

# --- 5 million point signal ---
t = np.linspace(0, 60, 5_000_000)  # seconds
rng = np.random.default_rng(0)
ppg = np.sin(2 * np.pi * 1.2 * t) + 0.1 * rng.standard_normal(len(t))

fig = ph.Figure()
fig.add_trace(ph.Scatter(
    x=t,
    y=ppg,
    mode="lines",
    name="PPG Red",
    line=dict(color="#e41a1c", width=1),
    downsample_method=ph.DownsampleMethod.LTTB,  # visually closer to the raw noisy signal than MINMAX
    downsample_threshold=5_000,                  # render at most 5 000 points
))
fig.update_layout(
    title="PPG Signal",
    xaxis_title="Time (s)",
    yaxis_title="Amplitude (a.u.)",
)

fig.show()

# --- the same figure built with real Plotly, for comparison ---
# The same calls on Plotly's go instead of ph, but rendering 5M raw points
# client-side is slow to pan/zoom (or crashes the tab entirely) without
# plothero's downsampling.
plotly_fig = go.Figure()
plotly_fig.add_trace(go.Scatter(
    x=t,
    y=ppg,
    mode="lines",
    name="PPG Red",
    line=dict(color="#e41a1c", width=1),
))
plotly_fig.update_layout(
    title="PPG Signal",
    xaxis_title="Time (s)",
    yaxis_title="Amplitude (a.u.)",
)
plotly_fig.show()

# fig.show() serves the plothero figure from a background viewer process,
# so this script exits once both tabs have opened. Zooming/panning in the
# plothero tab keeps re-fetching full-resolution data from that viewer, which
# stops shortly after the tab is closed (see Figure.show()'s docstring).
