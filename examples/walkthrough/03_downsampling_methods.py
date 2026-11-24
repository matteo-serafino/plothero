"""Step 3: compare the downsampling methods.

Takes one week (about 10,000 samples) and decimates it hard, to 400 points,
to make the differences visible:

- NONE keeps every sample: the reference.
- MINMAX keeps the min and max of each bucket, so every spike survives.
  The default, and the safest choice for signals where peaks matter.
- LTTB (Largest-Triangle-Three-Buckets) picks the most visually significant
  point per bucket. Closest to the overall shape, but it can skip narrow
  spikes.
- M4 keeps the first, last, min, and max of each bucket: up to 4 points per
  bucket, so it stays close to the raw line.

Run: python examples/walkthrough/03_downsampling_methods.py
"""

from common import load_household_power

import plothero as ph

df = load_household_power()
week = df.loc["2008-02-04":"2008-02-10", "Global_active_power"]
methods = [ph.DownsampleMethod.NONE, ph.DownsampleMethod.MINMAX, ph.DownsampleMethod.LTTB, ph.DownsampleMethod.M4]

traces = [
    ph.Scatter(x=week.index, y=week, name=method.name, downsample_method=method,
               downsample_threshold=400, line_width=1)
    for method in methods
]
titles = [f"{method.name}: {len(t.downsample()[0]):,} points" for method, t in zip(methods, traces)]
for title in titles:
    print(title)

fig = ph.make_subplots(rows=4, cols=1, shared_xaxes=True, vertical_spacing=0.05, subplot_titles=titles)
for row, t in enumerate(traces, start=1):
    fig.add_trace(t, row=row, col=1)
fig.update_yaxes(title="kW")
fig.update_layout(showlegend=False, title=f"One week, {len(week):,} samples")
fig.show()
