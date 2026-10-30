# Installation

## Requirements

- Python ≥ 3.9
- [Rust toolchain](https://rustup.rs) (`rustc` + `cargo`): only needed for
  local development or building from source. It is not required when
  `pip install plothero` finds a prebuilt wheel for your platform (see
  [From PyPI](#from-pypi)).

Without the compiled Rust extension, plothero still works via a pure-Python
fallback with identical output. LTTB is about 60× slower without Rust;
MinMax and M4 run at about the same speed (see
[Rust vs. pure-Python](guide/downsampling.md#rust-vs-pure-python)). Build
the extension before using LTTB on multi-million-point signals.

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

**`could not amend shell profile: '~/.bash_profile': ... Permission denied`**
— the rustup installer failed to add the `cargo env` line to
`~/.bash_profile` because that file isn't owned by you (or isn't
writable). Rust itself is still installed correctly; you just need
`cargo env` sourced from a profile file your shell actually reads. If
you use zsh (the macOS default), add it to `~/.zprofile` instead:

```bash
echo '. "$HOME/.cargo/env"' >> ~/.zprofile
```

Open a new terminal (or `source ~/.zprofile`) and `rustc --version`
should work.

## From PyPI

```bash
pip install plothero
```

Prebuilt wheels ship the compiled Rust extension, so no Rust toolchain is
needed on the machine installing the package. Each wheel targets the stable
Python ABI (`abi3`), so one wheel per platform covers Python 3.9 and newer.

| Platform | Architectures |
|---|---|
| Linux (manylinux) | x86_64, aarch64 |
| macOS | x86_64 (Intel), arm64 (Apple Silicon) |
| Windows | x64 |

### Platforms without a prebuilt wheel

On any other platform (for example musl-based Linux such as Alpine, or
Windows on ARM), pip downloads the source distribution and compiles the
extension during installation. This requires the Rust toolchain (see
[Installing Rust and Cargo](#installing-rust-and-cargo)) and takes longer
than installing a wheel.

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
import plothero as ph
print(ph.rust_available())  # True once the extension is compiled
```
