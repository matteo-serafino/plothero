# Downsampling

Plotly.js renders every point in a trace. For a few thousand points that's
fine; for millions, the browser tab becomes slow to pan and zoom. plothero
decimates large traces down to `downsample_threshold` points (default
5 000) before they ever reach Plotly.js, using one of three algorithms.

## `DownsampleMethod.MINMAX` (default)

Splits the signal into buckets and keeps the min and max sample of each
bucket, in chronological order. This guarantees peaks and troughs survive
decimation — critical for biomedical or sensor signals where a sharp spike
is often the interesting event, and a naive "keep every Nth point" strategy
would silently drop it.

```python
go.Scatter(x=t, y=y, downsample_method=DownsampleMethod.MINMAX)
```

## `DownsampleMethod.M4`

Like Min/Max, but keeps up to 4 points per bucket instead of 2: the first,
last, minimum, and maximum sample (deduplicated, in chronological order).
Preserves peaks and troughs the same way Min/Max does, while also keeping
each bucket's boundary samples — useful when the shape *between* extrema
within a bucket matters, not just the extrema themselves. Costs up to twice
the point budget of Min/Max for the same number of buckets, so pair it with
a correspondingly smaller `downsample_threshold` if render size matters.

```python
from plothero import DownsampleMethod
go.Scatter(x=t, y=y, downsample_method=DownsampleMethod.M4, downsample_threshold=2_500)
```

## `DownsampleMethod.LTTB`

Largest-Triangle-Three-Buckets: for each output bucket, keeps the point that
forms the largest triangle area with the previously selected point and the
average of the next bucket. This tends to produce a visually smoother curve
than Min/Max for continuous, non-spiky signals.

```python
from plothero import DownsampleMethod
go.Scatter(x=t, y=y, downsample_method=DownsampleMethod.LTTB, downsample_threshold=2_000)
```

## `DownsampleMethod.NONE`

Disables downsampling entirely — every point is sent to Plotly.js. Use this
for small datasets, or when you need full-fidelity export (e.g. via
`to_plotly_figure()` + `kaleido`) rather than an interactive view.

## Choosing a threshold

`downsample_threshold` controls how many points survive per trace, not the
input size — a 50-point trace and a 5-million-point trace with the same
threshold both render at most `threshold` points. Lower thresholds render
faster but lose fidelity; a few thousand is usually indistinguishable from
full resolution on a typical monitor.

## Dynamic re-downsampling on zoom (`Figure.show()` only)

Decimation happens once, up front, across the trace's full x-range. Without
anything else, zooming into a narrow window just magnifies that same fixed
set of `threshold` points — the "signal" you see at high zoom is an
interpolation of the decimation, not the real data in that window.

`Figure.show()` fixes this: it serves the figure from a local HTTP server
(`http://127.0.0.1:<port>`), and the page calls back to that server on
every zoom/pan with the new visible x-range. The server re-downsamples the
trace's full-resolution data restricted to just that range, so what you see
when zoomed in is the real signal, not a decimation artifact.

This only happens for `Figure.show()`, since it needs a live server to call
back into. Static exports (`to_html()`, `write_html()`, `_repr_html_` in
Jupyter) render the original fixed decimation at every zoom level — there's
no backend for the page to ask for more detail.

### The server needs the process to stay alive

That local server runs on a background thread for as long as the Python
process does — it isn't a separate, independent process. `show()` runs that
thread as a *non-daemon* thread specifically so that Python won't exit while
it's still serving, but that only helps for as long as something is running.
In a notebook or REPL this is invisible, since the process was already going
to stay alive on its own. In a plain script, it means the script won't exit
at its last line while a `show()`-served tab is still open — you'll need to
press <kbd>Ctrl+C</kbd> (or close the terminal) once you're done zooming.

If you instead see zoom/pan silently stop working and fall back to the
original fixed decimation, check the browser console for `net::ERR_CONNECTION_REFUSED`
on `/downsample` requests — it means the process that was serving the page
is no longer running (e.g. it was interrupted, killed, or the terminal was
closed), taking the server down with it.

## Standalone functions

The downsampling functions are also directly importable, independent of
`Figure`/`Scatter` — useful for pre-processing before handing data to
another plotting library entirely:

```python
from plothero import lttb_downsample, minmax_downsample
import numpy as np

t = np.linspace(0, 10, 1_000_000, dtype=np.float64)
y = np.sin(t)

t_small, y_small = lttb_downsample(t, y, threshold=2_000)
t_small, y_small = minmax_downsample(t, y, n_out=2_000)
```

## Rust vs. pure-Python

Both algorithms have a Rust implementation (`plothero._core`, built via
`maturin develop`) and a pure-Python fallback used automatically when the
extension isn't compiled — same results, ~10-50× slower on large arrays.
Check which is active:

```python
from plothero import rust_available
print(rust_available())
```

Full parameter details: [API reference → downsample](../api/downsample.md).
