"""Step 7: heatmap, four years at a glance.

Heatmap takes the same keywords as plotly.graph_objects.Heatmap. Each column
is a day and each row an hour, so daily routines show up as horizontal bands
and seasons as vertical shading. Like Bar, heatmaps are not downsampled, so
aggregate before plotting (here, hourly means).

Run: python examples/walkthrough/07_heatmap.py
"""

import numpy as np
from common import load_household_power

import plothero as ph

df = load_household_power()
hourly = df["Global_active_power"].resample("h").mean().to_frame("power")
grid = hourly.pivot_table(index=hourly.index.hour, columns=hourly.index.normalize(), values="power")

z = grid.to_numpy()
z = np.where(np.isnan(z), None, z).tolist()  # None renders as a gap; NaN isn't valid JSON

fig = ph.Figure()
fig.add_heatmap(
    z=z,
    x=grid.columns.strftime("%Y-%m-%d").tolist(),
    y=grid.index.to_numpy(),
    colorscale="Viridis",
    colorbar_title="kW",
)
fig.update_layout(title="Mean active power by day and hour", xaxis_title="Day", yaxis_title="Hour of day")
fig.show()
