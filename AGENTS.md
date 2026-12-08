# AGENTS.md

This file provides guidance to coding agents working in this repository.

## What this is

`plothero` is a Plotly-compatible plotting library for heavy signals: Rust core (downsampling), Python API (`plothero.graph_objects` mirrors `plotly.graph_objects`). Traces above a size threshold (default 5,000 points) are automatically decimated with a Rust-accelerated LTTB, Min/Max, or M4 algorithm before being handed to Plotly.js, so multi-million-point signals still pan/zoom smoothly in the browser.

## Commands

```bash
# One-time setup
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"            # maturin, pytest, pandas, plotly
maturin develop                     # debug build of the Rust extension (fast compile)
maturin develop --release           # optimized build, use for benchmarking

# Tests
pytest                              # full suite
pytest -v
pytest tests/test_downsample.py     # one file
pytest -k datetime                  # by keyword

# Lint
ruff check                          # config in [tool.ruff] in pyproject.toml (E, W, F, I, B, NPY, RUF, PT; line length 120; E501 and E722 enforced)
ruff check --fix                    # also sorts imports: built-in, third party, plothero

# Docs (MkDocs + Material + mkdocstrings)
pip install -e ".[docs]"
mkdocs serve                        # live preview at http://127.0.0.1:8000
mkdocs build
```

No format command is configured in this repo.

Rebuild with `maturin develop` any time `src/lib.rs` changes — Python changes under `plothero/` take effect immediately without a rebuild. If the Rust extension isn't built, the package still imports and works via the pure-Python fallback in `downsample.py` (same results; LTTB ~60x slower, MinMax/M4 about the same speed since their fallbacks are vectorized numpy); check the active backend with `plothero.rust_available()`.

API docs under `docs/api/` are generated from docstrings in `plothero/graph_objects.py` and `plothero/downsample.py` — edit the docstrings, not the `.md` files.

## Architecture

```
src/lib.rs                  Rust: lttb_downsample, minmax_downsample, m4_downsample (PyO3 + numpy), compiled as plothero._core
plothero/
├── __init__.py              Re-exports the public API
├── graph_objects.py         Plotly-compatible Figure / Scatter / Bar / Heatmap / Layout
├── subplots.py               Plotly-compatible make_subplots (multi-panel figures)
├── downsample.py             Dispatches to plothero._core when available, else pure-Python fallback
└── _viewer.py                Detached viewer process behind Figure.show() (python -m plothero._viewer)
```

Two layers, one contract: every downsampling algorithm exists twice, once in `src/lib.rs` (Rust, via PyO3) and once in `plothero/downsample.py` (`_lttb_py`/`_minmax_py`/`_m4_py`, pure Python). Both must produce identical output. `downsample.py` tries to import `plothero._core` and sets `RUST_AVAILABLE` accordingly; `lttb_downsample()`/`minmax_downsample()`/`m4_downsample()` branch on that flag. When changing an algorithm (or adding a new one), change both implementations and run the test suite against both backends (before and after `maturin develop`).

`graph_objects.py` implements a Plotly-compatible surface, not a Plotly wrapper. `Figure`/`Scatter`/`Bar`/`Heatmap`/`Layout` reimplement enough of the real `plotly.graph_objects` API (including "magic underscore" kwarg expansion, e.g. `xaxis_title=` -> `{"xaxis": {"title": ...}}`, via `NESTED_PREFIXES`/`FLAT_KEYS`) that code written for real Plotly mostly works after swapping the import. Anything not explicitly modeled is passed straight through to the Plotly.js JSON spec. `Scatter` triggers downsampling automatically once `len(x) > downsample_threshold`, calling into `downsample.py`.

`subplots.py`'s `make_subplots` builds a `Figure` pre-populated with a grid of axes (row 1 = top, 1-indexed, matching Plotly convention) and reuses `graph_objects._axis_suffix` to map `(row, col)` to Plotly's `xaxis`/`xaxis2`/`xaxis3`/... naming scheme. `Figure.add_trace`/`update_xaxes`/`update_yaxes` accept `row=`/`col=` to route to a specific panel.

`Figure.show()` serves the page plus a `/downsample` endpoint (zoom-triggered re-downsampling via `Scatter.resample_range`) through one HTTP handler, `graph_objects._make_request_handler`, used by two hosts. The default host is `plothero/_viewer.py`: `launch()` writes the rendered HTML and each decimated trace's full-resolution arrays (`.npz` plus a JSON manifest, no pickling) to a temp dir, then starts `python -m plothero._viewer <dir>` detached from the parent (new session on POSIX, `DETACHED_PROCESS` on Windows). The child loads the payload, deletes the temp dir, prints its URL on stdout for the parent, and exits once the page's heartbeats and `pagehide` beacon say no tab is left (`PageTracker`). The page side of zooming is `graph_objects._DYNAMIC_RESAMPLE_JS`: each fetch is padded by `DYNAMIC_RESAMPLE_PAD` visible spans per side and kept in a per-trace LRU cache of `DYNAMIC_RESAMPLE_CACHE_SIZE` windows, so panning rarely waits on the server; `tests/test_resample_js.py` runs it in Node. `show(detached=False)` keeps the older in-process host, `_serve_figure_locally`, on a non-daemon thread. Lifecycle timeouts are module constants in `_viewer.py` and keyword arguments of `launch()`, so tests can shorten them.

`Scatter`, `Bar`, and `Heatmap` are implemented as trace types. Only `Scatter` is downsampled (line/marker plots, time series with automatic `datetime64`/`DatetimeIndex` handling); `Bar` and `Heatmap` pass their data through as-is.

## Git contract
- Commit messages follow **Conventional Commits**.
- Branch names follow **[Conventional Branch](https://conventional-branch.github.io/)**: `<type>/<description>`, with type `feat/`, `fix/`, `hotfix/`, `release/`, or `chore/`. Prefer `feat/` and `fix/` over their long forms `feature/` and `bugfix/`, to match the Conventional Commits types. Use lowercase letters, digits, and single hyphens; dots only in release versions (e.g. `release/v1.2.0`). Include the issue number when there is one (e.g. `feat/issue-23-pan-cache`).
- Signed commits: yes.
- Co-Authored-By trailer: no.
- PR descriptions: always use the template in `.github/PULL_REQUEST_TEMPLATE.md` (`### Aim`, `### Changes`, `### Description`).
- PR descriptions: no "🤖 Generated with [Claude Code]" footer and no Claude session link.
- **Integration:** every change reaches `main` through a pull request. **Squash merge only.** History stays linear, with no merge commits on `main`. No direct pushes or force pushes to `main`. `.github/rulesets/main.json` enforces this.

## Documentation contract
* Update the README.md when major changes have been applied
* Update the documentation in docs folder
* Update the `CHANGELOG.md` for the next release