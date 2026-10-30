"""Detached viewer process behind ``Figure.show()``.

``show()`` (parent side, :func:`launch`) renders the figure page, saves
each decimated trace's full-resolution data next to it in a temp
directory, and starts ``python -m plothero._viewer <dir>`` in a new session
(POSIX) or as a detached process (Windows). The child (:func:`main`) loads
everything back into memory, deletes the temp directory, binds an
ephemeral port, and reports its URL on stdout. The parent reads that one
line, opens the browser, and returns, so the calling script can finish
while the figure keeps serving ``/downsample`` requests.

The child exits on its own (see :class:`PageTracker`):

- once every page that loaded the figure has sent a ``pagehide`` beacon
  (or stopped sending heartbeats) and nothing new connects within a short
  grace period, which also covers reloads;
- if no page ever starts sending heartbeats within ``connect_timeout`` of
  the last request (or of reporting its URL, if nothing connects at all).

Trace data travels as a plain ``.npz`` file (loaded with
``allow_pickle=False``) plus a JSON manifest, so no user objects are
pickled.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Callable, NamedTuple, Optional

import numpy as np

# Defaults for the viewer's lifecycle, in seconds. Module-level so tests
# (and a script that knows what it's doing) can shorten them before show().
HEARTBEAT_INTERVAL = 5.0
# Generous on purpose: browsers throttle timers in background tabs (Chrome
# down to once per minute), and a closed tab is normally detected right
# away through its pagehide beacon, not through this timeout.
IDLE_TIMEOUT = 120.0
CLOSE_GRACE = 10.0
CONNECT_TIMEOUT = 120.0
STARTUP_TIMEOUT = 60.0
POLL_INTERVAL = 0.25

_URL_PREFIX = "PLOTHERO_VIEWER_URL "
_MANIFEST = "manifest.json"
_PAGE = "figure.html"
_DATA = "traces.npz"

# Popen handles of launched viewers, kept so they aren't garbage-collected
# (with a ResourceWarning) while still running, and reaped once they exit.
_children: list = []


class ViewerHandle(NamedTuple):
    """A launched viewer process: its ``url`` and ``process``."""

    url: str
    process: subprocess.Popen


class PageTracker:
    """Decides when the viewer process should exit, from the requests it receives.

    Thread-safe: the HTTP handler threads call :meth:`activity`,
    :meth:`heartbeat` and :meth:`closed`, and the main loop polls
    :meth:`should_exit`.

    Args:
        idle_timeout: A page that hasn't sent a heartbeat for this long
            is considered gone (tab crashed, browser killed, ...).
        close_grace: Once no page is left, exit after this long without
            any new request. Covers a reload, whose ``pagehide`` beacon
            arrives just before the new page registers.
        connect_timeout: Until a first heartbeat arrives, exit after this
            long without any request (counted from the latest
            :meth:`activity`, which the viewer also calls once it has
            reported its URL).
        clock: Monotonic time source, injectable for tests.
    """

    def __init__(
        self,
        idle_timeout: float,
        close_grace: float,
        connect_timeout: float,
        clock: Callable[[], float] = time.monotonic,
    ):
        self.idle_timeout = idle_timeout
        self.close_grace = close_grace
        self.connect_timeout = connect_timeout
        self._clock = clock
        self._lock = threading.Lock()
        self._pages: dict[str, float] = {}
        self._ever_heartbeat = False
        self._last_request = clock()

    def activity(self) -> None:
        with self._lock:
            self._last_request = self._clock()

    def heartbeat(self, page_id: str) -> None:
        with self._lock:
            now = self._clock()
            self._pages[page_id] = now
            self._last_request = now
            self._ever_heartbeat = True

    def closed(self, page_id: str) -> None:
        with self._lock:
            self._pages.pop(page_id, None)
            self._last_request = self._clock()

    def should_exit(self) -> bool:
        with self._lock:
            now = self._clock()
            idle = now - self._last_request
            if not self._ever_heartbeat:
                return idle > self.connect_timeout
            self._pages = {p: t for p, t in self._pages.items() if now - t <= self.idle_timeout}
            return not self._pages and idle > self.close_grace


# ---------------------------------------------------------------------------
# Parent side
# ---------------------------------------------------------------------------

def _write_payload(figure, directory: Path, heartbeat_interval: float, tracker_settings: dict) -> None:
    html = figure.to_html(
        full_html=True,
        include_plotlyjs="cdn",
        _dynamic_resample=True,
        _heartbeat_ms=max(1, int(heartbeat_interval * 1000)),
    )
    (directory / _PAGE).write_text(html, encoding="utf-8")

    from plothero.downsample import DownsampleMethod

    arrays = {}
    traces = {}
    for i, trace in enumerate(figure.traces):
        if not trace.was_downsampled():
            continue  # the page never calls /downsample for it
        arrays[f"x{i}"] = trace.x_numeric
        arrays[f"y{i}"] = trace.y
        traces[str(i)] = {
            "x_is_datetime": bool(trace.x_is_datetime),
            "downsample_method": DownsampleMethod(trace.downsample_method).value,
            "downsample_threshold": int(trace.downsample_threshold),
        }
    np.savez(directory / _DATA, **arrays)

    manifest = {"n_traces": len(figure.traces), "traces": traces, **tracker_settings}
    (directory / _MANIFEST).write_text(json.dumps(manifest), encoding="utf-8")


def _detach_kwargs() -> dict:
    if os.name == "nt":
        return {"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def _child_env() -> dict:
    # Make the child import this very copy of plothero, even if the parent
    # found it through a sys.path tweak rather than an installed package.
    env = os.environ.copy()
    package_root = str(Path(__file__).resolve().parent.parent)
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = package_root + (os.pathsep + existing if existing else "")
    return env


def _read_url(process: subprocess.Popen, timeout: float) -> tuple[Optional[str], str]:
    """Read the child's stdout until its URL line; returns ``(url or None, other output)``."""
    found: list = []
    output: list = []

    def reader() -> None:
        for raw in process.stdout:
            line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
            if line.startswith(_URL_PREFIX):
                found.append(line[len(_URL_PREFIX):])
                return
            output.append(line)

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    thread.join(timeout)
    return (found[0] if found else None), "\n".join(output)


def launch(
    figure,
    *,
    heartbeat_interval: Optional[float] = None,
    idle_timeout: Optional[float] = None,
    close_grace: Optional[float] = None,
    connect_timeout: Optional[float] = None,
    startup_timeout: Optional[float] = None,
) -> ViewerHandle:
    """Start a detached viewer process serving ``figure`` and wait until it is reachable.

    Timeouts default to the module-level constants. Raises ``OSError`` if
    the process can't be started, ``RuntimeError`` if it doesn't report a
    URL within ``startup_timeout`` (its output is included in the message).
    """
    global _children
    _children = [p for p in _children if p.poll() is None]

    settings = {
        "idle_timeout": IDLE_TIMEOUT if idle_timeout is None else idle_timeout,
        "close_grace": CLOSE_GRACE if close_grace is None else close_grace,
        "connect_timeout": CONNECT_TIMEOUT if connect_timeout is None else connect_timeout,
    }
    directory = Path(tempfile.mkdtemp(prefix="plothero-viewer-"))
    try:
        _write_payload(
            figure,
            directory,
            HEARTBEAT_INTERVAL if heartbeat_interval is None else heartbeat_interval,
            settings,
        )
        process = subprocess.Popen(
            [sys.executable, "-m", "plothero._viewer", str(directory)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            cwd=tempfile.gettempdir(),
            env=_child_env(),
            close_fds=True,
            **_detach_kwargs(),
        )
    except BaseException:
        shutil.rmtree(directory, ignore_errors=True)
        raise

    url, output = _read_url(process, STARTUP_TIMEOUT if startup_timeout is None else startup_timeout)
    if url is None:
        process.kill()
        process.wait()
        process.stdout.close()
        shutil.rmtree(directory, ignore_errors=True)
        detail = f":\n{output}" if output.strip() else ""
        raise RuntimeError(f"viewer process did not report a URL (exit code {process.returncode}){detail}")
    process.stdout.close()
    _children.append(process)
    return ViewerHandle(url, process)


# ---------------------------------------------------------------------------
# Child side
# ---------------------------------------------------------------------------

def _load_payload(directory: Path) -> tuple[bytes, list, dict]:
    from plothero.downsample import DownsampleMethod
    from plothero.graph_objects import Scatter

    manifest = json.loads((directory / _MANIFEST).read_text(encoding="utf-8"))
    body = (directory / _PAGE).read_bytes()
    traces: list = [None] * manifest["n_traces"]
    with np.load(directory / _DATA, allow_pickle=False) as data:
        for key, spec in manifest["traces"].items():
            i = int(key)
            trace = Scatter(
                x=data[f"x{i}"],
                y=data[f"y{i}"],
                downsample_threshold=spec["downsample_threshold"],
                downsample_method=DownsampleMethod(spec["downsample_method"]),
            )
            # x was saved already converted to float64 seconds.
            trace.x_is_datetime = spec["x_is_datetime"]
            traces[i] = trace
    return body, traces, manifest


def _detach_stdio() -> None:
    # Release the parent's pipe (so its reader sees EOF) and the terminal.
    devnull = os.open(os.devnull, os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(devnull, fd)
    os.close(devnull)


def main(argv: Optional[list] = None) -> int:
    from plothero.graph_objects import _make_request_handler, _start_server

    args = sys.argv[1:] if argv is None else argv
    if len(args) != 1:
        print("usage: python -m plothero._viewer <payload-dir>", file=sys.stderr)
        return 2
    directory = Path(args[0])
    try:
        body, traces, manifest = _load_payload(directory)
    finally:
        # Everything is in memory now; nothing is left behind on disk even
        # if this process is later killed.
        shutil.rmtree(directory, ignore_errors=True)

    tracker = PageTracker(manifest["idle_timeout"], manifest["close_grace"], manifest["connect_timeout"])
    url, server = _start_server(_make_request_handler(body, traces, tracker), daemon=True)

    sys.stdout.write(f"{_URL_PREFIX}{url}\n")
    sys.stdout.flush()
    _detach_stdio()
    # The connect window starts once the URL is out, so a slow startup
    # can't use it up before the parent has even read the URL.
    tracker.activity()

    try:
        while not tracker.should_exit():
            time.sleep(POLL_INTERVAL)
    finally:
        server.shutdown()
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
