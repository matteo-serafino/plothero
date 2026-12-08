# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- GitHub rulesets for `main` and `v*` release tags in `.github/rulesets/`, with the
  commands to apply them in `docs/development.md`.

### Changed

- The Git contract in `AGENTS.md` now says every change reaches `main` through a
  pull request with a squash merge. Direct and force pushes to `main` are not
  allowed. `.github/rulesets/main.json` enforces the rule.
- The engineer reviews, and QA verifies, pull requests from every teammate
  who makes changes (developer, designer, marketing, scientist), including
  non-code work such as docs, copy, design specs and method notes. The long
  line in the git-protocol skill is rewrapped.

## [0.3.0] - 2026-12-07

### Added

- Ruff rule set `PT` (flake8-pytest-style) is now enforced. Every
  `pytest.raises` in the tests pins the exact error message with `match=`,
  combined asserts are split and `parametrize` names are tuples.
- Ruff rule sets `B` (bugbear), `NPY` (NumPy) and `RUF` (ruff-specific) are
  now enforced, alongside `E`, `W`, `F` and `I`. The few hits were fixed
  (sorted `__all__`, unused `noqa` comments, unused unpacked variables and
  the legacy `np.random` call in the example).
- A 95% total coverage floor (`fail_under = 95`): the coverage command
  fails when coverage drops below it. See the development docs.
- Provenance for release files. The release workflow signs every wheel and
  the sdist with a GitHub build provenance attestation
  (`actions/attest-build-provenance`), verifiable with
  `gh attestation verify`, and PyPI now stores a PEP 740 attestation for
  each file. See "Verifying a download" in the installation docs.
- `SECURITY.md` with the supported versions and how to report a
  vulnerability privately through GitHub Security Advisories.
- Dependabot configuration (`.github/dependabot.yml`) that keeps the
  GitHub Actions in the workflows up to date.
- Pan cache for `Figure.show()` (#23). Each zoomed-in `/downsample` fetch
  now covers one visible span on each side of the view
  (`DYNAMIC_RESAMPLE_PAD`), so panning shows real data at once instead of
  an empty plot while the next fetch runs. The page keeps the last 8
  fetched windows per trace (`DYNAMIC_RESAMPLE_CACHE_SIZE`) and reuses one
  that covers the view at a similar zoom level
  (`DYNAMIC_RESAMPLE_ZOOM_TOLERANCE`), so panning back needs no request.
  Near a window's edge, the next window is prefetched in the background.
- `tests/test_resample_js.py`: runs the zoom/pan page script in Node with a
  fake Plotly.js. Skipped when `node` is not installed.
- Coverage reporting for the Python package: `pytest-cov` in the `dev`
  extra and `[tool.coverage]` settings in `pyproject.toml`. Run
  `pytest --cov` for total and per-module line coverage with missing
  lines; the detached viewer subprocess is measured too. See
  `docs/development.md`.
- Team roles `designer`, `marketing` and `scientist` under `.claude/agents/`, the
  `team-dream` weekly memory review skill, and the team memory rules in
  `.claude/agent-memory/README.md`.
- Waitlist Worker for the "plothero for teams" page (`worker/`, D1 migration in
  `worker/migrations/`): `POST /api/waitlist` with honeypot, rate limit, daily cap, no IPs
  stored and 12-month retention.
- GitHub Sponsors links: `.github/FUNDING.yml` (shows the "Sponsor" button on the
  repo), a "Support plothero" section in the README and the docs home page, and a
  `Funding` entry in `[project.urls]`.
- "plothero for teams" docs page (`docs/teams.md`): sponsor tiers, consulting and
  support offers, and a waitlist form with a privacy notice and a thanks page,
  linked from the nav and the README. The form posts to the waitlist Worker at
  `/api/waitlist`.

### Changed

- `ruff` replaces `flake8` as the only linter (`ruff` in the `dev` extra,
  `[tool.ruff]` in `pyproject.toml`, `.flake8` removed). It keeps the same
  rules (E, W, F; line length 120, E501 and E722 enforced) and adds import
  order (`I`): built-in, third party, `plothero`. The check is now
  `ruff check`, and imports in `plothero/` and `examples/` were reordered.
- The release workflow publishes to PyPI with Trusted Publishing (OIDC)
  instead of the `PYPI_API_TOKEN` secret. A trusted publisher for
  `release.yml` and the `pypi` environment must be registered on PyPI
  before the next release.
- The `/downsample` endpoint now accepts up to 100 000 points per request
  (`MAX_RESAMPLE_POINTS`, was 50 000), to fit a padded window.
- A relayout that leaves the x-axis unchanged (e.g. a y-only zoom) no
  longer re-fetches, and a response that arrives after the view moved on
  is cached instead of overwriting the current view.
- Updated the `lead` role and the `git-protocol`, `jira-protocol` and `tracker-protocol`
  skills for the new roles and memory rules.
- Agent worktrees (`/.claude/worktrees/`) are now gitignored.
- The agent team is now opt-in. The tracked `.claude/settings.json` no longer sets
  `agent` or `enabledMcpjsonServers`, so a fresh clone opens a normal Claude Code
  session. Maintainers enable the team in the gitignored `.claude/settings.local.json`
  (see `docs/development.md`).

### Fixed

- `TestLaunch::test_start_failure_raises_and_cleans_up` no longer fails on Windows,
  where the `FileNotFoundError` message does not include the executable path.
  The test checks the exception type and `errno.ENOENT` on every OS, and the
  path only on POSIX.
- Bare `flake8` no longer lints virtualenvs, build output or `.claude` worktrees.

### Security

- Added `.github/CODEOWNERS` so changes to `/.claude/`, `/.mcp.json`, `/CLAUDE.md`,
  `/AGENTS.md` and `/.github/` need review from `@matteo-serafino`.

## [0.3.0-beta.1] - 2026-10-31

### Added

- `Bar` and `Heatmap` trace types in `plothero.graph_objects`, with
  `Figure.add_bar`/`Figure.add_heatmap` shortcuts. Both support
  magic-underscore kwargs, passthrough of unmodeled keywords, and
  `row=`/`col=` placement in `make_subplots` figures. They are never
  downsampled. `add_trace` and dict-based construction dispatch on `"type"`.
- Project logo in the README and on the docs home page, plus a header logo
  and favicon for the docs website (assets in `docs/assets/`).
- Docs website colors now match the logo (blue `#2f5fb3`, orange `#ffaa00`).
- `examples/walkthrough/`: a series of scripts that go through every feature
  on a real 2-million-sample signal (UCI household power dataset), from
  building the Rust extension to interactive zoom. New `examples` extra
  (`pip install -e ".[examples]"`) for their dependencies.
- Release workflow (`.github/workflows/release.yml`): publishing a GitHub
  release builds wheels for Linux (x86_64, aarch64), macOS (x86_64,
  arm64), and Windows (x64) plus the sdist, tests every wheel with Python
  3.9 and the newest stable Python, publishes to PyPI with an API token
  stored in the `PYPI_API_TOKEN` repository secret, and attaches the files
  to the release with the matching `CHANGELOG.md` section as notes.
- `Figure.show(detached=False)` keyword-only opt-out that serves the figure
  from a thread inside the calling process, as `show()` did before.
- `examples/walkthrough/10_detached_show.py`: plots the household power
  dataset with the detached `show()`, keeps processing, then plots the
  result with `show(detached=False)`. The walkthrough README now explains
  that the scripts finish while their plots stay usable.
- `examples/ppg.py`: a synthetic PPG signal (6 million samples at 64 Hz,
  about a day) built from a two-harmonic sawtooth pulse, a DC offset,
  slow heart rate variability, respiratory wander and modulation, drift,
  and noise, plotted once per downsampling method (`MINMAX`, `LTTB`, `M4`)
  with the detached `show()`.

### Changed

- Docs website moved to https://plothero.matteoserafino.com.
- The compiled extension is built against the stable Python ABI
  (`abi3-py39`), so a single wheel per platform supports Python 3.9 and
  every newer version, including releases that come out after the wheel
  was built.
- `Figure.show()` now serves the figure from a separate background viewer
  process (`plothero._viewer`) and returns immediately, so a script that
  processes data and then plots it exits normally while the figure stays
  open and zoom re-downsampling keeps working. The viewer exits on its own
  shortly after the last browser tab showing the figure is closed, or if
  no browser connects within about two minutes. Trace data is handed over
  through a temporary `.npz` file that the viewer deletes as soon as it has
  loaded it. If the viewer cannot be started, `show()` warns and falls back
  to the in-process server.
- Migrating from Plotly guide: `fig.show()` moved from "What behaves the
  same" to "What's different", covering the background viewer process,
  `detached=False`, and Plotly's unsupported `show()` arguments.
- The `/downsample` endpoint now answers `400` for a trace that is not a
  downsampled `Scatter` (for example a `Bar`), instead of dropping the
  connection.
- Project logo now has a transparent background, so it blends with the docs
  website theme.
- Downsampling guide: new "Choosing a method" section on the trade-offs
  between `LTTB`, `MINMAX`, and `M4`.
- Corrected the Rust vs pure-Python speed claim in the README, docs, and
  `AGENTS.md`: only LTTB's fallback is much slower (about 60×); `MINMAX` and
  `M4` run at about the same speed.
- Documentation snippets (README, docs website, and docstrings) now use
  `import plothero as ph` (`ph.Figure`, `ph.Scatter`, `ph.make_subplots`,
  ...). The migration guide still documents the
  `import plothero.graph_objects as go` drop-in swap for existing Plotly code
  ([#11](https://github.com/matteo-serafino/plothero/issues/11)).
- Package metadata for PyPI: author, keywords, classifiers (including
  `Development Status :: 4 - Beta`), and a link to the documentation
  website. The README logo and its documentation link use absolute URLs,
  so they render on PyPI.

### Fixed

- Zooming into a decimated trace on a datetime x-axis now reloads
  full-resolution data when the two range bounds reported by Plotly.js use
  different string precision (e.g. `2026-01-01` vs `2026-01-01 00:10:00.5`).
  `Scatter.resample_range` parses each bound on its own as ISO-8601, so
  `/downsample` no longer answers 400 for these ranges.
- The first zoom on a datetime x-axis no longer stalls while pandas is
  imported. The range bounds Plotly.js reports are parsed with numpy, so
  the viewer never imports pandas for them. In a fresh environment on macOS
  that import took 6 to 11 seconds
  ([#18](https://github.com/matteo-serafino/plothero/issues/18)).
- Zooming far out on a datetime x-axis, until the range reaches a year
  before 1677 or after 2262, now reloads the data in view. These bounds
  are converted exactly instead of through `datetime64[ns]`, whose range
  they exceed. Before, the `/downsample` request failed without a response.
  The endpoint also answers `400` instead of dropping the connection if a
  bound still cannot be converted.
- `show()` no longer waits for a reverse DNS lookup of `127.0.0.1` when it
  starts the figure server. The standard library's `HTTPServer` performs
  this lookup, and where reverse DNS is slow it delayed `show()` by tens of
  seconds ([#18](https://github.com/matteo-serafino/plothero/issues/18)).
- The detached viewer now counts its "no browser connected" timeout from
  the moment it reports its URL, not from its start. A slow startup could
  otherwise use up the whole timeout, so the viewer exited right after
  `show()` returned and the page failed to load
  ([#18](https://github.com/matteo-serafino/plothero/issues/18)).

## [0.2.0] - 2026-08-16

### Added

- `DownsampleMethod.M4`: a third decimation algorithm alongside `MINMAX` and
  `LTTB`. Like `MINMAX`, it keeps each bucket's min and max sample (so
  peaks/troughs survive decimation), but also keeps the bucket's first and
  last sample — up to 4 points per bucket instead of 2, deduplicated in
  chronological order. Implemented in both `src/lib.rs` (Rust) and
  `plothero/downsample.py` (`_m4_py`, pure-Python fallback), with the same
  Rust/Python dispatch as the existing algorithms. Wired into
  `Scatter.downsample()` and `Scatter.resample_range()` (so it also works
  with `Figure.show()`'s dynamic zoom resampling), and exported as
  `plothero.m4_downsample()` for standalone use.
- `Figure.show()` now re-downsamples zoomed-in regions on the fly. Panning
  or zooming into a decimated trace calls back to the local server for
  fresh, full-resolution data restricted to the visible x-range, instead of
  just interpolating the original fixed-size decimation — so the detail you
  see when zoomed in is the real signal, not a decimation artifact. Only
  active for `Figure.show()`; static exports (`to_html()`/`write_html()`)
  are unaffected since there's no server to call back into.
- The dynamic-resample server's thread is no longer a daemon, so it now
  keeps the Python process itself alive for as long as it runs. Previously,
  a plain script's process would exit within moments of `show()`
  returning — long before you got a chance to zoom — silently killing the
  server and making every zoom/pan fall back to the low-resolution
  overview already embedded in the page. `show()` now also prints a
  one-line note whenever a trace was actually downsampled, since the
  process staying alive (until Ctrl+C) is otherwise easy to miss. Has no
  effect in a notebook/REPL, whose process was already going to stay alive
  on its own. `_serve_figure_locally()` (internal) now returns
  `(url, server)` instead of just `url`, so callers can `server.shutdown()`
  it early if needed.

### Fixed

- `Figure.show()` now fills the browser viewport by default (matching real
  Plotly's `default_width`/`default_height="100%"` behavior), instead of
  being pinned to a fixed 600px-tall box. Explicit `layout.width`/
  `layout.height` are still respected; the `to_html(full_html=False)`
  fragment path (Jupyter/embedding) keeps its previous fixed-height default.
- Zooming into a decimated trace via `Figure.show()` no longer permanently
  loses the original full-range data. The original decimated x/y arrays are
  now cached client-side at page load, and resetting/zooming back out
  (double-click, "reset axes") restores them instead of being stuck on
  whatever the last zoomed-in `/downsample` fetch narrowed the trace to.
- Zooming into a decimated trace requested only as many points as the
  trace's static `downsample_threshold` (e.g. 5,000), which is sized for
  the *full* 60-second view — nowhere near enough to reproduce the dense,
  overlapping-line look of noisy raw data once you're zoomed into a
  narrow window with far more real samples to spare. The zoomed-in fetch
  now requests a much larger, fixed point budget (20,000) independent of
  the static threshold, so zooming in visibly recovers real detail instead
  of showing the same low-density decimation just stretched out.
- `to_numeric()`'s string/object-array datetime fallback assumed
  `pandas.to_datetime` always returns nanosecond-resolution timestamps;
  pandas >= 2.0 can return coarser resolution (e.g. microseconds)
  depending on the input, which silently produced a 1000x unit error.

### Changed

- `Figure.show()` no longer writes a temp HTML file to disk. It now serves
  the figure from an in-memory local HTTP server (`http://127.0.0.1:<port>`)
  and opens that URL in the browser, so reloading the page still works.

### Documentation

- Document how to install the Rust toolchain (`rustc` + `cargo`) via rustup,
  including the `maturin develop` error to expect when it's missing, in the
  README and `docs/installation.md`.

## [0.1.0] - 2026-08-14

### Added

- `plothero.graph_objects`: a Plotly-compatible `Figure`, `Scatter`, and
  `Layout`. It mirrors `plotly.graph_objects` closely enough that most
  existing `plotly` code works after swapping the import, including
  Plotly's "magic underscore" kwarg expansion (`xaxis_title=`,
  `line_color=`, ...) and automatic `datetime64`/`DatetimeIndex` handling
  for `x`.
- Rust-accelerated downsampling core (`plothero._core`, built with PyO3):
  LTTB (`lttb_downsample`) and Min/Max (`minmax_downsample`) algorithms.
  `Scatter` traces above `downsample_threshold` (default 5,000 points) are
  decimated automatically before being handed to Plotly.js, keeping
  multi-million-point signals interactive in the browser.
- Pure-Python fallback implementations of both downsampling algorithms.
  These run automatically when the compiled Rust extension isn't
  available, with identical output at roughly 10-50x slower on large
  arrays. The active backend is queryable via `plothero.rust_available()`.
- `plothero.subplots.make_subplots` for multi-panel figures, with
  `row`/`col`-addressed `add_trace`/`update_xaxes`/`update_yaxes`, plus
  `shared_xaxes`/`shared_yaxes`, `horizontal_spacing`/`vertical_spacing`,
  `column_widths`/`row_heights`, and `subplot_titles`, mirroring
  `plotly.subplots.make_subplots`.
- `Figure.to_html()`, `write_html()`, `show()`, `to_dict()`, `to_json()`,
  and Jupyter inline rendering via `_repr_html_`.
- `Figure.to_plotly_figure()` to convert to a real `plotly.graph_objects.Figure`.
- Documentation site built with MkDocs, Material, and mkdocstrings, deployed
  to Cloudflare Pages.

[Unreleased]: https://github.com/matteo-serafino/plothero/compare/v0.3.0...HEAD
[0.3.0]: https://github.com/matteo-serafino/plothero/compare/v0.3.0-beta.1...v0.3.0
[0.3.0-beta.1]: https://github.com/matteo-serafino/plothero/releases/tag/v0.3.0-beta.1
[0.2.0]: https://github.com/matteo-serafino/plothero/releases/tag/v0.2.0
[0.1.0]: https://github.com/matteo-serafino/plothero/releases/tag/v0.1.0
