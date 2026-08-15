import numpy as np

import plothero.graph_objects as go
from plothero import DownsampleMethod, rust_available

print("Rust extension loaded:", rust_available())

# --- 5 million point signal ---
t = np.linspace(0, 60, 5_000_000)  # seconds
ppg = np.sin(2 * np.pi * 1.2 * t) + 0.1 * np.random.randn(len(t))

fig = go.Figure()
fig.add_trace(go.Scatter(
    x=t,
    y=ppg,
    mode="lines",
    name="PPG Red",
    line=dict(color="#e41a1c", width=1),
    downsample_method=DownsampleMethod.LTTB,  # visually closer to the raw noisy signal than MINMAX
    downsample_threshold=5_000,                 # render at most 5 000 points
))
fig.update_layout(
    title="PPG Signal",
    xaxis_title="Time (s)",
    yaxis_title="Amplitude (a.u.)",
)

# block=True keeps this process (and its local server) alive so that
# zooming/panning can keep re-fetching full-resolution data -- otherwise
# the server dies the moment this script finishes, silently making zoom
# fall back to the low-resolution overview already embedded in the page.
# Zoom around, then press Ctrl+C here to move on to the comparison below.
fig.show(block=True)

# --- the same figure built with real Plotly, for comparison ---
# Only the import changes, but rendering 5M raw points client-side is slow
# to pan/zoom (or crashes the tab entirely) without plothero's downsampling.
import plotly.graph_objects as plotly_go

plotly_fig = plotly_go.Figure()
plotly_fig.add_trace(plotly_go.Scatter(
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
