import errno
import json
import os
import queue
import signal
import socket
import subprocess
import sys
import textwrap
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
import pytest

from plothero import DownsampleMethod, _viewer, graph_objects
from plothero.graph_objects import Figure, Scatter
from plothero.subplots import make_subplots

N = 200_000
PACKAGE_ROOT = str(Path(_viewer.__file__).resolve().parent.parent)


def _datetime_x(n=N):
    return np.datetime64("2024-01-01T00:00:00", "ms") + np.arange(n) * np.timedelta64(10, "ms")


def _numeric_figure():
    x = np.arange(N, dtype=np.float64)
    fig = Figure()
    fig.add_scatter(x=x, y=np.sin(x / 1000.0), downsample_threshold=1_000)
    return fig


def _get(url, timeout=5):
    with urllib.request.urlopen(url, timeout=timeout) as resp:
        return resp.status, resp.read()


def _post(url, timeout=5):
    req = urllib.request.Request(url, data=b"", method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status


def _pid_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _wait_for_pid_exit(pid, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not _pid_alive(pid):
            return True
        time.sleep(0.05)
    return False


@pytest.fixture
def launch():
    """``_viewer.launch`` that kills any viewer still running when the test ends."""
    handles = []

    def _launch(figure, **kwargs):
        kwargs.setdefault("connect_timeout", 30.0)
        handle = _viewer.launch(figure, **kwargs)
        handles.append(handle)
        return handle

    yield _launch
    for handle in handles:
        if handle.process.poll() is None:
            handle.process.kill()
        handle.process.wait(timeout=10)


class TestPageTracker:
    class Clock:
        def __init__(self):
            self.now = 0.0

        def __call__(self):
            return self.now

    def _tracker(self, clock, idle=10.0, grace=2.0, connect=30.0):
        return _viewer.PageTracker(idle_timeout=idle, close_grace=grace, connect_timeout=connect, clock=clock)

    def test_exits_after_connect_timeout_when_nothing_connects(self):
        clock = self.Clock()
        tracker = self._tracker(clock, connect=30.0)
        clock.now = 29.0
        assert not tracker.should_exit()
        clock.now = 31.0
        assert tracker.should_exit()

    def test_plain_requests_without_heartbeat_extend_connect_timeout(self):
        clock = self.Clock()
        tracker = self._tracker(clock, connect=30.0)
        clock.now = 25.0
        tracker.activity()  # e.g. the page itself loading
        clock.now = 50.0
        assert not tracker.should_exit()
        clock.now = 56.0
        assert tracker.should_exit()

    def test_stays_alive_while_heartbeating(self):
        clock = self.Clock()
        tracker = self._tracker(clock, idle=10.0, connect=30.0)
        for t in range(0, 300, 5):
            clock.now = float(t)
            tracker.heartbeat("a")
            assert not tracker.should_exit()

    def test_exits_after_heartbeats_stop(self):
        clock = self.Clock()
        tracker = self._tracker(clock, idle=10.0, grace=2.0)
        tracker.heartbeat("a")
        clock.now = 9.0
        assert not tracker.should_exit()
        clock.now = 10.5
        assert tracker.should_exit()

    def test_exits_after_close_grace_once_last_page_closes(self):
        clock = self.Clock()
        tracker = self._tracker(clock, idle=100.0, grace=2.0)
        tracker.heartbeat("a")
        clock.now = 5.0
        tracker.closed("a")
        clock.now = 6.0
        assert not tracker.should_exit()
        clock.now = 7.5
        assert tracker.should_exit()

    def test_reload_within_grace_keeps_viewer_alive(self):
        clock = self.Clock()
        tracker = self._tracker(clock, idle=100.0, grace=2.0)
        tracker.heartbeat("old")
        clock.now = 5.0
        tracker.closed("old")
        clock.now = 5.5
        tracker.heartbeat("new")
        clock.now = 60.0
        assert not tracker.should_exit()

    def test_other_open_page_keeps_viewer_alive(self):
        clock = self.Clock()
        tracker = self._tracker(clock, idle=100.0, grace=2.0)
        tracker.heartbeat("a")
        tracker.heartbeat("b")
        tracker.closed("a")
        clock.now = 50.0
        assert not tracker.should_exit()
        tracker.closed("b")
        clock.now = 53.0
        assert tracker.should_exit()


class TestLaunch:
    def test_serves_page_with_heartbeat_and_dynamic_resample(self, launch):
        handle = launch(_numeric_figure(), heartbeat_interval=1.5)
        status, body = _get(handle.url)
        html = body.decode()
        assert status == 200
        assert "_phDownsample" in html
        assert "setInterval(beat, 1500)" in html

    @pytest.mark.parametrize("method", [DownsampleMethod.MINMAX, DownsampleMethod.LTTB, DownsampleMethod.M4])
    def test_downsample_matches_in_process_resample(self, launch, method):
        x = np.arange(N, dtype=np.float64)
        trace = Scatter(x=x, y=np.sin(x / 1000.0), downsample_threshold=1_000, downsample_method=method)
        fig = Figure()
        fig.add_trace(trace)
        handle = launch(fig)

        _, body = _get(f"{handle.url}downsample?trace=0&x0=12345.5&x1=150000&n=3000")
        assert json.loads(body) == json.loads(json.dumps(trace.resample_range("12345.5", "150000", 3000)))

    def test_datetime_downsample_matches_in_process_resample(self, launch):
        x = _datetime_x()
        trace = Scatter(x=x, y=np.cos(np.arange(N) / 500.0), downsample_threshold=1_000)
        fig = Figure()
        fig.add_trace(trace)
        handle = launch(fig)

        x0, x1 = "2024-01-01 00:05:00.25", "2024-01-01 00:10:00.5"
        query = urllib.parse.urlencode({"trace": 0, "x0": x0, "x1": x1, "n": 2000})
        _, body = _get(f"{handle.url}downsample?{query}")
        data = json.loads(body)
        assert data == trace.resample_range(x0, x1, 2000)
        assert data["x"][0].startswith("2024-01-01T00:05:00.24")

    def test_only_downsampled_traces_are_resampled(self, launch):
        fig = make_subplots(rows=2, cols=1)
        fig.add_bar(x=["a", "b"], y=[1, 2], row=1, col=1)
        fig.add_scatter(y=np.sin(np.arange(N) / 100.0), downsample_threshold=1_000, row=2, col=1)
        handle = launch(fig)

        with pytest.raises(urllib.error.HTTPError) as exc_info:
            _get(f"{handle.url}downsample?trace=0&x0=0&x1=1&n=10")
        assert exc_info.value.code == 400
        _, body = _get(f"{handle.url}downsample?trace=1&x0=1000&x1=1100&n=500")
        assert len(json.loads(body)["x"]) >= 100

    def test_temp_data_is_removed_once_viewer_is_up(self, launch, monkeypatch):
        created = []
        real_mkdtemp = _viewer.tempfile.mkdtemp

        def recording_mkdtemp(*args, **kwargs):
            created.append(real_mkdtemp(*args, **kwargs))
            return created[-1]
        monkeypatch.setattr(_viewer.tempfile, "mkdtemp", recording_mkdtemp)

        handle = launch(_numeric_figure())
        assert handle.process.poll() is None
        assert len(created) == 1
        assert not Path(created[0]).exists()

    def test_start_failure_raises_and_cleans_up(self, monkeypatch, tmp_path):
        monkeypatch.setattr(_viewer.tempfile, "mkdtemp", lambda prefix: str(tmp_path / "payload"))
        (tmp_path / "payload").mkdir()
        monkeypatch.setattr(_viewer.sys, "executable", str(tmp_path / "no-such-python"))
        with pytest.raises(FileNotFoundError) as excinfo:
            _viewer.launch(_numeric_figure())
        assert excinfo.value.errno == errno.ENOENT
        # POSIX names the missing executable in the message, Windows ("[WinError 2]") does not.
        if sys.platform != "win32":
            assert str(tmp_path / "no-such-python") in str(excinfo.value)
        assert not (tmp_path / "payload").exists()

    def test_missing_url_raises_runtime_error_and_kills_child(self, monkeypatch):
        started = []
        real_popen = _viewer.subprocess.Popen

        def recording_popen(*args, **kwargs):
            started.append(real_popen(*args, **kwargs))
            return started[-1]
        monkeypatch.setattr(_viewer.subprocess, "Popen", recording_popen)
        monkeypatch.setattr(_viewer, "_URL_PREFIX", "NEVER PRINTED ")

        with pytest.raises(RuntimeError, match="did not report a URL"):
            _viewer.launch(_numeric_figure(), startup_timeout=30)
        assert len(started) == 1
        assert started[0].returncode is not None


class TestViewerLifecycle:
    def test_exits_when_no_browser_ever_connects(self, launch):
        handle = launch(_numeric_figure(), connect_timeout=0.5)
        assert handle.process.wait(timeout=15) == 0

    def test_stays_alive_while_heartbeating_then_exits_after_idle_timeout(self, launch):
        handle = launch(_numeric_figure(), idle_timeout=1.0, close_grace=0.2)
        deadline = time.monotonic() + 2.5
        while time.monotonic() < deadline:
            assert _get(f"{handle.url}heartbeat?page=p1")[0] == 204
            time.sleep(0.2)
        assert handle.process.poll() is None

        stopped = time.monotonic()
        assert handle.process.wait(timeout=15) == 0
        assert time.monotonic() - stopped >= 0.9

    def test_exits_shortly_after_pagehide_beacon(self, launch):
        handle = launch(_numeric_figure(), idle_timeout=60.0, close_grace=0.3)
        _get(f"{handle.url}heartbeat?page=p1")
        assert _post(f"{handle.url}closed?page=p1") == 204
        assert handle.process.wait(timeout=10) == 0


class _LineQueue:
    """Stands in for ``sys.stdout``; each write lands in ``lines``."""

    def __init__(self):
        self.lines = queue.Queue()

    def write(self, text):
        self.lines.put(text)

    def flush(self):
        pass


class TestColdStart:
    """Regressions for slow first answers from a freshly started viewer (#18)."""

    def test_server_skips_reverse_dns_lookup(self, monkeypatch):
        # http.server's server_bind() calls socket.getfqdn() on the bound
        # address, which can block for tens of seconds where reverse DNS is
        # slow. The viewer never uses the result.
        def fail(*args):
            raise AssertionError("reverse DNS lookup during server start")
        monkeypatch.setattr(socket, "getfqdn", fail)

        url, server = graph_objects._start_server(graph_objects._make_request_handler(b"ok", []), daemon=True)
        try:
            assert _get(url) == (200, b"ok")
        finally:
            server.shutdown()
            server.server_close()

    def test_connect_timeout_counts_from_url_report(self, monkeypatch, tmp_path):
        # A startup slower than connect_timeout must not make the viewer
        # exit (and reset the first request) right after it reports its URL.
        payload = tmp_path / "payload"
        payload.mkdir()
        settings = {"idle_timeout": 60.0, "close_grace": 0.2, "connect_timeout": 1.0}
        _viewer._write_payload(_numeric_figure(), payload, 1.0, settings)

        real_start = graph_objects._start_server

        def slow_start(*args, **kwargs):
            time.sleep(1.5)
            return real_start(*args, **kwargs)
        monkeypatch.setattr(graph_objects, "_start_server", slow_start)
        monkeypatch.setattr(_viewer, "_detach_stdio", lambda: None)
        stdout = _LineQueue()
        monkeypatch.setattr(sys, "stdout", stdout)

        viewer = threading.Thread(target=_viewer.main, args=([str(payload)],), daemon=True)
        viewer.start()
        url = stdout.lines.get(timeout=30).strip()[len(_viewer._URL_PREFIX):]
        reported = time.monotonic()
        try:
            assert _get(url)[0] == 200
        finally:
            viewer.join(timeout=15)
        assert not viewer.is_alive()
        assert time.monotonic() - reported >= 1.0

    def test_datetime_zoom_does_not_import_pandas(self):
        # Importing pandas for the first time in a fresh environment can
        # take several seconds, which would stall the viewer's first zoom.
        code = textwrap.dedent("""
            import sys
            import numpy as np
            from plothero.graph_objects import Scatter

            x = np.datetime64("2024-01-01", "ms") + np.arange(10_000) * np.timedelta64(10, "ms")
            trace = Scatter(x=x, y=np.arange(10_000.0), downsample_threshold=1_000)
            for x0, x1 in [("2024-01-01", "2024-01-01 00:00:30"), ("2024-01-01 00:00:05.25", "2024-01-01T00:01")]:
                trace.resample_range(x0, x1, 500)
            assert "pandas" not in sys.modules, "resample_range imported pandas"
        """)
        result = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, timeout=60,
            env={**os.environ, "PYTHONPATH": PACKAGE_ROOT},
        )
        assert result.returncode == 0, result.stderr


SCRIPT = textwrap.dedent("""
    import time
    import webbrowser

    import numpy as np

    import plothero as ph
    from plothero import _viewer

    _viewer.CONNECT_TIMEOUT = 30.0
    _viewer.IDLE_TIMEOUT = 30.0
    _viewer.CLOSE_GRACE = 0.3

    real_launch = _viewer.launch

    def spy_launch(figure):
        handle = real_launch(figure)
        print("VIEWER", handle.url, handle.process.pid, flush=True)
        return handle

    _viewer.launch = spy_launch
    webbrowser.open = lambda url: True

    x = np.datetime64("2024-01-01T00:00:00", "ms") + np.arange({n}) * np.timedelta64(10, "ms")
    y = np.sin(np.arange({n}) / 1000.0)
    fig = ph.Figure()
    fig.add_trace(ph.Scatter(x=x, y=y, downsample_threshold=1_000))
    fig.show()
    print("SCRIPT DONE", flush=True)
""")


@pytest.mark.skipif(os.name == "nt", reason="uses POSIX signals to probe the orphaned viewer pid")
class TestScriptExits:
    def test_script_exits_while_viewer_keeps_serving(self, tmp_path):
        script = tmp_path / "plot_script.py"
        script.write_text(SCRIPT.format(n=N))

        started = time.monotonic()
        result = subprocess.run(
            [sys.executable, str(script)], capture_output=True, text=True, timeout=60,
            env={**os.environ, "PYTHONPATH": PACKAGE_ROOT},
        )
        elapsed = time.monotonic() - started
        assert result.returncode == 0, result.stderr
        assert "SCRIPT DONE" in result.stdout
        line = next(ln for ln in result.stdout.splitlines() if ln.startswith("VIEWER "))
        _, url, pid = line.split()
        pid = int(pid)

        try:
            assert elapsed < 30
            assert _pid_alive(pid), "viewer died together with the script"

            status, body = _get(url)
            assert status == 200
            assert "_phDownsample" in body.decode()

            x0, x1 = "2024-01-01 00:05:00", "2024-01-01 00:06:00"
            query = urllib.parse.urlencode({"trace": 0, "x0": x0, "x1": x1, "n": 2000})
            _, body = _get(f"{url}downsample?{query}")
            expected = Scatter(x=_datetime_x(), y=np.sin(np.arange(N) / 1000.0), downsample_threshold=1_000)
            assert json.loads(body) == expected.resample_range(x0, x1, 2000)

            _get(f"{url}heartbeat?page=p1")
            _post(f"{url}closed?page=p1")
            assert _wait_for_pid_exit(pid, timeout=10), "viewer did not exit after the page closed"
        finally:
            if _pid_alive(pid):
                os.kill(pid, signal.SIGTERM)


class TestDetachKwargs:
    def test_posix_starts_a_new_session(self, monkeypatch):
        monkeypatch.setattr(_viewer.os, "name", "posix")
        assert _viewer._detach_kwargs() == {"start_new_session": True}

    def test_windows_uses_detached_process_flags(self, monkeypatch):
        # DETACHED_PROCESS only exists in subprocess on Windows, so fake it.
        monkeypatch.setattr(_viewer.os, "name", "nt")
        monkeypatch.setattr(_viewer.subprocess, "DETACHED_PROCESS", 0x8, raising=False)
        monkeypatch.setattr(_viewer.subprocess, "CREATE_NEW_PROCESS_GROUP", 0x200, raising=False)
        assert _viewer._detach_kwargs() == {"creationflags": 0x208}


class TestMainUsage:
    @pytest.mark.parametrize("argv", [[], ["a", "b"]])
    def test_wrong_argument_count_prints_usage(self, argv, capsys):
        assert _viewer.main(argv) == 2
        assert "usage:" in capsys.readouterr().err
