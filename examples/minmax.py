"""DownsampleMethod.MINMAX: preserves sharp, isolated spikes.

A naive "keep every Nth point" decimation would very likely step right over
a spike that's only a handful of samples wide out of millions -- MINMAX
can't, since it explicitly keeps the min and max sample of every bucket. A
biomedical R-wave or a sensor glitch stays visible no matter how aggressive
the decimation.
"""

import numpy as np

import plothero.graph_objects as go
from plothero import DownsampleMethod

rng = np.random.default_rng(0)

n = 5_000_000
t = np.linspace(0, 60, n)  # seconds
baseline = 0.05 * rng.standard_normal(n)  # flat, mostly-quiet sensor noise

# A handful of sharp spikes, each only ~3 samples wide -- easy for a naive
# decimator to skip entirely, impossible for MINMAX to miss.
signal = baseline.copy()
spike_times = [5, 14, 23, 31, 42, 50]
for spike_t in spike_times:
    i = np.searchsorted(t, spike_t)
    signal[i:i + 3] = 4.0

fig = go.Figure()
fig.add_trace(go.Scatter(
    x=t,
    y=signal,
    mode="lines",
    name="sensor",
    line=dict(color="#e41a1c", width=1),
    downsample_method=DownsampleMethod.MINMAX,
    downsample_threshold=2_000,  # aggressive: 2,500x decimation
))
fig.update_layout(
    title="MINMAX: every spike survives 2,500x decimation",
    xaxis_title="Time (s)",
    yaxis_title="Amplitude (a.u.)",
)

print(f"{len(spike_times)} spikes in {n:,} raw points, decimated to <=2,000 -- "
      "zoom in on any one and it's still there.")
fig.show()
