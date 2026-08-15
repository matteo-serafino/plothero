# Development

Everything below assumes you've cloned the repo and are working from its root.

## 1. Set up a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
```

## 2. Install the Rust toolchain (one-time)

```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source "$HOME/.cargo/env"
rustc --version   # sanity check
```

## 3. Install dev dependencies and build the extension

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

## 4. Rebuild after editing Rust code

Re-run `maturin develop` (or `--release`) any time you change `src/lib.rs` —
Python code changes under `plothero/` take effect immediately, no rebuild
needed.

## 5. Run the tests

```bash
pytest              # run the full suite
pytest -v            # verbose, one line per test
pytest tests/test_downsample.py   # just the downsampling algorithms
pytest -k datetime   # only tests matching "datetime"
```

The test suite (`tests/`) covers both layers:

- `tests/test_downsample.py` — LTTB, Min/Max, and M4 downsampling correctness
  (shape preservation, peak/trough retention, edge cases). These tests run
  against whichever backend is active (Rust if built, pure-Python
  otherwise), so run them both before and after `maturin develop` if you
  change `src/lib.rs`.
- `tests/test_graph_objects.py` — the Plotly-compatible API surface:
  `Scatter`/`Layout`/`Figure` construction, magic-underscore expansion,
  datetime handling, HTML/JSON output.

## 6. Work on the docs

This site is built with [MkDocs](https://www.mkdocs.org/) +
[Material](https://squidfunk.github.io/mkdocs-material/) +
[mkdocstrings](https://mkdocstrings.github.io/) (API pages under `docs/api/`
are generated from docstrings in `plothero/graph_objects.py` and
`plothero/downsample.py` — edit the docstrings, not the `.md` files, to
change their content).

```bash
pip install -e ".[docs]"
mkdocs serve   # live-reloading preview at http://127.0.0.1:8000
mkdocs build   # static site in site/
```
