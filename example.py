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
    downsample_method=DownsampleMethod.MINMAX,  # preserves peaks
    downsample_threshold=5_000,                 # render at most 5 000 points
))
fig.update_layout(
    title="PPG Signal",
    xaxis_title="Time (s)",
    yaxis_title="Amplitude (a.u.)",
)
fig.show()
