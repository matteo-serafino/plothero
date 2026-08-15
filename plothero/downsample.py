"""Downsampling backends.

Uses the compiled Rust extension (``plothero._core``) when available, and
falls back to a pure-Python implementation otherwise so the package still
works (just slower) without a Rust toolchain.
"""

from __future__ import annotations

import enum

import numpy as np

try:
    from plothero._core import lttb_downsample as _lttb_rs
    from plothero._core import m4_downsample as _m4_rs
    from plothero._core import minmax_downsample as _minmax_rs
    RUST_AVAILABLE = True
except ImportError:
    RUST_AVAILABLE = False

DEFAULT_THRESHOLD = 5_000  # points above this trigger automatic downsampling


class DownsampleMethod(enum.Enum):
    """Downsampling algorithm to use when rendering large traces."""
    LTTB = "lttb"       # Best visual fidelity for smooth signals
    MINMAX = "minmax"   # Preserves peaks/troughs — preferred for biomedical signals
    M4 = "m4"           # Preserves peaks/troughs *and* bucket boundaries — twice MinMax's point cost
    NONE = "none"       # No downsampling (renders all points — use with care)


def _lttb_py(x: np.ndarray, y: np.ndarray, threshold: int):
    """LTTB downsampling — pure Python fallback."""
    n = len(x)
    if threshold == 0 or threshold >= n:
        return x, y
    if threshold < 3:
        return np.array([x[0], x[-1]]), np.array([y[0], y[-1]])

    out_x = [x[0]]
    out_y = [y[0]]
    bucket_size = (n - 2) / (threshold - 2)
    last_idx = 0

    for i in range(threshold - 2):
        curr_start = max(int(i * bucket_size + 1), 1)
        curr_end = min(int((i + 1) * bucket_size + 1), n - 1)

        next_start = int((i + 1) * bucket_size + 1)
        next_end = min(int((i + 2) * bucket_size + 1), n)
        next_start = min(next_start, n - 1)

        avg_x = float(np.mean(x[next_start:next_end]))
        avg_y = float(np.mean(y[next_start:next_end]))

        ax, ay = float(x[last_idx]), float(y[last_idx])
        max_area = -1.0
        max_idx = curr_start

        for j in range(curr_start, curr_end + 1):
            area = abs((ax - avg_x) * (float(y[j]) - ay) - (ax - float(x[j])) * (avg_y - ay))
            if area > max_area:
                max_area = area
                max_idx = j

        out_x.append(x[max_idx])
        out_y.append(y[max_idx])
        last_idx = max_idx

    out_x.append(x[-1])
    out_y.append(y[-1])
    return np.array(out_x, dtype=np.float64), np.array(out_y, dtype=np.float64)


def _minmax_py(x: np.ndarray, y: np.ndarray, n_out: int):
    """MinMax downsampling — pure Python fallback."""
    n = len(x)
    if n_out == 0 or n_out >= n:
        return x, y

    n_buckets = max(n_out // 2, 1)
    bucket_size = n / n_buckets

    out_x: list = []
    out_y: list = []

    for i in range(n_buckets):
        start = int(i * bucket_size)
        end = min(int((i + 1) * bucket_size), n)
        if start >= end:
            continue

        bucket_y = y[start:end]
        min_idx = start + int(np.argmin(bucket_y))
        max_idx = start + int(np.argmax(bucket_y))

        if min_idx == max_idx:
            out_x.append(x[min_idx])
            out_y.append(y[min_idx])
        elif min_idx < max_idx:
            out_x.extend([x[min_idx], x[max_idx]])
            out_y.extend([y[min_idx], y[max_idx]])
        else:
            out_x.extend([x[max_idx], x[min_idx]])
            out_y.extend([y[max_idx], y[min_idx]])

    return np.array(out_x, dtype=np.float64), np.array(out_y, dtype=np.float64)


def _m4_py(x: np.ndarray, y: np.ndarray, n_out: int):
    """M4 downsampling — pure Python fallback."""
    n = len(x)
    if n_out == 0 or n_out >= n:
        return x, y

    n_buckets = max(n_out // 4, 1)
    bucket_size = n / n_buckets

    out_x: list = []
    out_y: list = []

    for i in range(n_buckets):
        start = int(i * bucket_size)
        end = min(int((i + 1) * bucket_size), n)
        if start >= end:
            continue

        bucket_y = y[start:end]
        first_idx = start
        last_idx = end - 1
        min_idx = start + int(np.argmin(bucket_y))
        max_idx = start + int(np.argmax(bucket_y))

        # Chronological order, deduplicated (a bucket with < 4 distinct
        # samples would otherwise repeat a point, e.g. first == min).
        for idx in sorted({first_idx, min_idx, max_idx, last_idx}):
            out_x.append(x[idx])
            out_y.append(y[idx])

    return np.array(out_x, dtype=np.float64), np.array(out_y, dtype=np.float64)


def lttb_downsample(x: np.ndarray, y: np.ndarray, threshold: int):
    """Downsample ``(x, y)`` to ``threshold`` points using LTTB.

    Returns ``(x_out, y_out)`` as float64 numpy arrays. Uses the compiled
    Rust extension when available, otherwise a pure-Python fallback.
    """
    x = np.ascontiguousarray(x, dtype=np.float64)
    y = np.ascontiguousarray(y, dtype=np.float64)
    if RUST_AVAILABLE:
        return _lttb_rs(x, y, threshold)
    return _lttb_py(x, y, threshold)


def minmax_downsample(x: np.ndarray, y: np.ndarray, n_out: int):
    """Downsample ``(x, y)`` to ~``n_out`` points using Min/Max decimation.

    Returns ``(x_out, y_out)`` as float64 numpy arrays. Uses the compiled
    Rust extension when available, otherwise a pure-Python fallback.
    """
    x = np.ascontiguousarray(x, dtype=np.float64)
    y = np.ascontiguousarray(y, dtype=np.float64)
    if RUST_AVAILABLE:
        return _minmax_rs(x, y, n_out)
    return _minmax_py(x, y, n_out)


def m4_downsample(x: np.ndarray, y: np.ndarray, n_out: int):
    """Downsample ``(x, y)`` to ~``n_out`` points using M4 decimation.

    Keeps the first, last, minimum, and maximum sample of each bucket
    (deduplicated, in chronological order) — like Min/Max, but also
    preserving each bucket's boundary samples at up to twice the point
    cost per bucket.

    Returns ``(x_out, y_out)`` as float64 numpy arrays. Uses the compiled
    Rust extension when available, otherwise a pure-Python fallback.
    """
    x = np.ascontiguousarray(x, dtype=np.float64)
    y = np.ascontiguousarray(y, dtype=np.float64)
    if RUST_AVAILABLE:
        return _m4_rs(x, y, n_out)
    return _m4_py(x, y, n_out)


def rust_available() -> bool:
    """Return ``True`` if the compiled Rust extension is loaded."""
    return RUST_AVAILABLE
