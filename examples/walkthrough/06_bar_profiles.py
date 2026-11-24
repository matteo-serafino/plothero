"""Step 6: bar charts, the daily and weekly consumption profile.

Bar takes the same keywords as plotly.graph_objects.Bar. Bars hold
aggregated, categorical data, so they are never downsampled.

Run: python examples/walkthrough/06_bar_profiles.py
"""

from common import load_household_power

import plothero as ph

df = load_household_power()
power = df["Global_active_power"]
by_hour = power.groupby(power.index.hour).mean()
by_weekday = power.groupby(power.index.dayofweek).mean()

fig = ph.make_subplots(rows=1, cols=2, column_widths=[0.65, 0.35],
                       subplot_titles=("By hour of day", "By day of week"))
fig.add_bar(x=by_hour.index.to_numpy(), y=by_hour.to_numpy(), name="Hour",
            marker_color="#2f5fb3", row=1, col=1)
fig.add_bar(x=["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], y=by_weekday.to_numpy(),
            name="Weekday", marker_color="#ffaa00", row=1, col=2)
fig.update_xaxes(title="Hour", row=1, col=1)
fig.update_yaxes(title="Mean power (kW)", row=1, col=1)
fig.update_layout(showlegend=False, title="Average consumption profile")
fig.show()
