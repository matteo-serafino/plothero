"""Plotly-compatible graph objects: ``Figure``, ``Scatter``, ``Bar``, ``Heatmap``, ``Layout``.

Mirrors the ``plotly.graph_objects`` API surface closely enough that most
code written for it works unchanged after swapping the import to
``import plothero.graph_objects as go``. ``Figure``, ``Scatter``, ``Bar``,
``Heatmap``, and ``Layout`` are also exported by the top-level package, which
is the recommended style::

    import plothero as ph

    fig = ph.Figure()
    fig.add_trace(ph.Scatter(x=t, y=y, mode="lines", name="signal",
                              line=dict(color="#e41a1c", width=1)))
    fig.update_layout(title="Signal", xaxis_title="Time (s)")
    fig.show()

Any keyword not explicitly modeled here (``line``, ``marker``, ``opacity``,
``hovertemplate``, ``fill``, ...) is passed straight through to the Plotly.js
JSON spec, including Plotly's "magic underscore" shorthand
(``marker_color="red"`` -> ``marker={"color": "red"}``). Traces larger than
``downsample_threshold`` points are transparently decimated (Rust-accelerated
LTTB/Min-Max) before being handed to Plotly.js — this is the one addition
Plotly itself does not have, exposed as optional extra kwargs.
"""

from __future__ import annotations

import copy
import enum
import json
import re
import socketserver
import threading
import warnings
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional, Union
from urllib.parse import parse_qs, urlparse

import numpy as np

from plothero.downsample import (
    DEFAULT_THRESHOLD,
    DownsampleMethod,
    lttb_downsample,
    m4_downsample,
    minmax_downsample,
)

PLOTLYJS_CDN = "https://cdn.plot.ly/plotly-2.35.2.min.js"
DEFAULT_HTML_WIDTH = "100%"
DEFAULT_HTML_HEIGHT = "600px"

# Point budget for a single zoomed-in /downsample fetch. Deliberately much
# higher than a trace's static downsample_threshold (which sizes the
# initial full-range view): a zoomed-in fetch only covers a slice of the
# timeline, so it can afford far more points, and the extra density is
# what makes noisy signals read as a filled band instead of a jagged
# comb. resample_range() already returns the exact raw slice untouched
# when it has fewer than this many points, so tight zooms show real data.
DYNAMIC_RESAMPLE_POINTS = 20_000

# Extra x-range fetched on each side of the visible one, in multiples of
# the visible span. A zoomed-in fetch asks for [x0 - pad*span, x1 +
# pad*span] at the same density, so panning by up to one screen shows
# real data at once instead of an empty plot while the next fetch runs.
DYNAMIC_RESAMPLE_PAD = 1.0

# Fetched windows the page keeps per trace (least recently used is
# evicted first), so panning back to a range seen before needs no fetch.
# Each window holds about DYNAMIC_RESAMPLE_POINTS * (1 + 2 * PAD) points.
DYNAMIC_RESAMPLE_CACHE_SIZE = 8

# A cached window is reused only if it was fetched for a visible span
# within this factor of the current one, so zooming in or out far enough
# still fetches data at the right density.
DYNAMIC_RESAMPLE_ZOOM_TOLERANCE = 1.5

# Upper bound on the ``n`` the /downsample endpoint accepts. Must stay
# above DYNAMIC_RESAMPLE_POINTS * (1 + 2 * DYNAMIC_RESAMPLE_PAD).
MAX_RESAMPLE_POINTS = 100_000

# Keys under which Plotly's "magic underscore" notation nests remaining
# segments, e.g. xaxis_title -> {"xaxis": {"title": ...}}.
NESTED_PREFIXES = (
    "xaxis", "yaxis", "title", "legend", "margin", "font", "line", "marker",
    "hoverlabel", "colorbar", "textfont", "scene",
)

# Real top-level Layout keys that happen to contain an underscore but must
# NOT be split by the magic-underscore expander.
FLAT_KEYS = {
    "plot_bgcolor", "paper_bgcolor", "showlegend", "hovermode",
    "hoverdistance", "dragmode", "clickmode", "barmode", "bargap",
    "bargroupgap", "boxmode", "violinmode", "uirevision", "separators",
}


# ---------------------------------------------------------------------------
# JSON / dict helpers
# ---------------------------------------------------------------------------

def to_plotly_json(value: Any) -> Any:
    """Recursively convert a value to something JSON-serialisable."""
    if isinstance(value, dict):
        return {k: to_plotly_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_plotly_json(v) for v in value]
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, enum.Enum):
        return value.value
    if hasattr(value, "to_plotly_json"):
        return value.to_plotly_json()
    return value


def _axis_suffix(index: int) -> str:
    """Plotly axis id suffix for a 1-indexed subplot: 1 -> '', 2 -> '2', ..."""
    return "" if index == 1 else str(index)


def deep_merge(base: dict, updates: dict) -> dict:
    """Recursively merge ``updates`` into ``base`` (in place)."""
    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            deep_merge(base[key], value)
        else:
            base[key] = value
    return base


def expand_underscore(kwargs: dict) -> dict:
    """Expand Plotly's magic-underscore kwargs into nested dicts.

    ``marker_color="red"`` -> ``{"marker": {"color": "red"}}``
    ``xaxis_title="Time"`` -> ``{"xaxis": {"title": "Time"}}``

    Known flat keys (e.g. ``plot_bgcolor``) are left untouched.
    """
    result: dict = {}
    for key, value in kwargs.items():
        if key in FLAT_KEYS or "_" not in key:
            result[key] = to_plotly_json(value)
            continue
        prefix, _, rest = key.partition("_")
        if prefix in NESTED_PREFIXES:
            nested = expand_underscore({rest: value})
            container = result.setdefault(prefix, {})
            deep_merge(container, nested)
        else:
            result[key] = to_plotly_json(value)
    return result


# ---------------------------------------------------------------------------
# Datetime helpers
# ---------------------------------------------------------------------------

def to_numeric(x) -> tuple[np.ndarray, bool]:
    """Return ``(x_float64, is_datetime)``.

    Converts ``datetime64`` / pandas ``DatetimeIndex`` / date-like objects to
    float64 seconds-since-epoch so they can be downsampled numerically.
    """
    arr = np.asarray(x)

    if np.issubdtype(arr.dtype, np.datetime64):
        ns = arr.astype("datetime64[ns]").astype(np.float64)
        return np.ascontiguousarray(ns / 1e9, dtype=np.float64), True

    if arr.dtype == object:
        try:
            import pandas as pd
            parsed = pd.to_datetime(arr)
            # Force ns resolution explicitly: pandas >= 2.0 may parse into
            # us/ms-resolution datetime64 depending on input, and a bare
            # .astype(np.int64) would then be in the wrong unit.
            ns = parsed.to_numpy().astype("datetime64[ns]").astype(np.int64).astype(np.float64)
            return np.ascontiguousarray(ns / 1e9, dtype=np.float64), True
        except Exception:
            pass

    return np.ascontiguousarray(arr, dtype=np.float64), False


_PLOTLY_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}(?:[ T]\d{2}:\d{2}(?::\d{2}(?:\.\d{1,9})?)?)?\Z")

_NS_PER_UNIT = {
    "D": 86_400 * 10**9, "h": 3_600 * 10**9, "m": 60 * 10**9,
    "s": 10**9, "ms": 10**6, "us": 10**3, "ns": 1,
}
# datetime64[ns] covers about 1677 to 2262; these are its limits in us.
_NS_RANGE_US = (-(2**63) // 1000 + 1, (2**63 - 1) // 1000)


def _datetime64_to_ns(dt: np.datetime64) -> Optional[int]:
    """Nanoseconds since the epoch as an exact Python ``int`` (``None`` for NaT).

    Unlike ``dt.astype("datetime64[ns]")``, which wraps around silently
    outside the datetime64[ns] range, this is correct for any year.
    """
    if np.isnat(dt):
        return None
    unit, count = np.datetime_data(dt.dtype)
    if unit not in _NS_PER_UNIT:  # Y, M, W: calendar units, exact in days
        dt, unit, count = dt.astype("datetime64[D]"), "D", 1
    return int(dt.astype(np.int64)) * count * _NS_PER_UNIT[unit]


def _plotly_bound_to_ns(raw: str) -> int:
    """Parse a bound in the format Plotly.js reports (see ``_PLOTLY_DATE_RE``) without pandas."""
    # The fraction is added as an integer: numpy would parse 7 to 9
    # fractional digits straight to datetime64[ns], which wraps far-out years.
    whole, _, fraction = raw.partition(".")
    return _datetime64_to_ns(np.datetime64(whole)) + int(fraction.ljust(9, "0"))


def _numpy_bound_to_ns(raw: str) -> Optional[int]:
    # Parse at us first: unlike ns, it covers any year. Inside the ns range,
    # parse again at ns to keep sub-microsecond digits.
    dt = np.datetime64(raw, "us")
    if not np.isnat(dt) and _NS_RANGE_US[0] <= int(dt.astype(np.int64)) <= _NS_RANGE_US[1]:
        dt = np.datetime64(raw, "ns")
    return _datetime64_to_ns(dt)


def _datetime_bound_to_seconds(raw: str) -> float:
    """Parse one datetime axis bound reported by Plotly.js to seconds-since-epoch.

    Plotly.js trims trailing zeros, so the two bounds of a range can differ
    in precision (e.g. ``2026-01-01`` vs ``2026-01-01 00:10:00.5``). Parsing
    each bound on its own as ISO-8601 avoids pandas inferring one format
    from the first value and rejecting the second. Raises ``ValueError``
    for a bound that is not a valid ISO-8601 date.

    The zero-padded, timezone-free strings Plotly.js reports after a zoom
    (``YYYY-MM-DD[ HH:MM[:SS[.fff]]]``) are parsed with numpy. Any other
    input goes to pandas when it is installed, since numpy is stricter
    (e.g. for timezone suffixes), and to numpy otherwise.

    Years outside the datetime64[ns] range (about 1677 to 2262), which
    Plotly.js reports when the axis is zoomed far out, are converted
    exactly too. All data lies inside that range, so such a bound simply
    includes everything on its side.
    """
    if _PLOTLY_DATE_RE.match(raw):
        # The format Plotly.js reports, on which numpy and pandas agree.
        # Parsing it with numpy keeps the first zoom from importing pandas,
        # which can take several seconds in a fresh environment.
        return _plotly_bound_to_ns(raw) / 1e9
    try:
        import pandas as pd
    except ImportError:
        ns = _numpy_bound_to_ns(raw)
    else:
        try:
            ts = pd.to_datetime(raw, format="ISO8601")
        except (OverflowError, pd.errors.OutOfBoundsDatetime):
            # Older pandas only parses into the datetime64[ns] range.
            ns = _numpy_bound_to_ns(raw)
        else:
            # to_datetime64() keeps the Timestamp's own unit (us for far-out
            # years in newer pandas), where .value would raise OverflowError.
            ns = None if pd.isna(ts) else _datetime64_to_ns(ts.to_datetime64())
    if ns is None:
        raise ValueError(f"invalid datetime range bound: {raw!r}")
    return ns / 1e9


def numeric_to_iso(x_seconds: np.ndarray) -> list[str]:
    """Convert float64 seconds-since-epoch back to ISO-8601 strings."""
    ns = (x_seconds * 1e9).astype("datetime64[ns]")
    return [str(t) for t in ns]


# ---------------------------------------------------------------------------
# Scatter
# ---------------------------------------------------------------------------

class Scatter:
    """Plotly-compatible scatter/line trace with transparent downsampling.

    Accepts the same keyword arguments as ``plotly.graph_objects.Scatter``
    (``x``, ``y``, ``mode``, ``name``, ``line``, ``marker``, ``opacity``,
    ``text``, ``fill``, ``hovertemplate``, magic-underscore shortcuts such as
    ``line_color=``/``marker_size=``, ...). Unrecognised keywords are passed
    straight through to the Plotly.js trace spec.

    ``x`` accepts numeric values, ``datetime64``, or a pandas
    ``DatetimeIndex`` — datetime handling is automatic, exactly like real
    Plotly.

    Extra keywords (not present in Plotly) control downsampling for large
    traces:

    Args:
        downsample_threshold: Automatically downsample when the trace has
            more than this many points. Default 5 000.
        downsample_method: :class:`~plothero.DownsampleMethod` to use.
            Default ``MINMAX`` (preserves peaks/troughs).
    """

    type = "scatter"

    def __init__(
        self,
        x=None,
        y=None,
        mode: Optional[str] = None,
        name: Optional[str] = None,
        downsample_threshold: int = DEFAULT_THRESHOLD,
        downsample_method: DownsampleMethod = DownsampleMethod.MINMAX,
        **kwargs,
    ):
        if y is None:
            raise ValueError("Scatter requires 'y'")

        self.y = np.ascontiguousarray(y, dtype=np.float64)
        if x is None:
            self.x_numeric = np.arange(len(self.y), dtype=np.float64)
            self.x_is_datetime = False
        else:
            self.x_numeric, self.x_is_datetime = to_numeric(x)

        self.name = name
        self.mode = mode if mode is not None else self._default_mode(len(self.y))
        self.downsample_threshold = downsample_threshold
        self.downsample_method = downsample_method
        self.extra = expand_underscore(kwargs)

    @staticmethod
    def _default_mode(n: int) -> str:
        # Matches Plotly.js's own default heuristic.
        return "lines+markers" if n <= 20 else "lines"

    def downsample(self) -> tuple[np.ndarray, np.ndarray]:
        """Return ``(x, y)`` after optional downsampling."""
        x, y = self.x_numeric, self.y
        n = len(y)

        if self.downsample_method == DownsampleMethod.NONE or n <= self.downsample_threshold:
            return x, y
        if self.downsample_method == DownsampleMethod.LTTB:
            return lttb_downsample(x, y, self.downsample_threshold)
        if self.downsample_method == DownsampleMethod.M4:
            return m4_downsample(x, y, self.downsample_threshold)
        return minmax_downsample(x, y, self.downsample_threshold)

    def was_downsampled(self) -> bool:
        """Whether ``downsample()`` actually decimates this trace's full-resolution data."""
        return self.downsample_method != DownsampleMethod.NONE and len(self.y) > self.downsample_threshold

    def resample_range(self, x0_raw: str, x1_raw: str, n: int) -> dict:
        """Re-downsample the full-resolution data to ``n`` points within ``[x0_raw, x1_raw]``.

        Used by the server behind :meth:`Figure.show` (detached or
        in-process) to serve higher-fidelity data for the currently
        zoomed-in x-range. ``x0_raw``/``x1_raw``
        are whatever Plotly.js reports as the axis range (numeric strings,
        or date strings for a datetime axis).
        """
        x, y = self.x_numeric, self.y
        if self.x_is_datetime:
            bounds = np.array([_datetime_bound_to_seconds(x0_raw), _datetime_bound_to_seconds(x1_raw)])
        else:
            bounds = np.array([float(x0_raw), float(x1_raw)], dtype=np.float64)
        lo, hi = float(bounds.min()), float(bounds.max())

        # Include one sample past each edge so the line connects smoothly
        # to data just outside the visible range.
        i0 = max(int(np.searchsorted(x, lo, side="left")) - 1, 0)
        i1 = min(int(np.searchsorted(x, hi, side="right")) + 1, len(x))
        x_slice, y_slice = x[i0:i1], y[i0:i1]

        if self.downsample_method == DownsampleMethod.NONE or len(x_slice) <= n:
            x_out, y_out = x_slice, y_slice
        elif self.downsample_method == DownsampleMethod.LTTB:
            x_out, y_out = lttb_downsample(x_slice, y_slice, n)
        elif self.downsample_method == DownsampleMethod.M4:
            x_out, y_out = m4_downsample(x_slice, y_slice, n)
        else:
            x_out, y_out = minmax_downsample(x_slice, y_slice, n)

        return {
            "x": numeric_to_iso(x_out) if self.x_is_datetime else x_out.tolist(),
            "y": y_out.tolist(),
        }

    def to_plotly_json(self) -> dict:
        x_ds, y_ds = self.downsample()
        trace: dict = copy.deepcopy(self.extra)
        trace["type"] = self.type
        trace["x"] = numeric_to_iso(x_ds) if self.x_is_datetime else x_ds.tolist()
        trace["y"] = y_ds.tolist()
        trace["mode"] = self.mode
        if self.name is not None:
            trace["name"] = self.name
        return trace

    def __repr__(self) -> str:
        return f"Scatter(name={self.name!r}, mode={self.mode!r}, n={len(self.y)})"


class Bar:
    """Plotly-compatible bar trace.

    Accepts the same keyword arguments as ``plotly.graph_objects.Bar``
    (``x``, ``y``, ``name``, ``orientation``, ``marker``, ``text``,
    ``hovertemplate``, magic-underscore shortcuts such as
    ``marker_color=``, ...). Unrecognised keywords are passed straight
    through to the Plotly.js trace spec.

    Unlike :class:`Scatter`, values are passed through as-is (no numeric /
    datetime coercion or downsampling) since bar traces are typically
    categorical.
    """

    type = "bar"

    def __init__(
        self,
        x=None,
        y=None,
        name: Optional[str] = None,
        orientation: Optional[str] = None,
        **kwargs,
    ):
        if x is None and y is None:
            raise ValueError("Bar requires 'x' and/or 'y'")

        self.x = x
        self.y = y
        self.name = name
        self.orientation = orientation
        self.extra = expand_underscore(kwargs)

    def was_downsampled(self) -> bool:
        """Always ``False``: Bar traces are never downsampled."""
        return False

    def to_plotly_json(self) -> dict:
        trace: dict = copy.deepcopy(self.extra)
        trace["type"] = self.type
        if self.x is not None:
            trace["x"] = to_plotly_json(self.x)
        if self.y is not None:
            trace["y"] = to_plotly_json(self.y)
        if self.name is not None:
            trace["name"] = self.name
        if self.orientation is not None:
            trace["orientation"] = self.orientation
        return trace

    def __repr__(self) -> str:
        return f"Bar(name={self.name!r}, orientation={self.orientation!r})"


class Heatmap:
    """Plotly-compatible heatmap trace.

    Accepts the same keyword arguments as ``plotly.graph_objects.Heatmap``
    (``z``, ``x``, ``y``, ``name``, ``colorscale``, ``zmin``, ``zmax``,
    magic-underscore shortcuts such as ``colorbar_title=``, ...).
    Unrecognised keywords are passed straight through to the Plotly.js
    trace spec.
    """

    type = "heatmap"

    def __init__(
        self,
        z=None,
        x=None,
        y=None,
        name: Optional[str] = None,
        colorscale: Optional[Union[str, list]] = None,
        **kwargs,
    ):
        if z is None:
            raise ValueError("Heatmap requires 'z'")

        self.z = z
        self.x = x
        self.y = y
        self.name = name
        self.colorscale = colorscale
        self.extra = expand_underscore(kwargs)

    def was_downsampled(self) -> bool:
        """Always ``False``: Heatmap traces are never downsampled."""
        return False

    def to_plotly_json(self) -> dict:
        trace: dict = copy.deepcopy(self.extra)
        trace["type"] = self.type
        trace["z"] = to_plotly_json(self.z)
        if self.x is not None:
            trace["x"] = to_plotly_json(self.x)
        if self.y is not None:
            trace["y"] = to_plotly_json(self.y)
        if self.name is not None:
            trace["name"] = self.name
        if self.colorscale is not None:
            trace["colorscale"] = to_plotly_json(self.colorscale)
        return trace

    def __repr__(self) -> str:
        return f"Heatmap(name={self.name!r})"


Trace = Union[Scatter, Bar, Heatmap]

_TRACE_TYPES: dict[str, type] = {
    "scatter": Scatter,
    "bar": Bar,
    "heatmap": Heatmap,
}


def _trace_from_dict(spec: dict) -> Trace:
    spec = dict(spec)
    trace_type = spec.pop("type", "scatter")
    cls = _TRACE_TYPES.get(trace_type)
    if cls is None:
        supported = ", ".join(repr(t) for t in _TRACE_TYPES)
        raise NotImplementedError(
            f"Trace type {trace_type!r} is not supported yet — only {supported} are implemented."
        )
    return cls(**spec)


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------

class Layout:
    """Plotly-compatible layout, supporting magic-underscore kwargs."""

    def __init__(self, arg: Optional[dict] = None, **kwargs):
        self.data = expand_underscore(dict(arg or {}))
        deep_merge(self.data, expand_underscore(kwargs))
        self._normalize_title()

    def _normalize_title(self) -> None:
        if isinstance(self.data.get("title"), str):
            self.data["title"] = {"text": self.data["title"]}

    def update(self, arg: Optional[dict] = None, **kwargs) -> "Layout":
        """Merge new properties into the layout. Returns ``self`` for chaining."""
        merged = dict(arg or {})
        merged.update(kwargs)
        deep_merge(self.data, expand_underscore(merged))
        self._normalize_title()
        return self

    def merge_normalized(self, key: str, value: dict) -> None:
        """Deep-merge an already-``expand_underscore``d ``value`` under ``key``.

        Skips the ``expand_underscore``/``to_plotly_json`` pass ``update()``
        would otherwise redo on every call — useful when the same normalized
        value is merged under many keys (e.g. broadcasting to every subplot
        axis) and only needs computing once.
        """
        deep_merge(self.data.setdefault(key, {}), copy.deepcopy(value))

    def to_dict(self) -> dict:
        return copy.deepcopy(self.data)


def _make_request_handler(body: bytes, traces: list, tracker: Any = None) -> type:
    """Build the HTTP handler shared by the in-process server and the detached viewer.

    Routes:

    - ``GET /downsample?trace=i&x0=..&x1=..&n=..``: calls
      ``traces[i].resample_range(x0, x1, n)`` and returns the result as
      JSON (400 on bad parameters, or if ``traces[i]`` is ``None`` / not a
      resampled trace).
    - ``GET /heartbeat?page=<id>`` and ``POST /closed?page=<id>``: page
      lifecycle signals, forwarded to ``tracker`` (see
      :class:`plothero._viewer.PageTracker`). No-ops when ``tracker`` is
      ``None``.
    - Any other ``GET``: the figure page (``body``).
    """

    class _Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 (BaseHTTPRequestHandler naming)
            parsed = urlparse(self.path)
            if tracker is not None:
                tracker.activity()
            if parsed.path == "/downsample":
                self._serve_downsample(parsed)
            elif parsed.path == "/heartbeat":
                if tracker is not None:
                    tracker.heartbeat(self._page_id(parsed))
                self._send(204, b"", None)
            else:
                self._send(200, body, "text/html; charset=utf-8")

        def do_POST(self) -> None:  # noqa: N802 (BaseHTTPRequestHandler naming)
            parsed = urlparse(self.path)
            if tracker is not None:
                tracker.activity()
            if parsed.path == "/closed":
                if tracker is not None:
                    tracker.closed(self._page_id(parsed))
                self._send(204, b"", None)
            else:
                self._send(404, b"", None)

        @staticmethod
        def _page_id(parsed) -> str:
            return parse_qs(parsed.query).get("page", [""])[0][:64]

        def _serve_downsample(self, parsed) -> None:
            params = parse_qs(parsed.query)
            try:
                trace = traces[int(params["trace"][0])]
                n = max(2, min(int(params.get("n", ["2000"])[0]), MAX_RESAMPLE_POINTS))
                result = trace.resample_range(params["x0"][0], params["x1"][0], n)
                status = 200
            except (KeyError, IndexError, ValueError, AttributeError, OverflowError):
                result = {}
                status = 400
            self._send(status, json.dumps(result).encode("utf-8"), "application/json")

        def _send(self, status: int, payload: bytes, content_type: Optional[str]) -> None:
            self.send_response(status)
            if content_type is not None:
                self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, format: str, *args: Any) -> None:
            pass  # silence default request logging to stderr

    return _Handler


class _LocalHTTPServer(ThreadingHTTPServer):
    """``ThreadingHTTPServer`` that skips the reverse DNS lookup in ``server_bind``.

    ``HTTPServer.server_bind`` calls ``socket.getfqdn`` on the bound
    address only to fill ``server_name``, which nothing here uses. Where
    reverse DNS is slow, that lookup alone can delay the server by tens of
    seconds.
    """

    def server_bind(self) -> None:
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def _start_server(handler: type, daemon: bool) -> tuple[str, ThreadingHTTPServer]:
    """Bind ``handler`` to an ephemeral port on 127.0.0.1 and serve it on a new thread."""
    server = _LocalHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=daemon).start()
    host, port = server.server_address[:2]
    return f"http://{host}:{port}/", server


def _serve_figure_locally(figure: "Figure") -> tuple[str, ThreadingHTTPServer]:
    """Serve ``figure`` from a local HTTP server in this process; returns ``(url, server)``.

    Used by ``Figure.show(detached=False)``. The default ``show()`` serves
    the same handler from a separate process instead (see
    :mod:`plothero._viewer`).

    Binds an ephemeral port on 127.0.0.1 and serves the page from memory
    (no file written to disk). Also serves ``/downsample``: the page's
    zoom/pan listener (see ``Figure._dynamic_resample_js``) calls back into
    this endpoint to re-downsample each decimated trace's full-resolution
    data to the currently visible x-range, so zooming in reveals real detail
    instead of an interpolation of the original fixed-size decimation.

    The server's thread is deliberately *not* a daemon: Python won't exit
    the process while a non-daemon thread is still running, so the server
    (and the URL) stays alive for as long as anything is left to do in the
    program (including a plain script's remaining statements), instead of
    dying the instant the last line runs, which would otherwise silently
    break zooming before anyone gets a chance to use it. Call
    ``server.shutdown()`` to stop it early (e.g. in tests, to avoid leaving
    a live thread past the test that started it).
    """
    html = figure.to_html(full_html=True, include_plotlyjs="cdn", _dynamic_resample=True)
    handler = _make_request_handler(html.encode("utf-8"), list(figure.traces))
    return _start_server(handler, daemon=False)


# Page script behind Figure._dynamic_resample_js (see its docstring). Runs
# inside the IIFE that calls Plotly.newPlot, where ``spec`` is in scope.
# The __NAME__ placeholders are filled in by _dynamic_resample_js.
#
# Positions on the x-axis are compared as numbers: data units on a numeric
# axis, milliseconds since the epoch (UTC, like Plotly.js) on a date axis.
# A window is {lo, hi, span, x, y}: the x-range it covers, the visible span
# it was fetched for, and its data (null while the fetch is in flight).
_DYNAMIC_RESAMPLE_JS = r"""var gd = document.getElementById('__DIV_ID__');
console.info('[plothero] dynamic resample armed for div', '__DIV_ID__');
var phPoints = __POINTS__, phPad = __PAD__, phCacheSize = __CACHE_SIZE__, phZoomTol = __ZOOM_TOLERANCE__;
var phState = {};
var phTimer = null;
function phToNum(v, isDate) {
  if (typeof v === 'number') return v;
  if (!isDate) return parseFloat(v);
  var m = /^(-?\d+)-(\d+)-(\d+)(?:[ T](\d+):(\d+)(?::(\d+)(\.\d+)?)?)?/.exec(String(v));
  if (!m) return NaN;
  var d = new Date(0);
  d.setUTCFullYear(+m[1], +m[2] - 1, +m[3]);
  d.setUTCHours(+(m[4] || 0), +(m[5] || 0), +(m[6] || 0), 0);
  return d.getTime() + (m[7] ? parseFloat(m[7]) * 1000 : 0);
}
function phFormat(v, isDate) {
  return isDate ? new Date(v).toISOString().replace('Z', '') : String(v);
}
spec.data.forEach(function(trace, i) {
  if (!trace._phDownsample) return;
  var isDate = !!trace._phDatetime;
  var first = phToNum(trace.x[0], isDate), last = phToNum(trace.x[trace.x.length - 1], isDate);
  var lo = Math.min(first, last), hi = Math.max(first, last);
  phState[i] = {
    axisKey: 'xaxis' + (trace.xaxis || 'x').slice(1),
    isDate: isDate,
    lo: isFinite(lo) ? lo : -Infinity,
    hi: isFinite(hi) ? hi : Infinity,
    original: {x: trace.x.slice(), y: trace.y.slice()},
    shown: null,
    cache: [],
    pending: []
  };
  phState[i].shown = phState[i].original;
});
function phView(st) {
  var axis = gd.layout[st.axisKey];
  if (!axis || !axis.range) return null;
  var a = phToNum(axis.range[0], st.isDate), b = phToNum(axis.range[1], st.isDate);
  if (!isFinite(a) || !isFinite(b) || a === b) return null;
  return {a: Math.min(a, b), b: Math.max(a, b), s: Math.abs(b - a)};
}
function phCovers(w, v, st) {
  if (!(w.span / v.s <= phZoomTol && v.s / w.span <= phZoomTol)) return false;
  var eps = v.s * 1e-9;
  return w.lo <= Math.max(v.a, st.lo) + eps && w.hi >= Math.min(v.b, st.hi) - eps;
}
function phMargin(w, v, st) {
  var left = w.lo <= st.lo ? Infinity : v.a - w.lo;
  var right = w.hi >= st.hi ? Infinity : w.hi - v.b;
  return Math.min(left, right);
}
function phShow(i, st, w) {
  var k = st.cache.indexOf(w);
  if (k >= 0) { st.cache.splice(k, 1); st.cache.push(w); }
  if (st.shown === w) return;
  st.shown = w;
  console.debug('[plothero] showing', w.x.length, 'points for trace', i);
  Plotly.restyle(gd, {x: [w.x], y: [w.y]}, [i]);
}
function phRemember(st, w) {
  st.cache.push(w);
  for (var k = 0; st.cache.length > phCacheSize && k < st.cache.length;) {
    if (st.cache[k] === st.shown) { k++; } else { st.cache.splice(k, 1); }
  }
}
function phFetch(i, st, v) {
  var lo = Math.max(v.a - phPad * v.s, st.lo), hi = Math.min(v.b + phPad * v.s, st.hi);
  if (!(hi > lo)) return;
  var w = {lo: lo, hi: hi, span: v.s, x: null, y: null};
  var n = Math.max(2, Math.round(phPoints * (hi - lo) / v.s));
  var url = '/downsample?trace=' + i
    + '&x0=' + encodeURIComponent(phFormat(lo, st.isDate))
    + '&x1=' + encodeURIComponent(phFormat(hi, st.isDate))
    + '&n=' + n;
  st.pending.push(w);
  console.debug('[plothero] fetching', url);
  fetch(url).then(function(r) {
    if (!r.ok) { throw new Error('HTTP ' + r.status); }
    return r.json();
  }).then(function(d) {
    if (d && d.x && d.y) {
      w.x = d.x;
      w.y = d.y;
      phRemember(st, w);
      phRefresh(i, false);
    } else {
      console.warn('[plothero] resample response missing x/y', d);
    }
  }).catch(function(err) {
    console.error('[plothero] dynamic resample failed for trace', i, err);
  }).then(function() {
    st.pending.splice(st.pending.indexOf(w), 1);
  });
}
function phRefresh(i, mayFetch) {
  var st = phState[i];
  var axis = gd.layout[st.axisKey];
  if (axis && axis.autorange) {
    if (st.shown !== st.original) {
      console.debug('[plothero] axes reset -- restoring original', st.original.x.length, 'points for trace', i);
      st.shown = st.original;
      Plotly.restyle(gd, {x: [st.original.x], y: [st.original.y]}, [i]);
    }
    return;
  }
  var v = phView(st);
  if (!v) {
    console.warn('[plothero] no usable range on', st.axisKey, '-- skipping resample for trace', i);
    return;
  }
  var low = phPad * v.s / 2;
  var best = null, bestMargin = -Infinity;
  st.cache.forEach(function(w) {
    if (!phCovers(w, v, st)) return;
    var m = phMargin(w, v, st);
    if (w === st.shown && m >= low) m = Infinity;
    if (m > bestMargin) { best = w; bestMargin = m; }
  });
  if (best) phShow(i, st, best);
  if (!mayFetch || bestMargin >= low) return;
  var inFlight = st.pending.some(function(w) { return phCovers(w, v, st) && phMargin(w, v, st) >= low; });
  if (!inFlight) phFetch(i, st, v);
}
gd.on('plotly_relayout', function(evt) {
  console.debug('[plothero] plotly_relayout fired', evt);
  Object.keys(phState).forEach(function(i) { phRefresh(+i, false); });
  clearTimeout(phTimer);
  phTimer = setTimeout(function() {
    Object.keys(phState).forEach(function(i) { phRefresh(+i, true); });
  }, 150);
});
"""


# ---------------------------------------------------------------------------
# Figure
# ---------------------------------------------------------------------------

class Figure:
    """Plotly-compatible figure — renders to interactive HTML via Plotly.js.

    Mirrors ``plotly.graph_objects.Figure``::

        fig = ph.Figure()
        fig.add_trace(ph.Scatter(x=t, y=y, name="signal"))
        fig.update_layout(title="Signal", xaxis_title="Time (s)")
        fig.show()
        html = fig.to_html()
    """

    def __init__(self, data=None, layout: Optional[Union[Layout, dict]] = None, **kwargs):
        self.traces: list[Trace] = []
        # Set by plothero.subplots.make_subplots(): {"rows", "cols", "axis_map"},
        # where axis_map maps (row, col) -> (xaxis_ref, yaxis_ref), e.g. ("x2", "y2").
        self._subplot_grid: Optional[dict] = None
        if data is not None:
            self.add_traces(data)

        if isinstance(layout, Layout):
            self._layout = Layout(layout.to_dict())
            if kwargs:
                self._layout.update(**kwargs)
        else:
            self._layout = Layout(layout or {}, **kwargs)

    # ------------------------------------------------------------------
    # Trace management
    # ------------------------------------------------------------------

    @property
    def data(self) -> tuple:
        return tuple(self.traces)

    @property
    def layout(self) -> Layout:
        return self._layout

    def add_trace(self, trace: Union[Trace, dict], row: Optional[int] = None, col: Optional[int] = None) -> "Figure":
        """Add a trace to the figure. Returns ``self`` for chaining.

        If the figure was created with
        :func:`~plothero.subplots.make_subplots`, pass ``row``/``col``
        (1-indexed, row 1 = top) to place the trace in a specific subplot
        panel instead of the default axes.
        """
        if isinstance(trace, dict):
            trace = _trace_from_dict(trace)
        if not isinstance(trace, (Scatter, Bar, Heatmap)):
            raise TypeError(f"Expected a Scatter, Bar, or Heatmap trace, got {type(trace).__name__}")
        if row is not None or col is not None:
            trace = copy.copy(trace)
            trace.extra = dict(trace.extra)
            self._assign_subplot_axes(trace, row, col)
        self.traces.append(trace)
        return self

    def _assign_subplot_axes(self, trace: Trace, row: Optional[int], col: Optional[int]) -> None:
        xref, yref = self._resolve_subplot_axes(row, col)
        trace.extra.setdefault("xaxis", xref)
        trace.extra.setdefault("yaxis", yref)

    def _resolve_subplot_axes(self, row: Optional[int], col: Optional[int]) -> tuple:
        """Validate a ``row``/``col`` pair and return its ``(xref, yref)`` axis ids."""
        if row is None or col is None:
            raise ValueError("row and col must be given together")
        if self._subplot_grid is None:
            raise ValueError(
                "row/col were given but this figure was not created with "
                "make_subplots() — see plothero.subplots.make_subplots()."
            )
        grid = self._subplot_grid
        try:
            return grid["axis_map"][(row, col)]
        except KeyError:
            raise ValueError(
                f"(row={row}, col={col}) is out of range for a "
                f"{grid['rows']}x{grid['cols']} subplot grid"
            ) from None

    def add_traces(self, traces) -> "Figure":
        for trace in traces:
            self.add_trace(trace)
        return self

    def add_scatter(self, row: Optional[int] = None, col: Optional[int] = None, **kwargs) -> "Figure":
        """Shortcut for ``add_trace(Scatter(**kwargs), row=row, col=col)``."""
        return self.add_trace(Scatter(**kwargs), row=row, col=col)

    def add_bar(self, row: Optional[int] = None, col: Optional[int] = None, **kwargs) -> "Figure":
        """Shortcut for ``add_trace(Bar(**kwargs), row=row, col=col)``."""
        return self.add_trace(Bar(**kwargs), row=row, col=col)

    def add_heatmap(self, row: Optional[int] = None, col: Optional[int] = None, **kwargs) -> "Figure":
        """Shortcut for ``add_trace(Heatmap(**kwargs), row=row, col=col)``."""
        return self.add_trace(Heatmap(**kwargs), row=row, col=col)

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def update_layout(self, arg: Optional[dict] = None, **kwargs) -> "Figure":
        """Update layout properties (supports magic-underscore kwargs)."""
        self._layout.update(arg, **kwargs)
        return self

    def update_xaxes(self, row: Optional[int] = None, col: Optional[int] = None, **kwargs) -> "Figure":
        """Update x-axis properties.

        With no ``row``/``col``, updates every x-axis (all subplot panels,
        or the single ``xaxis`` on a non-subplot figure) — matching Plotly.
        Pass both ``row`` and ``col`` to target one subplot panel instead.
        """
        expanded = expand_underscore(kwargs)
        for key in self._axis_layout_keys("x", row, col):
            self._layout.merge_normalized(key, expanded)
        return self

    def update_yaxes(self, row: Optional[int] = None, col: Optional[int] = None, **kwargs) -> "Figure":
        """Update y-axis properties.

        With no ``row``/``col``, updates every y-axis (all subplot panels,
        or the single ``yaxis`` on a non-subplot figure) — matching Plotly.
        Pass both ``row`` and ``col`` to target one subplot panel instead.
        """
        expanded = expand_underscore(kwargs)
        for key in self._axis_layout_keys("y", row, col):
            self._layout.merge_normalized(key, expanded)
        return self

    def _axis_layout_keys(self, axis: str, row: Optional[int], col: Optional[int]) -> list[str]:
        if row is None and col is None:
            if self._subplot_grid is None:
                return [f"{axis}axis"]
            n_axes = self._subplot_grid["rows"] * self._subplot_grid["cols"]
            return [f"{axis}axis{_axis_suffix(i)}" for i in range(1, n_axes + 1)]
        xref, yref = self._resolve_subplot_axes(row, col)
        ref = xref if axis == "x" else yref
        suffix = ref[1:]  # ref is always f"{axis}{_axis_suffix(index)}"
        return [f"{axis}axis{suffix}"]

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        return {
            "data": [t.to_plotly_json() for t in self.traces],
            "layout": self._layout.to_dict(),
        }

    def to_plotly_json(self) -> dict:
        return self.to_dict()

    def to_json(self, **kwargs) -> str:
        return json.dumps(self.to_dict(), allow_nan=False, **kwargs)

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------

    def to_html(
        self,
        full_html: bool = True,
        include_plotlyjs: Union[str, bool] = "cdn",
        *,
        _dynamic_resample: bool = False,
        _heartbeat_ms: Optional[int] = None,
    ) -> str:
        """Render the figure to an HTML string.

        Args:
            full_html: If ``True`` (default), return a complete
                ``<!DOCTYPE html>`` document. If ``False``, return only the
                ``<div>`` + ``<script>`` fragment (for embedding / Jupyter).
            include_plotlyjs: ``"cdn"`` (default), ``"inline"`` (bundles the
                Plotly.js from the installed ``plotly`` package, works
                offline), or ``False`` (caller loads Plotly.js separately).

        Returns:
            HTML string.
        """
        spec = self.to_dict()
        resampled_indices = []
        if _dynamic_resample:
            for i, trace in enumerate(self.traces):
                if trace.was_downsampled():
                    spec["data"][i]["_phDownsample"] = True
                    if trace.x_is_datetime:
                        spec["data"][i]["_phDatetime"] = True
                    resampled_indices.append(i)
        spec_json = json.dumps(spec, allow_nan=False)
        div_id = f"fig-{id(self):x}"

        if include_plotlyjs == "cdn":
            plotlyjs_tag = f'<script src="{PLOTLYJS_CDN}"></script>'
        elif include_plotlyjs == "inline":
            plotlyjs_tag = self._inline_plotlyjs()
        else:
            plotlyjs_tag = ""

        width = spec["layout"].get("width")
        height = spec["layout"].get("height")
        div_width = f"{width}px" if width else DEFAULT_HTML_WIDTH
        # A full HTML document fills the browser viewport by default, like
        # real Plotly's fig.show() does; a fragment (Jupyter/_repr_html_)
        # keeps a fixed-height box since it has no <head> to anchor a
        # percentage-height chain to.
        fill_height = full_html and height is None
        div_height = f"{height}px" if height else ("100%" if full_html else DEFAULT_HTML_HEIGHT)
        config_json = json.dumps({"responsive": True, "scrollZoom": True})

        resample_js = self._dynamic_resample_js(div_id) if resampled_indices else ""

        plot_call = (
            f'<div id="{div_id}" style="width:{div_width};height:{div_height};"></div>\n'
            f"<script>\n"
            f"(function() {{\n"
            f"var spec = {spec_json};\n"
            f"Plotly.newPlot('{div_id}', spec.data, spec.layout, {config_json});\n"
            f"{resample_js}"
            f"}})();\n"
            f"</script>"
        )

        if not full_html:
            # Self-contained: include the Plotly.js tag here too, since there's
            # no <head> for the full_html branch to put it in.
            if plotlyjs_tag:
                return f"{plotlyjs_tag}\n{plot_call}"
            return plot_call

        viewport_style = (
            "  <style>\n"
            "    html, body { margin: 0; padding: 0; height: 100%; }\n"
            "  </style>\n"
        ) if fill_height else ""

        # Before the Plotly.js tag, so a slow CDN load doesn't delay the
        # page registering itself with the detached viewer.
        heartbeat_tag = f"  {self._heartbeat_js(_heartbeat_ms)}\n" if _heartbeat_ms else ""

        return (
            "<!DOCTYPE html>\n"
            "<html>\n"
            "<head>\n"
            '  <meta charset="utf-8">\n'
            f"{heartbeat_tag}"
            f"  {plotlyjs_tag}\n"
            f"{viewport_style}"
            "</head>\n"
            "<body>\n"
            f"  {plot_call}\n"
            "</body>\n"
            "</html>"
        )

    @staticmethod
    def _inline_plotlyjs() -> str:
        try:
            import plotly
            bundle = Path(plotly.__file__).parent / "package_data" / "plotly.min.js"
            if bundle.exists():
                return f"<script>{bundle.read_text(encoding='utf-8')}</script>"
        except ImportError:
            pass
        return f'<script src="{PLOTLYJS_CDN}"></script>'

    @staticmethod
    def _dynamic_resample_js(div_id: str) -> str:
        """JS that keeps decimated traces at full fidelity for the visible x-range while zooming/panning.

        Calls back to ``/downsample`` on whatever server this page was
        loaded from. Logs to the browser console on every attempt/failure
        (visible in DevTools) rather than failing silently, since a static
        HTML export opened directly (no such backend) is a legitimate case
        where these calls are expected to fail.

        Each fetch covers the visible range plus ``DYNAMIC_RESAMPLE_PAD``
        visible spans on each side (clamped to the data), at
        ``DYNAMIC_RESAMPLE_POINTS`` points per visible span. Panning within
        that window shows real data at once. Fetched windows are kept per
        trace in a least-recently-used cache of
        ``DYNAMIC_RESAMPLE_CACHE_SIZE`` entries. On every relayout the page
        shows a cached window that covers the new view and was fetched at a
        similar zoom level (``DYNAMIC_RESAMPLE_ZOOM_TOLERANCE``), without
        waiting. Once the view gets within half a pad of the shown window's
        edge, or no cached window fits, the next window is fetched after a
        short debounce. A response that arrives after the view moved on is
        cached, and only shown if it fits the current view.

        Plotly.newPlot() does not clone trace data, so ``spec.data[i]`` and
        ``gd.data[i]`` are the same object; Plotly.restyle() overwrites its
        ``.x``/``.y`` in place. A copy of each downsampled trace's original
        arrays is snapshotted right after the initial plot renders and shown
        again whenever the x-axis is autoranged (reset/zoom back out).
        """
        return (
            _DYNAMIC_RESAMPLE_JS
            .replace("__DIV_ID__", div_id)
            .replace("__POINTS__", str(DYNAMIC_RESAMPLE_POINTS))
            .replace("__PAD__", repr(float(DYNAMIC_RESAMPLE_PAD)))
            .replace("__CACHE_SIZE__", str(DYNAMIC_RESAMPLE_CACHE_SIZE))
            .replace("__ZOOM_TOLERANCE__", repr(float(DYNAMIC_RESAMPLE_ZOOM_TOLERANCE)))
        )

    @staticmethod
    def _heartbeat_js(interval_ms: int) -> str:
        """``<script>`` that keeps the detached viewer process (:mod:`plothero._viewer`) alive.

        Each page load picks a random id and pings ``/heartbeat`` every
        ``interval_ms``. ``pagehide`` sends a ``/closed`` beacon so the
        viewer can exit promptly once the last page is gone, instead of
        waiting for the heartbeats to time out. A page restored from the
        back/forward cache pings again right away.
        """
        return (
            "<script>\n"
            "(function() {\n"
            "  var page = Math.random().toString(36).slice(2) + Date.now().toString(36);\n"
            "  function beat() {\n"
            "    fetch('/heartbeat?page=' + page, {cache: 'no-store'}).catch(function() {});\n"
            "  }\n"
            "  beat();\n"
            f"  setInterval(beat, {int(interval_ms)});\n"
            "  window.addEventListener('pagehide', function() {\n"
            "    if (navigator.sendBeacon) { navigator.sendBeacon('/closed?page=' + page); }\n"
            "  });\n"
            "  window.addEventListener('pageshow', function(evt) { if (evt.persisted) { beat(); } });\n"
            "})();\n"
            "</script>"
        )

    def write_html(self, file: Union[str, Path], **kwargs) -> None:
        """Write the figure to an HTML file (``full_html``/``include_plotlyjs`` kwargs supported)."""
        Path(file).write_text(self.to_html(**kwargs), encoding="utf-8")

    def show(self, *, detached: bool = True) -> "Figure":
        """Render the figure and open it in the default web browser via a local HTTP server.

        Zooming/panning into a decimated trace re-fetches real full-resolution
        data for the visible range from that server, instead of just
        interpolating the original fixed-size decimation (see
        :func:`_serve_figure_locally`).

        Args:
            detached: If ``True`` (default), the server runs in a separate
                background process (see :mod:`plothero._viewer`), and
                ``show()`` returns as soon as it is up. Your script can
                finish while the figure stays open and zooming keeps
                working, like a MATLAB figure. That process exits on its
                own shortly after the last browser tab showing the figure
                is closed, and also if no browser ever connects. If the
                viewer process cannot be started, ``show()`` warns and
                falls back to ``detached=False``.

                If ``False``, the server runs on a thread inside this
                process. That thread is not a daemon, so it keeps the
                process alive for as long as it runs: in a plain script the
                program won't exit at its last line while the server is up,
                so press Ctrl+C (or close the terminal) once you're done
                zooming.

        Returns:
            The figure itself, for chaining.
        """
        downsampled = any(trace.was_downsampled() for trace in self.traces)
        if detached:
            from plothero import _viewer

            try:
                url = _viewer.launch(self).url
            except (OSError, RuntimeError) as exc:
                warnings.warn(
                    f"plothero: could not start the detached viewer process ({exc}); "
                    "serving the figure from this process instead.",
                    RuntimeWarning,
                    stacklevel=2,
                )
                return self.show(detached=False)
            if downsampled:
                print(
                    f"plothero: serving {url} from a background viewer process -- "
                    "zooming/panning keeps re-fetching full-resolution data after this "
                    "script exits. The viewer stops when the page is closed."
                )
        else:
            url, _server = _serve_figure_locally(self)
            if downsampled:
                print(
                    f"plothero: serving {url} -- this process will keep running so "
                    "zooming/panning can keep re-fetching full-resolution data. "
                    "Press Ctrl+C to stop."
                )
        webbrowser.open(url)
        return self

    def _repr_html_(self) -> str:
        """Jupyter notebook / JupyterLab inline rendering."""
        return self.to_html(full_html=False, include_plotlyjs="cdn")

    def to_plotly_figure(self):
        """Convert to a real ``plotly.graph_objects.Figure`` (requires ``pip install plotly``)."""
        try:
            import plotly.graph_objects as go
        except ImportError as exc:
            raise ImportError(
                "Install the 'plotly' package to use to_plotly_figure(): pip install plotly"
            ) from exc
        return go.Figure(self.to_dict())

    def __repr__(self) -> str:
        return f"Figure(traces={len(self.traces)}, title={self._layout.data.get('title')!r})"
