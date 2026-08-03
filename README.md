# plothero

Plotly-compatible plotting for heavy signals — Rust core, Python API.

`plothero.graph_objects` mirrors `plotly.graph_objects` closely enough that
most `Figure`/`Scatter` code works after just swapping the import. The
difference: traces above a size threshold (default 5 000 points) are
automatically decimated with a Rust-accelerated LTTB or Min/Max algorithm
before being handed to Plotly.js, so a 5-million-point signal still pans and
zooms smoothly in the browser.

---

## Requirements

- Python ≥ 3.9
- [Rust toolchain](https://rustup.rs) (to compile the extension)
- [maturin](https://www.maturin.rs) (build tool)

Without Rust, the package still works via pure-Python fallback
implementations — identical output, ~10-50× slower on large arrays.

---

## Installation

### Local development

See the [Development](#development) section below for the full setup,
build, and test workflow. Short version:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
maturin develop --release
pytest
```

### From GitHub (small team, everyone has Rust)

```bash
pip install "git+https://github.com/YOUR-ORG/plothero.git"

# pinned to a tag or commit
pip install "git+https://github.com/YOUR-ORG/plothero.git@v0.1.0"
```

`pip` reads `pyproject.toml`, installs `maturin` automatically (it's a build
requirement), and compiles the Rust extension. Rust must already be on the
machine — pip cannot install it for you.

---

## Quick start

```python
import numpy as np
import plothero.graph_objects as go

t = np.linspace(0, 60, 5_000_000)  # 5M points
y = np.sin(2 * np.pi * 1.2 * t) + 0.1 * np.random.randn(len(t))

fig = go.Figure()
fig.add_trace(go.Scatter(x=t, y=y, mode="lines", name="PPG",
                          line=dict(color="#e41a1c", width=1)))
fig.update_layout(title="PPG Signal", xaxis_title="Time (s)", yaxis_title="Amplitude")
fig.show()               # opens in the default browser
html = fig.to_html()     # HTML string, for notebooks / dashboards
```

`x` accepts numeric arrays, `datetime64`, or a pandas `DatetimeIndex` —
datetime handling is automatic, same as real Plotly.

---

## API reference

### `plothero.graph_objects.Figure`

Mirrors `plotly.graph_objects.Figure`:

| Method | Description |
|--------|-------------|
| `add_trace(trace)` / `add_traces([...])` | Add one or more `Scatter` traces (or plain dicts). Returns `self`. |
| `add_scatter(**kwargs)` | Shortcut for `add_trace(Scatter(**kwargs))`. |
| `update_layout(**kwargs)` | Update layout — supports Plotly's magic-underscore kwargs (`xaxis_title=`, `line_color=`, ...). |
| `update_xaxes(**kwargs)` / `update_yaxes(**kwargs)` | Update axis properties. |
| `.data` / `.layout` | Read-only access to traces / layout. |
| `to_dict()` / `to_json()` | Plotly JSON spec. |
| `to_html(full_html, include_plotlyjs)` | HTML string (`"cdn"` / `"inline"` / `False`). |
| `write_html(path)` | Write the figure to an HTML file. |
| `show()` | Open the figure in the default browser. |
| `to_plotly_figure()` | Convert to a real `plotly.graph_objects.Figure` (requires `pip install plotly`). |

`Figure` also implements `_repr_html_`, so it renders inline in Jupyter.

### `plothero.graph_objects.Scatter`

Accepts the same keywords as `plotly.graph_objects.Scatter` — `x`, `y`,
`mode`, `name`, `line`, `marker`, `opacity`, `text`, `fill`,
`hovertemplate`, magic-underscore shortcuts (`line_color=`, `marker_size=`,
...). Anything not explicitly modeled is passed straight through to the
Plotly.js trace spec.

Two extra keywords control the Rust-accelerated downsampling (not part of
real Plotly, additive only):

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `downsample_threshold` | `int` | `5000` | Downsample when `len(x) > threshold`. |
| `downsample_method` | `DownsampleMethod` | `MINMAX` | `MINMAX` (preserves peaks/troughs — best for biomedical signals), `LTTB` (best visual fidelity for smooth signals), or `NONE`. |

```python
from plothero import DownsampleMethod
import plothero.graph_objects as go

go.Scatter(x=t, y=y, mode="lines", downsample_method=DownsampleMethod.LTTB,
           downsample_threshold=2_000)
```

### Standalone downsampling functions

```python
from plothero import lttb_downsample, minmax_downsample
import numpy as np

t = np.linspace(0, 10, 1_000_000, dtype=np.float64)
y = np.sin(t)

t_small, y_small = lttb_downsample(t, y, threshold=2_000)
t_small, y_small = minmax_downsample(t, y, n_out=2_000)
```

### Migrating from `plotly`

```diff
-import plotly.graph_objects as go
+import plothero.graph_objects as go
```

Trace/layout construction, `add_trace`, `update_layout`, `to_html`, `show`,
and Jupyter rendering all behave the same way. Only `Scatter` is implemented
so far (covers line/marker plots and time series — datetime `x` "just
works"). Multi-trace figures with `plot_bgcolor`, `legend`, `margin`, custom
`hovertemplate`, etc. are supported via passthrough kwargs.

---

## Architecture

```
plothero/
├── src/lib.rs              Rust: lttb_downsample, minmax_downsample (PyO3 + numpy)
├── Cargo.toml               Rust package (pyo3 = "0.21", numpy = "0.21")
├── pyproject.toml           Build: maturin >= 1.4
└── plothero/
    ├── __init__.py          Re-exports the public API
    ├── graph_objects.py     Plotly-compatible Figure / Scatter / Layout
    └── downsample.py        Rust dispatch + pure-Python fallback + DownsampleMethod
```

The Rust module is compiled as `plothero._core` and used transparently by
`Scatter.downsample()`. If the compiled extension is absent, the
pure-Python fallback in `downsample.py` is used automatically — same
results, slower on large arrays. Check which backend is active with:

```python
from plothero import rust_available
print(rust_available())
```

---

## Development

Everything below assumes you've cloned the repo and are working from its root.

### 1. Set up a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
```

### 2. Install the Rust toolchain (one-time)

```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source "$HOME/.cargo/env"
rustc --version   # sanity check
```

### 3. Install dev dependencies and build the extension

```bash
pip install -e ".[dev]"     # maturin, pytest, pandas, plotly
maturin develop              # debug build, fast to compile, slower at runtime
# or: maturin develop --release   # optimized build, use this for benchmarking
```

`maturin develop` compiles `src/lib.rs` and installs the resulting extension
as `plothero._core` directly into your active virtual environment — no
`pip install` round-trip needed. Confirm it worked:

```bash
python -c "from plothero import rust_available; print(rust_available())"  # True
```

If you skip steps 2–3, `plothero` still imports and works correctly — it
silently uses the pure-Python fallback in `downsample.py` instead. That's
fine for working on `graph_objects.py`, but you'll want the Rust extension
built when touching `src/lib.rs` or benchmarking large signals.

### 4. Rebuild after editing Rust code

Re-run `maturin develop` (or `--release`) any time you change `src/lib.rs` —
Python code changes under `plothero/` take effect immediately, no rebuild
needed.

### 5. Run the tests

```bash
pytest              # run the full suite
pytest -v            # verbose, one line per test
pytest tests/test_downsample.py   # just the downsampling algorithms
pytest -k datetime   # only tests matching "datetime"
```

The test suite (`tests/`) covers both layers:

- `tests/test_downsample.py` — LTTB and Min/Max downsampling correctness
  (shape preservation, peak/trough retention, edge cases). These tests run
  against whichever backend is active (Rust if built, pure-Python
  otherwise), so run them both before and after `maturin develop` if you
  change `src/lib.rs`.
- `tests/test_graph_objects.py` — the Plotly-compatible API surface:
  `Scatter`/`Layout`/`Figure` construction, magic-underscore expansion,
  datetime handling, HTML/JSON output.

---

## Roadmap

- Additional trace types (`Bar`, `Heatmap`) beyond `Scatter`
- Multi-panel figures (`make_subplots`)
- Desktop GUI rendering target (Qt/GTK), alongside the current browser/Jupyter target
