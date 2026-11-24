"""Step 5: subplots, every channel at once.

make_subplots builds a grid of panels, with the same signature as
plotly.subplots.make_subplots. Place traces with row=/col= (1-indexed, row 1
at the top), and target one panel's axes with update_xaxes/update_yaxes.

This figure holds five full-length channels, over 10 million samples in
total, each decimated independently with M4: it keeps every peak and
trough like MINMAX, plus each bucket's first and last sample, so the
waveform shape holds up too.

Run: python examples/walkthrough/05_subplots.py
"""

from common import load_household_power

import plothero as ph

df = load_household_power()
method = ph.DownsampleMethod.M4

fig = ph.make_subplots(
    rows=3, cols=1, shared_xaxes=True, row_heights=[0.4, 0.3, 0.3], vertical_spacing=0.06,
    subplot_titles=("Active power", "Voltage", "Sub-metering by circuit"),
)
fig.add_scatter(x=df.index, y=df["Global_active_power"], name="Active power", downsample_method=method,
                line_color="#2f5fb3", line_width=1, row=1, col=1)
fig.add_scatter(x=df.index, y=df["Voltage"], name="Voltage", downsample_method=method,
                line_color="#7f7f7f", line_width=1, row=2, col=1)
for column, label in [("Sub_metering_1", "Kitchen"), ("Sub_metering_2", "Laundry"),
                      ("Sub_metering_3", "Water heater and AC")]:
    fig.add_scatter(x=df.index, y=df[column], name=label, downsample_method=method,
                    line_width=1, row=3, col=1)

fig.update_yaxes(title="kW", row=1, col=1)
fig.update_yaxes(title="V", row=2, col=1)
fig.update_yaxes(title="Wh", row=3, col=1)
fig.update_layout(title="All channels, 2006-2010")

n_samples = sum(len(t.y) for t in fig.data)
n_sent = sum(len(t.downsample()[0]) for t in fig.data)
print(f"{n_samples:,} samples in, {n_sent:,} sent to the browser")

fig.show()
