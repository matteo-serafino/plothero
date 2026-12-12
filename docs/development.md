# Development

Everything below assumes you've cloned the repo and are working from its root.

Pull request numbers in commit subjects before 2026-12-12 refer to the old, private repository, not to this one.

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
pip install -e ".[dev]"     # maturin, pytest, pytest-cov, pandas, plotly, ruff
maturin develop              # debug build, fast to compile, slower at runtime
# or: maturin develop --release   # optimized build, use this for benchmarking
```

`maturin develop` compiles `src/lib.rs` and installs the resulting extension
as `plothero._core` directly into your active virtual environment — no
`pip install` round-trip needed. Confirm it worked:

```bash
python -c "import plothero as ph; print(ph.rust_available())"  # True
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
- `tests/test_resample_js.py`: the zoom/pan page script (padded fetches,
  the pan cache, stale responses), run in Node with a fake Plotly.js
  (`tests/resample_harness.js`). Skipped when `node` is not installed.

### Lint

```bash
ruff check          # lint the whole repo
ruff check --fix    # also apply safe fixes, such as sorting imports
```

`ruff` is the only linter. It is configured under `[tool.ruff]` in
`pyproject.toml`: pycodestyle (`E`, `W`), pyflakes (`F`), import order
(`I`), flake8-bugbear (`B`), NumPy-specific rules (`NPY`) and ruff-specific
rules (`RUF`), pytest style (`PT`: every `pytest.raises` pins its error with `match=`), with a line length of 120, with `E501` (line too long) and `E722` (bare `except:`) enforced. Imports are
grouped as built-in, third party, then `plothero`. Virtualenvs, build
output and `.claude` worktrees are excluded. The full check before a pull
request is `maturin develop && pytest && ruff check`.

### Coverage

```bash
pytest --cov --cov-report=term-missing
```

This prints line coverage for the total and for each module under
`plothero/`, with the missing line numbers. The settings live in
`[tool.coverage.*]` in `pyproject.toml`. Coverage is opt-in: `--cov` is not
in `addopts`, so a plain `pytest` works without `pytest-cov` installed
(the release workflow relies on this).

`plothero/_viewer.py` runs in a child process (`python -m plothero._viewer`).
Coverage measures it too, through coverage's subprocess support
(`patch = ["subprocess"]`, which needs `coverage` 7.10 or newer, and
`parallel = true`). `pytest-cov` combines the per-process data files at
the end of the run.

The report fails when total coverage drops below 95% (`fail_under = 95` in
`[tool.coverage.report]`), so the command above exits non-zero below the
floor. Add tests for new code instead of lowering it.

The Rust extension changes what is measured: `_lttb_py`, `_minmax_py` and
`_m4_py` in `downsample.py` run only without it. To measure the pure-Python
fallback, remove the compiled extension (`plothero/_core*.so`, or
`_core*.pyd` on Windows) and run the same command. Check with
`python -c "import plothero as p; print(p.rust_available())"`, then run
`maturin develop` to restore it. Coverage of `src/lib.rs` is out of scope.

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

## 7. Releasing

Releases start from the GitHub UI. Publishing a GitHub release runs the
[`release.yml`](https://github.com/matteo-serafino/plothero/blob/main/.github/workflows/release.yml)
workflow, which builds the wheels and the sdist, tests every wheel,
publishes to PyPI, and updates the release.

**What the workflow does:**

- **Builds** one `abi3` wheel per platform (Linux x86_64 and aarch64,
  macOS x86_64 and arm64, Windows x64), covering Python 3.9 and newer,
  plus the sdist.
- **Tests** each wheel on a native runner: it installs the wheel into a
  clean environment, checks `plothero.rust_available()`, and runs the test
  suite with Python 3.9 and the newest stable Python.
- **Attests** every wheel and the sdist with a GitHub build provenance
  attestation (`actions/attest-build-provenance`), only when the repository
  is public.
- **Publishes** to PyPI with
  [Trusted Publishing](https://docs.pypi.org/trusted-publishers/) (no API
  token), which also uploads a
  [PEP 740](https://peps.python.org/pep-0740/) attestation for each file.
  It then attaches the wheels and the sdist to the GitHub release and
  replaces its notes with the matching `CHANGELOG.md` section.

Users can check where a file came from with the steps in
[Verifying a download](installation.md#verifying-a-download).

The workflow runs only when a release is published. Drafts, tag pushes,
pull requests, and pushes to `main` do not trigger it. Nothing is
uploaded to PyPI unless every build and test job passes.

**To cut a release:**

1. Set the new version in `Cargo.toml` (the package version is read from
   there).
2. In `CHANGELOG.md`, rename `## [Unreleased]` to `## [X.Y.Z] - YYYY-MM-DD`
   and add a fresh, empty `## [Unreleased]` section above it. The section
   body becomes the GitHub release notes.
3. Land these changes on `main`.
4. On GitHub, open **Releases > Draft a new release**, create the tag
   `vX.Y.Z` on `main`, set the title, and click **Publish release**. The
   notes you type are replaced by the `CHANGELOG.md` section once the
   workflow succeeds.

The workflow fails before building anything if the release tag differs
from `v` plus the version in `Cargo.toml`, or if `CHANGELOG.md` has no
`## [X.Y.Z]` section. Because the release is already public at that
point, a failed run leaves it without files and with nothing on PyPI.
Delete the release and its tag, fix the problem, and publish the release
again.

### One-time PyPI setup

The publish job authenticates to PyPI with
[Trusted Publishing](https://docs.pypi.org/trusted-publishers/): GitHub
issues a short-lived OIDC token for the run, and PyPI accepts it only from
the repository, workflow, and environment registered on the project. No
API token is stored in GitHub.

!!! warning "Configure the trusted publisher before the next release"
    Without it, the publish job fails and nothing is uploaded to PyPI.
    Delete the release and its tag, add the trusted publisher, and publish
    the release again.

1. On PyPI, open the `plothero` project, then
   **Manage > Publishing > Add a new publisher > GitHub**, and enter:

    | Field | Value |
    |---|---|
    | Owner | `matteo-serafino` |
    | Repository name | `plothero` |
    | Workflow name | `release.yml` |
    | Environment name | `pypi` |

2. Optionally, create an environment named `pypi` under
   **Settings > Environments** on GitHub and add required reviewers, so
   each upload waits for a manual approval. The publish job runs in that
   environment either way; GitHub creates it on first use if it does not
   exist.

Once a release has gone out through Trusted Publishing, remove the old
token: delete the `PYPI_API_TOKEN` secret under
**Settings > Secrets and variables > Actions** on GitHub, and revoke the
token under **Account settings > API tokens** on PyPI.

### Security

- [`SECURITY.md`](https://github.com/matteo-serafino/plothero/blob/main/SECURITY.md)
  explains how to report a vulnerability privately. Reports arrive as
  GitHub Security Advisories, which requires **Private vulnerability
  reporting** to be enabled under **Settings > Code security** on GitHub.
- [Dependabot](https://github.com/matteo-serafino/plothero/blob/main/.github/dependabot.yml)
  opens a weekly pull request that bumps the GitHub Actions used in
  `.github/workflows/`.

## Repository rulesets

Two GitHub rulesets are versioned in `.github/rulesets/`. Nothing applies them
automatically. A repository admin runs the commands below.

- `main.json` protects the default branch. It blocks deletion and force pushes,
  requires linear history and signed commits, and requires a pull request with
  0 approvals and squash merge only. Repository admins can bypass the pull
  request rule only.
- `release-tags.json` protects tags matching `v*`. It blocks creation, update
  and deletion, except for repository admins.

Rulesets need a public repository on the free GitHub plan. The rulesets set no
required status checks yet. They will be added once CI runs on pull requests
(AGT-37).

Run the commands from the repository checkout. `gh` fills `{owner}/{repo}` from the current repo.

```bash
# Create a ruleset
gh api -X POST repos/{owner}/{repo}/rulesets --input .github/rulesets/main.json
gh api -X POST repos/{owner}/{repo}/rulesets --input .github/rulesets/release-tags.json

# List rulesets and find their ids
gh api repos/{owner}/{repo}/rulesets --jq '.[] | {id, name, target, enforcement}'

# Update a ruleset after editing its file
gh api -X PUT repos/{owner}/{repo}/rulesets/<id> --input .github/rulesets/main.json
```

Set the merge settings of the repository to match: squash only, and delete head
branches after merge.

```bash
gh repo edit --enable-squash-merge --enable-merge-commit=false --enable-rebase-merge=false --delete-branch-on-merge
```

## Agent team (maintainers only)

The repo ships the files of a Claude Code agent team (`.claude/`, `.mcp.json`,
`CLAUDE.md`, `AGENTS.md`). The team is opt-in: a fresh clone opens a normal
Claude Code session, with no custom agent and no Linear MCP server enabled.
Contributors can ignore this section.

Maintainers enable the team by adding these keys to `.claude/settings.local.json`,
which is gitignored and never committed:

```json
{
  "agent": "lead",
  "enabledMcpjsonServers": ["linear"]
}
```

Changes to `/.claude/`, `/.mcp.json`, `/CLAUDE.md`, `/AGENTS.md` and `/.github/`
require review from the code owner listed in `.github/CODEOWNERS`.
