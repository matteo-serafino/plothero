"""DownsampleMethod.M4: MinMax's peak preservation, without the comb look.

MINMAX guarantees every bucket's min and max survive decimation, but says
nothing about *where* those two points sit relative to the bucket's start
and end -- at high decimation ratios on noisy data that produces a jagged,
disconnected "comb" pattern instead of a filled band (see the PPG example
at the repo root, which switched to LTTB specifically to avoid this).

M4 keeps up to two more points per bucket -- the first and last sample --
so consecutive buckets connect through their shared boundary instead of
jumping straight from one bucket's extremum to the next bucket's. It still
catches every peak and trough MINMAX would, just with a visually denser,
more continuous line for noisy signals, at up to double MINMAX's point
budget for the same bucket count.
"""

import numpy as np

import plothero.graph_objects as go
from plothero import DownsampleMethod

rng = np.random.default_rng(0)

n = 5_000_000
t = np.linspace(0, 60, n)  # seconds

# The same synthetic PPG (noisy heartbeat) signal as the repo-root example.
ppg = np.sin(2 * np.pi * 1.2 * t) + 0.1 * rng.standard_normal(n)

fig = go.Figure()
fig.add_trace(go.Scatter(
    x=t,
    y=ppg,
    mode="lines",
    name="PPG",
    line=dict(color="#4daf4a", width=1),
    downsample_method=DownsampleMethod.M4,
    downsample_threshold=5_000,  # 4 points/bucket -> ~1,250 buckets
))
fig.update_layout(
    title="M4: peaks/troughs preserved, without MINMAX's comb artifact",
    xaxis_title="Time (s)",
    yaxis_title="Amplitude (a.u.)",
)

print(f"{n:,} raw points decimated to <=5,000 -- compare the noise texture "
      "here to examples/minmax.py's spiky-signal case, or to the repo-root "
      "example.py (same signal, LTTB instead).")
fig.show()
