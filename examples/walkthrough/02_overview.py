"""Step 2: plot two million points, once per downsampling method.

ph.Figure mirrors plotly.graph_objects.Figure: the same add_scatter,
update_layout, and magic-underscore keywords (line_color=, xaxis_title=, ...).

Any trace above downsample_threshold points (5,000 by default) is decimated
before reaching the browser. This script plots the same 2-million-sample
channel once per method, so you can compare them at the four-year scale:

- MINMAX (the default) keeps every peak and trough.
- LTTB keeps the overall shape, but can cut the top off narrow peaks.
- M4 keeps both, at up to 4 points per bucket.

NONE is left out: it would send all 2 million points to the browser.

fig.show() serves each figure from a local server and opens it in a browser
tab. Each zoom or pan re-fetches the visible window from the full-resolution
data, so zooming into a single hour shows every individual minute.
Double-click to reset. The script finishes right away while the figures
stay usable, and each background viewer stops shortly after its tab is
closed.

Run: python examples/walkthrough/02_overview.py
"""

from common import load_household_power

import plothero as ph

df = load_household_power()

for method in [ph.DownsampleMethod.MINMAX, ph.DownsampleMethod.LTTB, ph.DownsampleMethod.M4]:
    fig = ph.Figure()
    fig.add_scatter(
        x=df.index,
        y=df["Global_active_power"],
        name="Active power",
        downsample_method=method,
        line_color="#2f5fb3",
        line_width=1,
    )
    fig.update_layout(
        title=f"Household active power, 2006-2010: {method.name}",
        xaxis_title="Time",
        yaxis_title="Power (kW)",
    )

    trace = fig.data[0]
    x_sent, _ = trace.downsample()
    print(f"{method.name:>6}: {len(trace.y):,} samples in, {len(x_sent):,} sent to the browser")

    fig.show()
