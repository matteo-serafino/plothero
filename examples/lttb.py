"""DownsampleMethod.LTTB: smoothest visual fidelity for continuous signals.

For a signal with no sharp, narrow transients -- just a smoothly varying
trend, possibly with light noise -- LTTB's largest-triangle-area selection
tends to trace the underlying shape more faithfully than MINMAX, whose
min/max-per-bucket zigzag can look artificially jagged once a plot is big
enough to see the individual bucket boundaries.
"""

import numpy as np

import plothero.graph_objects as go
from plothero import DownsampleMethod

rng = np.random.default_rng(0)

n = 5_000_000
t = np.linspace(0, 24, n)  # hours

# A slow, smooth trend -- e.g. a day's temperature curve -- with light
# measurement noise. Nothing spiky: the interesting thing to preserve here
# is the overall shape, not any single extreme sample.
signal = (
    18.0
    + 6.0 * np.sin(2 * np.pi * (t - 6) / 24)  # daily cycle, trough at 6am
    + 0.15 * rng.standard_normal(n)
)

fig = go.Figure()
fig.add_trace(go.Scatter(
    x=t,
    y=signal,
    mode="lines",
    name="temperature",
    line=dict(color="#377eb8", width=1),
    downsample_method=DownsampleMethod.LTTB,
    downsample_threshold=2_000,  # aggressive: 2,500x decimation
))
fig.update_layout(
    title="LTTB: smooth trend stays smooth at 2,500x decimation",
    xaxis_title="Time (h)",
    yaxis_title="Temperature (°C)",
)

print(f"{n:,} raw points decimated to <=2,000 -- compare this to "
      "examples/minmax.py on the same kind of smooth data.")
fig.show()
