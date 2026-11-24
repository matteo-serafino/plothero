"""Step 1: check the installation and download the dataset.

Prints the plothero version, whether the Rust extension is loaded, and a
summary of the dataset (downloaded on first run, about 20 MB).

Run: python examples/walkthrough/01_check_install.py
"""

from common import ZIP_PATH, load_household_power

import plothero as ph

print("plothero", ph.__version__)
print("Rust extension loaded:", ph.rust_available())
if not ph.rust_available():
    print("  -> using the pure-Python fallback. Build the extension with: maturin develop --release")

df = load_household_power()
print(f"\nDataset cached at {ZIP_PATH}")
print(f"{len(df):,} samples per channel, from {df.index[0]} to {df.index[-1]}")
print("Channels:", ", ".join(df.columns))
print(df.head())
