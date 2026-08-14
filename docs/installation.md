# Installation

## Requirements

- Python ≥ 3.9
- [Rust toolchain](https://rustup.rs) (`rustc` + `cargo`) — only needed for
  local development or building from source; not required when installing
  prebuilt wheels via `pip install plothero`

Without the compiled Rust extension, plothero still works via a pure-Python
fallback — identical output, ~10-50× slower on large arrays. This is fine
for small traces or for exploring the API; build the extension before
working with multi-million-point signals.

### Installing Rust and Cargo

Only needed for local development / building from source. Install via
[rustup](https://rustup.rs):

```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source "$HOME/.cargo/env"
rustc --version   # sanity check
```

macOS users can alternatively run `brew install rust`. If `maturin develop`
fails with `rustc, the rust compiler, is not installed or not in PATH`,
Rust hasn't been installed yet, or the current shell hasn't picked up
`~/.cargo/env` — install it (or re-run `source "$HOME/.cargo/env"`) and
try again.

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
