"""Step 10: detached and in-process show(), in one processing script.

By default, fig.show() hands the figure to a background viewer process and
returns right away. The script keeps running (and can finish) while the
figure stays open, and zooming keeps re-fetching full-resolution data. The
viewer stops on its own shortly after you close the browser tab.

fig.show(detached=False) serves the figure from this process instead. The
script then does not exit at its last line until you press Ctrl+C.

This script plots the raw signal (detached), keeps processing, then plots
the result in-process as its last step.

Run: python examples/walkthrough/10_detached_show.py
"""

import time

from common import load_household_power

import plothero as ph

df = load_household_power()
power = df["Global_active_power"]

# (a) Detached (default): show() returns immediately.
fig = ph.Figure()
fig.add_scatter(x=power.index, y=power, name="Active power", line_color="#2f5fb3", line_width=1)
fig.update_layout(title="Raw active power, 2006-2010", xaxis_title="Time", yaxis_title="Power (kW)")
start = time.perf_counter()
fig.show()
print(f"[a] show() returned after {time.perf_counter() - start:.2f} s, the script continues.")

# (b) Follow-up processing while the first figure stays interactive.
start = time.perf_counter()
daily = power.resample("D").mean().dropna()
monthly = daily.rolling(30, center=True).mean().dropna()
print(f"[b] Daily mean and 30-day rolling mean computed in {time.perf_counter() - start:.2f} s:")
print(f"    {len(daily):,} days, peak {daily.max():.2f} kW on {daily.idxmax():%Y-%m-%d}, "
      f"lowest {daily.min():.2f} kW on {daily.idxmin():%Y-%m-%d}")

# (c) In-process: the server runs on a thread of this script, so the
# script stays alive after its last line until you press Ctrl+C.
fig = ph.Figure()
fig.add_scatter(x=daily.index, y=daily, name="Daily mean", line_color="#2f5fb3", line_width=1)
fig.add_scatter(x=monthly.index, y=monthly, name="30-day mean", line_color="#ffaa00", line_width=2)
fig.update_layout(title="Daily mean active power", xaxis_title="Day", yaxis_title="Power (kW)")
fig.show(detached=False)
print("[c] Served from this process: the script stays alive until you press Ctrl+C.")
