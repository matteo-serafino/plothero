"""Step 9: export.

Figures export to an HTML string or file, a Plotly JSON spec, or a real
plotly.graph_objects.Figure. Every export holds the decimated data only, so
the files stay small. Files are written to examples/walkthrough/output/.

Run: python examples/walkthrough/09_export.py
"""

import json

from common import OUTPUT_DIR, load_household_power

import plothero as ph

df = load_household_power()

fig = ph.Figure()
fig.add_scatter(x=df.index, y=df["Global_active_power"], name="Active power", line_color="#2f5fb3", line_width=1)
fig.update_layout(title="Household active power, 2006-2010", xaxis_title="Time", yaxis_title="Power (kW)")

OUTPUT_DIR.mkdir(exist_ok=True)

html_path = OUTPUT_DIR / "household_power.html"
fig.write_html(html_path)
print(f"{html_path}: {html_path.stat().st_size / 1024:.0f} KB for {len(df):,} samples")

json_path = OUTPUT_DIR / "household_power.json"
spec = fig.to_dict()
json_path.write_text(json.dumps(spec))
print(f"{json_path}: {json_path.stat().st_size / 1024:.0f} KB, {len(spec['data'][0]['x']):,} points in the spec")

plotly_fig = fig.to_plotly_figure()  # requires plotly
print("to_plotly_figure() ->", type(plotly_fig))
# From here, any Plotly tool works, e.g. plotly_fig.write_image("power.png") with kaleido installed.
