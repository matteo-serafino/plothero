# Installation

## Requirements

- Python ≥ 3.9
- [Rust toolchain](https://rustup.rs) (only if you're compiling the extension yourself)

Without the compiled Rust extension, plothero still works via a pure-Python
fallback — identical output, ~10-50× slower on large arrays. This is fine
for small traces or for exploring the API; build the extension before
working with multi-million-point signals.

## From GitHub (small team, everyone has Rust)

```bash
pip install "git+https://github.com/YOUR-ORG/plothero.git"

# pinned to a tag or commit
pip install "git+https://github.com/YOUR-ORG/plothero.git@v0.1.0"
```

`pip` reads `pyproject.toml`, installs `maturin` automatically (it's a build
requirement), and compiles the Rust extension during install. Rust must
already be on the machine — pip cannot install the toolchain for you.

## Local development

See [Development](development.md) for the full clone → venv → build → test
workflow. Short version:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
maturin develop --release
pytest
```

## Verifying the Rust extension is active

```python
from plothero import rust_available
print(rust_available())  # True once the extension is compiled
```
