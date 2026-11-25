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

## Verifying a download

Every wheel and sdist on PyPI is built and published by the
[release workflow](https://github.com/matteo-serafino/plothero/blob/main/.github/workflows/release.yml)
and carries two signed attestations that tie the file to the commit and
workflow run that produced it.

**PyPI provenance ([PEP 740](https://peps.python.org/pep-0740/)).** The
workflow publishes with
[Trusted Publishing](https://docs.pypi.org/trusted-publishers/), so PyPI
stores an attestation for each file. Open a file on
[pypi.org/project/plothero/#files](https://pypi.org/project/plothero/#files)
and look at **Provenance**, or verify it from the command line with
[`pypi-attestations`](https://pypi.org/project/pypi-attestations/):

```bash
pip install pypi-attestations
pypi-attestations verify pypi --repository https://github.com/matteo-serafino/plothero \
    pypi:plothero-X.Y.Z-cp39-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.whl
```

**GitHub build provenance.** The same files are also attested on GitHub
([SLSA](https://slsa.dev/) build provenance). Download a file and check it
with the [GitHub CLI](https://cli.github.com/):

```bash
pip download plothero --no-deps --only-binary :all: -d dist
gh attestation verify dist/plothero-*.whl --repo matteo-serafino/plothero
```

The attestations are listed under
[Attestations](https://github.com/matteo-serafino/plothero/attestations)
on GitHub. Releases before 0.3.0-rc.1 (including 0.3.0-beta.1) have no
attestations.

!!! note "0.3.0-rc.2 has PyPI provenance only"
    0.3.0-rc.1 was never published to PyPI. 0.3.0-rc.2 carries PyPI
    provenance (PEP 740) only, with no GitHub build provenance, because the
    repository is private. `gh attestation verify` does not work for this
    release.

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
