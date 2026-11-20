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
import plothero as ph

ph.Scatter(x=t, y=y, downsample_method=ph.DownsampleMethod.MINMAX)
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
ph.Scatter(x=t, y=y, downsample_method=ph.DownsampleMethod.M4, downsample_threshold=2_500)
```

## `DownsampleMethod.LTTB`

Largest-Triangle-Three-Buckets: for each output bucket, keeps the point that
forms the largest triangle area with the previously selected point and the
average of the next bucket. This tends to produce a visually smoother curve
than Min/Max for continuous, non-spiky signals.

```python
ph.Scatter(x=t, y=y, downsample_method=ph.DownsampleMethod.LTTB, downsample_threshold=2_000)
```

## `DownsampleMethod.NONE`

Disables downsampling entirely — every point is sent to Plotly.js. Use this
for small datasets, or when you need full-fidelity export (e.g. via
`to_plotly_figure()` + `kaleido`) rather than an interactive view.

## Choosing a method

| What matters most | Use |
|-------------------|-----|
| Waveform shape (inspecting morphology) | `LTTB` |
| Peak values (spikes, artifacts, R-waves) | `MINMAX` |
| Both | `M4` |

**`LTTB` keeps the shape, but can clip narrow peaks.** It keeps one point
per bucket, chosen to preserve the visual shape of the line, so slopes and
the overall waveform (e.g. a pulse's upstroke and notch) stay recognizable.
A peak narrower than a bucket can be partly lost, though. On one week of
real household power data (10,080 samples decimated to 400), the raw signal
peaks at 7.71 kW: `MINMAX` and `M4` keep 7.71 kW, `LTTB` reaches only
7.17 kW.

**`MINMAX` keeps exact amplitudes, but loses shape on dense data.** Every
peak and trough survives with its true value, but the timing of points
inside a bucket is lost. On dense or noisy signals, the line zigzags
between extremes and looks like a filled band or comb rather than a
waveform.

**`M4` is often the best of both.** Keeping each bucket's first and last
sample alongside its min and max makes peaks exact and joins consecutive
buckets smoothly. The cost is up to 4 points per bucket (vs. 2 for
`MINMAX` and 1 for `LTTB`), so the same point budget buys fewer buckets.

**The decimation ratio matters more than the method.** If a feature (say,
a 1-second heartbeat) spans many buckets, every method keeps it. If a
single bucket holds whole cycles, no method can show the shape, only the
envelope. Zooming with [`Figure.show()`](#dynamic-re-downsampling-on-zoom-figureshow-only)
solves this: at the zoom level where you'd inspect shape, it re-fetches the
real samples for the visible window.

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

### Panning is cached

Each zoomed-in fetch covers more than the visible range: one extra screen
width on each side, at the same density (about 20 000 points per screen,
so about 60 000 per fetch). This makes panning smooth:

- **Pan within the fetched window:** the data is already in the page, so it
  shows up at once, even while you drag.
- **Pan near the window's edge:** the page fetches the next window, centred
  on the new view, in the background. You do not have to wait for it.
- **Pan back:** the page keeps the last 8 windows per trace and reuses one
  that covers the view, with no request to the server. Older windows are
  dropped, so the page's memory stays bounded.
- **Zoom in or out by more than 1.5x:** cached windows no longer have the
  right density, so the page fetches a new one.

Since a trace now holds a little more than the visible range, the y-axis
autorange (e.g. after a horizontal-only zoom) also takes the data just
outside the view into account.

This only happens for `Figure.show()`, since it needs a live server to call
back into. Static exports (`to_html()`, `write_html()`, `_repr_html_` in
Jupyter) render the original fixed decimation at every zoom level — there's
no backend for the page to ask for more detail.

### The server runs in its own process

By default the server is a separate viewer process, not part of your
script. `show()` saves the page and each decimated trace's full-resolution
data to a temporary directory, starts the viewer, and returns. The viewer
loads the data into memory, deletes the temporary directory, and keeps
answering `/downsample` requests after your script has exited.

- **Lifetime:** the open page sends a heartbeat to the viewer and a beacon
  when it is closed. The viewer exits shortly after the last page is gone,
  or after about two minutes if no browser ever connects.
- **Memory:** the viewer holds its own copy of the full-resolution data of
  every decimated trace for as long as it runs.
- **In-process server:** `show(detached=False)` runs the server on a
  non-daemon thread inside your own process instead. In a plain script the
  program then does not exit at its last line while that server is up, so
  press <kbd>Ctrl+C</kbd> (or close the terminal) once you are done zooming.

If zoom/pan stops fetching new detail and falls back to the original fixed
decimation, check the browser console for `net::ERR_CONNECTION_REFUSED` on
`/downsample` requests. It means the server process is no longer running,
for example because it was killed, or because the browser suspended the
tab long enough for the viewer to time out. Call `show()` again to get a
fresh viewer.

## Standalone functions

The downsampling functions are also directly importable, independent of
`Figure`/`Scatter` — useful for pre-processing before handing data to
another plotting library entirely:

```python
import numpy as np
import plothero as ph

t = np.linspace(0, 10, 1_000_000, dtype=np.float64)
y = np.sin(t)

t_small, y_small = ph.lttb_downsample(t, y, threshold=2_000)
t_small, y_small = ph.minmax_downsample(t, y, n_out=2_000)
```

## Rust vs. pure-Python

All three algorithms have a Rust implementation (`plothero._core`, built
via `maturin develop`) and a pure-Python fallback used automatically when
the extension isn't compiled, with identical results. How much slower the
fallback is depends on the algorithm. LTTB is a sequential loop, so its
fallback is about 60× slower; the `MINMAX` and `M4` fallbacks are vectorized
with numpy and run at about the same speed as Rust (measured with a release
build on 2 million samples). Check which is active:

```python
import plothero as ph
print(ph.rust_available())
```

Full parameter details: [API reference → downsample](../api/downsample.md).
