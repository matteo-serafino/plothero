"""Step 4: standalone downsampling functions and the Rust speedup.

The algorithms are also available as plain functions that take numeric x/y
arrays and return the decimated pair.

Each algorithm exists twice: in Rust (src/lib.rs) and as a pure-Python
fallback (plothero/downsample.py), with identical output. This script times
both on the full 2-million-sample channel, importing the private fallbacks
directly just for the comparison.

LTTB is a sequential loop, so Rust gives it a large speedup. The MinMax and
M4 fallbacks are already vectorized with numpy, so both backends land close
together. Build with `maturin develop --release`: a debug build is several
times slower and makes this benchmark misleading.

Run: python examples/walkthrough/04_benchmark.py
"""

import time

import pandas as pd

import plothero as ph
from common import load_household_power

df = load_household_power()
x = (df.index - df.index[0]).total_seconds().to_numpy()  # seconds since the first sample
y = df["Global_active_power"].to_numpy()

for name, fn in [("lttb", ph.lttb_downsample), ("minmax", ph.minmax_downsample), ("m4", ph.m4_downsample)]:
    x_out, y_out = fn(x, y, 2_000)
    print(f"{name:>6}: {len(x):,} -> {len(x_out):,} points")


def best_of(fn, repeat=3):
    """Fastest of `repeat` runs of fn(x, y, 5_000), in milliseconds."""
    times = []
    for _ in range(repeat):
        start = time.perf_counter()
        fn(x, y, 5_000)
        times.append(time.perf_counter() - start)
    return min(times) * 1e3


rows = []
for name, rust_fn, python_fn in [
    ("LTTB", ph.lttb_downsample, ph.downsample._lttb_py),
    ("MINMAX", ph.minmax_downsample, ph.downsample._minmax_py),
    ("M4", ph.m4_downsample, ph.downsample._m4_py),
]:
    row = {"method": name, "python_ms": best_of(python_fn)}
    if ph.rust_available():
        row["rust_ms"] = best_of(rust_fn)
        row["speedup"] = row["python_ms"] / row["rust_ms"]
    rows.append(row)

benchmark = pd.DataFrame(rows).set_index("method")
print(f"\nDownsampling {len(y):,} samples to 5,000:")
print(benchmark.round(1).to_string())

fig = ph.Figure()
fig.add_bar(x=benchmark.index.to_numpy(), y=benchmark["python_ms"].to_numpy(),
            name="Pure Python", marker_color="#ffaa00")
if "rust_ms" in benchmark:
    fig.add_bar(x=benchmark.index.to_numpy(), y=benchmark["rust_ms"].to_numpy(),
                name="Rust", marker_color="#2f5fb3")
fig.update_layout(title=f"Downsampling {len(y):,} samples to 5,000",
                  yaxis_title="Time (ms, lower is better)", barmode="group")
fig.show()
