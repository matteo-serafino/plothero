"""plothero — Plotly-compatible plotting for heavy signals, powered by Rust.

Use it like ``plotly.graph_objects``::

    import numpy as np
    import plothero.graph_objects as go

    t = np.linspace(0, 60, 5_000_000)
    y = np.sin(2 * np.pi * 1.2 * t)

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=t, y=y, mode="lines", name="signal"))
    fig.update_layout(title="Signal", xaxis_title="Time (s)", yaxis_title="Amplitude")
    fig.show()

Traces with more points than ``downsample_threshold`` (default 5 000) are
automatically decimated with a Rust-accelerated LTTB, Min/Max, or M4
algorithm before being handed to Plotly.js, so multi-million-point signals
stay interactive (pan/zoom) in the browser. A pure-Python fallback is used
automatically if the Rust extension has not been compiled — same results,
just slower. Build it with ``maturin develop --release``.
"""

from importlib.metadata import version as _pkg_version

from plothero import graph_objects, subplots
from plothero.graph_objects import Bar, Figure, Heatmap, Layout, Scatter
from plothero.subplots import make_subplots
from plothero.downsample import (
    DEFAULT_THRESHOLD,
    DownsampleMethod,
    lttb_downsample,
    m4_downsample,
    minmax_downsample,
    rust_available,
)

__version__ = _pkg_version("plothero")

__all__ = [
    "__version__",
    "graph_objects",
    "subplots",
    "Figure",
    "Scatter",
    "Bar",
    "Heatmap",
    "Layout",
    "make_subplots",
    "DownsampleMethod",
    "DEFAULT_THRESHOLD",
    "lttb_downsample",
    "m4_downsample",
    "minmax_downsample",
    "rust_available",
]
