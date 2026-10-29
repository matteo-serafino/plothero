# plothero walkthrough

A series of scripts that go through every plothero feature on a real, heavy
signal: the
[UCI Individual Household Electric Power Consumption](https://archive.ics.uci.edu/dataset/235/individual+household+electric+power+consumption)
dataset. It holds one measurement per minute from a house near Paris,
December 2006 to November 2010: about 2 million samples per channel, with
real timestamps.

The first script downloads the dataset (about 20 MB) and caches it in
`examples/walkthrough/data/`.

## Setup

Follow the [Development](../../README.md#development) section of the main
README (virtual environment, Rust toolchain, building the extension), with
two differences:

```bash
pip install -e ".[dev,examples]"   # also installs pandas and plotly
maturin develop --release          # release build
```

Use `--release`: a debug build is several times slower and makes the
benchmark in `04_benchmark.py` misleading.

## The scripts

Run them in order from the repository root, e.g.
`python examples/walkthrough/02_overview.py`.

| Script | What it shows |
|--------|---------------|
| `01_check_install.py` | Version, Rust backend check, dataset download and summary |
| `02_overview.py` | 2 million points, one figure per downsampling method, with interactive full-resolution zoom |
| `03_downsampling_methods.py` | `NONE` / `MINMAX` / `LTTB` / `M4` side by side on one week |
| `04_benchmark.py` | Standalone downsampling functions, Rust vs pure-Python timing |
| `05_subplots.py` | `make_subplots` with five full-length channels (10M+ samples), downsampled with M4 |
| `06_bar_profiles.py` | `Bar` charts of the daily and weekly consumption profile |
| `07_heatmap.py` | `Heatmap` of four years, day × hour |
| `08_plotly_style.py` | Plotly-style dict traces and passthrough keywords |
| `09_export.py` | `write_html`, `to_dict`, `to_plotly_figure` (files go to `output/`) |
| `10_detached_show.py` | `show()` (detached, the default) and `show(detached=False)` (in-process) in one processing script |

Every script except `01` and `09` ends with `fig.show()`. It serves the
figure from a background viewer process and opens your browser. Each zoom or
pan re-fetches the visible window from the full-resolution data, so you can
zoom from four years down to individual minutes. The script itself finishes
right away while the plots stay usable, and each viewer stops on its own
shortly after you close its browser tab.

`fig.show(detached=False)` serves the figure from the script's own process
instead, which then stays alive until you press Ctrl+C (Python prints a
short `KeyboardInterrupt` notice, which is expected). `10_detached_show.py`
shows both modes side by side.

`common.py` holds the shared dataset loader.

## Using your own signal

Every script works with any 1-D signal. `y` is a numeric array; `x` is
optional and can be numeric, `datetime64`, or a pandas `DatetimeIndex`. For
example, to load a CSV with a `time` column:

```python
df = pd.read_csv("my_signal.csv", parse_dates=["time"], index_col="time")
```
