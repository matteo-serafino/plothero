# Installation

## Requirements

- Python ≥ 3.9
- [Rust toolchain](https://rustup.rs) — only needed for local development or
  building from source; not required when installing prebuilt wheels via
  `pip install plothero`

Without the compiled Rust extension, plothero still works via a pure-Python
fallback — identical output, ~10-50× slower on large arrays. This is fine
for small traces or for exploring the API; build the extension before
working with multi-million-point signals.

## From PyPI

```bash
pip install plothero
```

Prebuilt wheels ship the compiled Rust extension, so no Rust toolchain is
needed on the machine installing the package.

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
