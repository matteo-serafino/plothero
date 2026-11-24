"""Behaviour of the zoom/pan page script (``Figure._dynamic_resample_js``).

Runs the script in Node (``tests/resample_harness.js``) with a fake Plotly.js
and fetch, so pan caching and prefetching can be tested without a browser.
Skipped when ``node`` is not installed.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np
import pandas as pd
import pytest

from plothero.graph_objects import (
    DYNAMIC_RESAMPLE_CACHE_SIZE,
    DYNAMIC_RESAMPLE_POINTS,
    MAX_RESAMPLE_POINTS,
    Figure,
    Scatter,
    _make_request_handler,
    _start_server,
)

NODE = shutil.which("node")
HARNESS = Path(__file__).with_name("resample_harness.js")

pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")

N = 100_000


def _numeric_figure():
    fig = Figure()
    fig.add_scatter(x=np.arange(N, dtype=np.float64), y=np.sin(np.arange(N) / 100.0), downsample_threshold=1_000)
    return fig


def _plot_script(fig):
    html = fig.to_html(_dynamic_resample=True, include_plotlyjs=False)
    return re.search(r"<script>\n(\(function\(\) \{\nvar spec.*?\}\)\(\);)\n</script>", html, re.S).group(1)


def _run(fig, steps, tmp_path, base=None):
    script = tmp_path / "plot.js"
    script.write_text(_plot_script(fig), encoding="utf-8")
    steps_file = tmp_path / "steps.json"
    steps_file.write_text(json.dumps(steps), encoding="utf-8")
    cmd = [NODE, str(HARNESS), str(script), str(steps_file)] + ([base] if base else [])
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=True)
    return json.loads(out.stdout)


def _fetches(events):
    out = []
    for event in events:
        if "fetch" in event:
            q = parse_qs(urlparse(event["fetch"]).query)
            out.append((q["x0"][0], q["x1"][0], int(q["n"][0])))
    return out


def _restyles(events):
    return [(e["first"], e["last"]) for e in events if "restyle" in e]


def _zoom(a, b):
    return [{"op": "relayout", "range": [a, b]}, {"op": "timers"}, {"op": "respond"}]


def test_zoom_fetches_a_padded_window_after_the_debounce(tmp_path):
    zoom, timers, respond = _run(_numeric_figure(), _zoom(40_000, 41_000), tmp_path)
    assert _fetches(zoom) == []  # debounced
    assert _fetches(timers) == [("39000", "42000", 3 * DYNAMIC_RESAMPLE_POINTS)]
    assert _restyles(respond) == [("39000", "42000")]


def test_pan_inside_the_window_needs_no_fetch_or_restyle(tmp_path):
    steps = [*_zoom(40_000, 41_000), {"op": "relayout", "range": [40_400, 41_400]}, {"op": "timers"}]
    *_, pan, timers = _run(_numeric_figure(), steps, tmp_path)
    assert pan == []
    assert timers == []


def test_pan_near_the_window_edge_prefetches_the_next_window(tmp_path):
    steps = [*_zoom(40_000, 41_000), {"op": "relayout", "range": [40_800, 41_800]}, {"op": "timers"}]
    *_, pan, timers = _run(_numeric_figure(), steps, tmp_path)
    assert pan == []  # the current window still covers the view
    assert _fetches(timers) == [("39800", "42800", 3 * DYNAMIC_RESAMPLE_POINTS)]


def test_pan_back_reuses_the_cached_window_at_once(tmp_path):
    steps = _zoom(40_000, 41_000) + _zoom(45_000, 46_000) + [
        {"op": "relayout", "range": [40_100, 41_100]},
        {"op": "timers"},
    ]
    *_, back, timers = _run(_numeric_figure(), steps, tmp_path)
    assert _restyles(back) == [("39000", "42000")]
    assert _fetches(back) == []
    assert _fetches(timers) == []


def test_zooming_past_the_tolerance_fetches_new_detail(tmp_path):
    steps = [*_zoom(40_000, 41_000), {"op": "relayout", "range": [40_000, 40_400]}, {"op": "timers"}]
    *_, zoom, timers = _run(_numeric_figure(), steps, tmp_path)
    assert _restyles(zoom) == []
    assert _fetches(timers) == [("39600", "40800", 3 * DYNAMIC_RESAMPLE_POINTS)]


def test_y_only_relayout_does_not_refetch(tmp_path):
    steps = [*_zoom(40_000, 41_000), {"op": "yzoom"}, {"op": "timers"}]
    *_, yzoom, timers = _run(_numeric_figure(), steps, tmp_path)
    assert yzoom == []
    assert timers == []


def test_reset_restores_the_original_decimation_without_fetching(tmp_path):
    fig = _numeric_figure()
    original = fig.traces[0].to_plotly_json()["x"]
    steps = [*_zoom(40_000, 41_000), {"op": "reset"}, {"op": "timers"}]
    *_, reset, timers = _run(fig, steps, tmp_path)
    assert _restyles(reset) == [(original[0], original[-1])]
    assert timers == []


def test_window_is_clamped_to_the_data(tmp_path):
    _, timers, _ = _run(_numeric_figure(), _zoom(-500, 500), tmp_path)
    assert _fetches(timers) == [("0", "1500", int(1.5 * DYNAMIC_RESAMPLE_POINTS))]


def test_late_response_for_an_old_view_is_not_shown(tmp_path):
    steps = [
        {"op": "relayout", "range": [10_000, 11_000]}, {"op": "timers"},
        {"op": "relayout", "range": [60_000, 61_000]}, {"op": "timers"},
        {"op": "respond", "order": [1]},
        {"op": "respond", "order": [0]},
    ]
    *_, newer, older = _run(_numeric_figure(), steps, tmp_path)
    assert _restyles(newer) == [("59000", "62000")]
    assert _restyles(older) == []


def test_cache_keeps_only_the_most_recent_windows(tmp_path):
    starts = [10_000 + 5_000 * k for k in range(DYNAMIC_RESAMPLE_CACHE_SIZE + 1)]
    steps = []
    for start in starts:
        steps += _zoom(start, start + 1_000)
    # The oldest window was evicted; the second oldest is still cached.
    steps += [{"op": "relayout", "range": [starts[1], starts[1] + 1_000]}, {"op": "timers"}]
    steps += [{"op": "relayout", "range": [starts[0], starts[0] + 1_000]}, {"op": "timers"}]
    *_, second, second_timers, oldest, oldest_timers = _run(_numeric_figure(), steps, tmp_path)
    assert _restyles(second)
    assert _fetches(second_timers) == []
    assert _restyles(oldest) == []
    assert len(_fetches(oldest_timers)) == 1


def test_datetime_window_round_trips_through_the_real_server(tmp_path):
    ts = pd.date_range("2026-01-01", periods=N, freq="s")
    fig = Figure()
    fig.add_trace(Scatter(x=ts, y=np.sin(np.arange(N) / 100.0), downsample_threshold=1_000))
    url, server = _start_server(_make_request_handler(b"", list(fig.traces)), daemon=True)
    try:
        _, timers, respond = _run(fig, _zoom("2026-01-01 10:00", "2026-01-01 11:00:00.5"), tmp_path, base=url)
    finally:
        server.shutdown()

    (x0, x1, n), = _fetches(timers)
    # One visible span (1 h 0.5 s) of padding on each side.
    assert (x0, x1) == ("2026-01-01T08:59:59.500", "2026-01-01T12:00:01.000")
    assert n <= MAX_RESAMPLE_POINTS
    assert not any("error" in e or "warn" in e for e in respond)
    (first, last), = _restyles(respond)
    # One sample past each edge, at the trace's 1 s spacing.
    assert first.startswith("2026-01-01T08:59:59")
    assert last.startswith("2026-01-01T12:00:02")
