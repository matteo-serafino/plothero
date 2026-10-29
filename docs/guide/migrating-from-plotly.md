# Migrating from Plotly

For code built on `plotly.graph_objects.Scatter`, migration is usually a
one-line import swap:

```diff
-import plotly.graph_objects as go
+import plothero.graph_objects as go
```

The `go` alias keeps existing Plotly code unchanged. For new code, prefer
`import plothero as ph`, which exposes the same objects at the top level
(`ph.Figure`, `ph.Scatter`, `ph.make_subplots`, ...). The rest of this
documentation uses the `ph` style.

## What behaves the same

- `Figure()`, `Figure(data=[...], layout={...})`
- `fig.add_trace(...)`, `fig.add_traces([...])`, `fig.add_scatter(...)`
- `fig.update_layout(...)`, `fig.update_xaxes(...)`, `fig.update_yaxes(...)`
- Magic-underscore kwargs (`line_color=`, `marker_size=`, `xaxis_title=`, ...)
- `fig.to_dict()`, `fig.to_json()`, `fig.to_html()`, `fig.write_html()`
- Jupyter inline rendering via `_repr_html_`
- `Scatter(x=..., y=..., mode=..., line=..., marker=..., opacity=..., ...)`
- `Bar(x=..., y=..., name=..., orientation=..., marker=..., ...)`,
  `fig.add_bar(...)`
- `Heatmap(z=..., x=..., y=..., colorscale=..., ...)`, `fig.add_heatmap(...)`
- Automatic datetime handling for `x` (`datetime64`, pandas `DatetimeIndex`)
  on `Scatter`
- Passthrough of any trace/layout keyword not explicitly modeled (`text`,
  `hovertemplate`, `fill`, `legend`, `margin`, `plot_bgcolor`, ...) straight
  into the Plotly.js JSON spec
- `ph.make_subplots` (or `from plothero.subplots import make_subplots`) for
  multi-panel figures, with `fig.add_trace(trace, row=..., col=...)` and
  `fig.update_xaxes(row=..., col=...)` placing/targeting a specific panel. See
  [Guide → Subplots](subplots.md).

## What's different

- **`Scatter`, `Bar`, and `Heatmap` are implemented.** Other trace types
  (`Box`, `Pie`, `Histogram`, ...) aren't available yet — see
  [Roadmap](../roadmap.md). Passing `{"type": "pie", ...}` to `add_trace`
  raises `NotImplementedError`.
- **Two additive kwargs on `Scatter`**: `downsample_threshold` and
  `downsample_method`. These aren't part of real Plotly, but they're
  optional with sane defaults, so unmodified Plotly code still works — it
  just also gets automatic decimation on large traces for free. See
  [Downsampling](downsampling.md).
- **`fig.show()` serves the figure from a background viewer process.** It
  opens the browser and returns right away, and your script can exit while
  the figure stays interactive. Zooming re-fetches full-resolution data from
  that viewer. `show(detached=False)` serves it from your own process
  instead. Plotly's `show()` arguments (`renderer=`, `config=`, `width=`,
  ...) are not supported. See
  [Figures and traces](figures-and-traces.md#show-and-the-viewer-process).
- **`to_plotly_figure()`** is provided for interop: convert a plothero
  `Figure` to a genuine `plotly.graph_objects.Figure` (requires
  `pip install plotly`) when you need something plothero doesn't implement
  yet, such as static image export via `kaleido`.

## Round-tripping

Because `to_dict()` produces a standard Plotly JSON spec, you can go the
other direction too — take a dict-based `plotly.graph_objects.Figure` spec
(`fig.to_dict()` from real Plotly) and feed it into `plothero`'s `Figure`:

```python
import plothero as ph

spec = real_plotly_fig.to_dict()
fig = ph.Figure(data=spec["data"], layout=spec["layout"])
```

as long as every trace in `spec["data"]` has a `"type"` of `"scatter"`,
`"bar"`, or `"heatmap"`.
