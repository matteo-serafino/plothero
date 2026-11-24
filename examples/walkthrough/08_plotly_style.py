"""Step 8: code written for Plotly.

Code written for real Plotly mostly works unchanged. Plotly-style dicts are
dispatched on their "type" key, and anything plothero doesn't model
explicitly (here hovertemplate and plot_bgcolor) is passed straight to
Plotly.js.

To port existing Plotly code with a one-line change, plothero also keeps
Plotly's module layout: `import plothero.graph_objects as go`.

Run: python examples/walkthrough/08_plotly_style.py
"""

from common import load_household_power

import plothero as ph

df = load_household_power()
day = df.loc["2009-12-24", "Global_active_power"]

fig = ph.Figure(
    data=[{
        "type": "scatter",
        "x": day.index,
        "y": day,
        "name": "Christmas Eve 2009",
        "hovertemplate": "%{x|%H:%M}: %{y:.2f} kW<extra></extra>",
    }],
    layout={"title": "Built from plain dicts", "plot_bgcolor": "#f5f7fb"},
)
fig.update_layout(xaxis_title="Time", yaxis_title="Power (kW)")
fig.show()
