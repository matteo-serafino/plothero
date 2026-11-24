import numpy as np
import pytest

from plothero import downsample as ds
from plothero.downsample import (
    DownsampleMethod,
    _lttb_py,
    _m4_py,
    _minmax_py,
    lttb_downsample,
    m4_downsample,
    minmax_downsample,
    rust_available,
)


def test_rust_available_is_bool():
    assert isinstance(rust_available(), bool)


def test_downsample_method_values():
    assert DownsampleMethod.LTTB.value == "lttb"
    assert DownsampleMethod.MINMAX.value == "minmax"
    assert DownsampleMethod.M4.value == "m4"
    assert DownsampleMethod.NONE.value == "none"


class TestLTTB:
    def test_returns_original_when_threshold_exceeds_length(self):
        x = np.arange(10, dtype=np.float64)
        y = np.sin(x)
        x_out, y_out = lttb_downsample(x, y, threshold=20)
        np.testing.assert_array_equal(x_out, x)
        np.testing.assert_array_equal(y_out, y)

    def test_downsamples_to_requested_length(self):
        x = np.arange(10_000, dtype=np.float64)
        y = np.sin(x / 100.0)
        x_out, y_out = lttb_downsample(x, y, threshold=500)
        assert len(x_out) == 500
        assert len(y_out) == 500

    def test_preserves_first_and_last_point(self):
        x = np.arange(10_000, dtype=np.float64)
        y = np.sin(x / 100.0)
        x_out, y_out = lttb_downsample(x, y, threshold=500)
        assert x_out[0] == x[0]
        assert x_out[-1] == x[-1]
        assert y_out[0] == y[0]
        assert y_out[-1] == y[-1]

    def test_output_x_is_monotonic(self):
        x = np.arange(5_000, dtype=np.float64)
        y = np.random.default_rng(0).standard_normal(5_000)
        x_out, _ = lttb_downsample(x, y, threshold=200)
        assert np.all(np.diff(x_out) > 0)


class TestMinMax:
    def test_returns_original_when_n_out_exceeds_length(self):
        x = np.arange(10, dtype=np.float64)
        y = np.sin(x)
        x_out, y_out = minmax_downsample(x, y, n_out=20)
        np.testing.assert_array_equal(x_out, x)
        np.testing.assert_array_equal(y_out, y)

    def test_downsamples_to_approximately_requested_length(self):
        x = np.arange(10_000, dtype=np.float64)
        y = np.sin(x / 100.0)
        x_out, y_out = minmax_downsample(x, y, n_out=500)
        assert len(x_out) <= 500
        assert len(x_out) == len(y_out)

    def test_preserves_global_peak(self):
        x = np.arange(10_000, dtype=np.float64)
        y = np.zeros_like(x)
        y[5_000] = 1000.0  # single sharp spike, easy to lose with naive decimation
        _, y_out = minmax_downsample(x, y, n_out=200)
        assert y_out.max() == 1000.0

    def test_preserves_global_trough(self):
        x = np.arange(10_000, dtype=np.float64)
        y = np.zeros_like(x)
        y[3_333] = -1000.0
        _, y_out = minmax_downsample(x, y, n_out=200)
        assert y_out.min() == -1000.0


class TestM4:
    def test_returns_original_when_n_out_exceeds_length(self):
        x = np.arange(10, dtype=np.float64)
        y = np.sin(x)
        x_out, y_out = m4_downsample(x, y, n_out=20)
        np.testing.assert_array_equal(x_out, x)
        np.testing.assert_array_equal(y_out, y)

    def test_downsamples_to_at_most_requested_length(self):
        x = np.arange(10_000, dtype=np.float64)
        y = np.sin(x / 100.0)
        x_out, y_out = m4_downsample(x, y, n_out=400)
        assert len(x_out) <= 400
        assert len(x_out) == len(y_out)

    def test_preserves_global_peak_and_trough(self):
        x = np.arange(10_000, dtype=np.float64)
        y = np.zeros_like(x)
        y[5_000] = 1000.0
        y[3_333] = -1000.0
        _, y_out = m4_downsample(x, y, n_out=200)
        assert y_out.max() == 1000.0
        assert y_out.min() == -1000.0

    def test_preserves_first_and_last_point(self):
        x = np.arange(10_000, dtype=np.float64)
        y = np.sin(x / 100.0)
        x_out, y_out = m4_downsample(x, y, n_out=400)
        assert x_out[0] == x[0]
        assert x_out[-1] == x[-1]
        assert y_out[0] == y[0]
        assert y_out[-1] == y[-1]

    def test_output_x_is_monotonic(self):
        x = np.arange(5_000, dtype=np.float64)
        y = np.random.default_rng(0).standard_normal(5_000)
        x_out, _ = m4_downsample(x, y, n_out=200)
        assert np.all(np.diff(x_out) > 0)

    def test_keeps_at_most_four_points_per_bucket(self):
        x = np.arange(10_000, dtype=np.float64)
        y = np.sin(x / 100.0)
        n_out = 400
        x_out, _ = m4_downsample(x, y, n_out=n_out)
        assert len(x_out) <= n_out


@pytest.mark.parametrize("dtype", [np.float32, np.int64])
def test_downsample_accepts_non_float64_input(dtype):
    x = np.arange(1_000, dtype=dtype)
    y = np.arange(1_000, dtype=dtype)
    x_out, _ = lttb_downsample(x, y, threshold=100)
    assert len(x_out) == 100
    x_out, _ = minmax_downsample(x, y, n_out=100)
    assert len(x_out) <= 100
    x_out, _ = m4_downsample(x, y, n_out=100)
    assert len(x_out) <= 100


def _signal(n=3_000):
    x = np.arange(n, dtype=np.float64)
    rng = np.random.default_rng(0)
    y = np.sin(x / 50.0) + 0.1 * rng.standard_normal(n)
    return x, y


@pytest.mark.skipif(not rust_available(), reason="Rust extension not built")
class TestPythonFallbackMatchesRust:
    """The pure-Python fallbacks must give the same output as the Rust core."""

    @pytest.mark.parametrize("n_out", [3, 10, 100, 777])
    def test_lttb(self, n_out):
        x, y = _signal()
        px, py = _lttb_py(x, y, n_out)
        rx, ry = ds._lttb_rs(x, y, n_out)
        np.testing.assert_array_equal(px, rx)
        np.testing.assert_array_equal(py, ry)

    @pytest.mark.parametrize("n_out", [2, 10, 101, 600])
    def test_minmax(self, n_out):
        x, y = _signal()
        px, py = _minmax_py(x, y, n_out)
        rx, ry = ds._minmax_rs(x, y, n_out)
        np.testing.assert_array_equal(px, rx)
        np.testing.assert_array_equal(py, ry)

    @pytest.mark.parametrize("n_out", [4, 10, 101, 600])
    def test_m4(self, n_out):
        x, y = _signal()
        px, py = _m4_py(x, y, n_out)
        rx, ry = ds._m4_rs(x, y, n_out)
        np.testing.assert_array_equal(px, rx)
        np.testing.assert_array_equal(py, ry)

    @pytest.mark.parametrize("pair", ["minmax", "m4"])
    def test_constant_signal(self, pair):
        x = np.arange(1_000, dtype=np.float64)
        y = np.ones_like(x)
        py_fn, rs_fn = {"minmax": (_minmax_py, ds._minmax_rs), "m4": (_m4_py, ds._m4_rs)}[pair]
        px, py = py_fn(x, y, 50)
        rx, ry = rs_fn(x, y, 50)
        np.testing.assert_array_equal(px, rx)
        np.testing.assert_array_equal(py, ry)


class TestPythonFallbacks:
    def test_lttb_passthrough_when_threshold_covers_input(self):
        x, y = _signal(10)
        for t in (0, 10, 50):
            ox, oy = _lttb_py(x, y, t)
            np.testing.assert_array_equal(ox, x)
            np.testing.assert_array_equal(oy, y)

    def test_lttb_threshold_below_three_keeps_endpoints(self):
        x, y = _signal(100)
        ox, oy = _lttb_py(x, y, 2)
        np.testing.assert_array_equal(ox, [x[0], x[-1]])
        np.testing.assert_array_equal(oy, [y[0], y[-1]])

    def test_lttb_shape_endpoints_and_order(self):
        x, y = _signal()
        ox, oy = _lttb_py(x, y, 200)
        assert ox.shape == oy.shape == (200,)
        assert (ox[0], ox[-1]) == (x[0], x[-1])
        assert np.all(np.diff(ox) > 0)
        # every output point is an original sample
        np.testing.assert_array_equal(y[ox.astype(int)], oy)

    def test_minmax_passthrough(self):
        x, y = _signal(10)
        for n in (0, 10, 99):
            ox, oy = _minmax_py(x, y, n)
            np.testing.assert_array_equal(ox, x)
            np.testing.assert_array_equal(oy, y)

    def test_minmax_keeps_bucket_extremes_in_order(self):
        x = np.arange(8, dtype=np.float64)
        y = np.array([0, 5, 1, 2, 9, 3, 4, -1], dtype=np.float64)
        ox, oy = _minmax_py(x, y, 4)
        # bucket 1: min at 0, max at 1; bucket 2: max at 4, min at 7 (max first)
        np.testing.assert_array_equal(ox, [0, 1, 4, 7])
        np.testing.assert_array_equal(oy, [0, 5, 9, -1])

    def test_minmax_flat_bucket_emits_single_point(self):
        x = np.arange(10, dtype=np.float64)
        ox, oy = _minmax_py(x, np.full(10, 2.0), 4)
        assert len(ox) == 2
        np.testing.assert_array_equal(oy, [2.0, 2.0])

    def test_minmax_tiny_n_out_uses_one_bucket(self):
        x, y = _signal(100)
        ox, oy = _minmax_py(x, y, 1)
        assert len(ox) <= 2
        assert y.min() in oy
        assert y.max() in oy

    def test_m4_passthrough(self):
        x, y = _signal(10)
        for n in (0, 10, 99):
            ox, oy = _m4_py(x, y, n)
            np.testing.assert_array_equal(ox, x)
            np.testing.assert_array_equal(oy, y)

    def test_m4_keeps_first_last_min_max_per_bucket(self):
        x = np.arange(8, dtype=np.float64)
        y = np.array([1, 5, -2, 3, 4, 0, 9, 2], dtype=np.float64)
        # a single bucket: first=0, min=2, max=6, last=7
        ox, oy = _m4_py(x, y, 4)
        np.testing.assert_array_equal(ox, [0, 2, 6, 7])
        np.testing.assert_array_equal(oy, [1, -2, 9, 2])

    def test_m4_deduplicates_constant_bucket(self):
        x = np.arange(20, dtype=np.float64)
        ox, _ = _m4_py(x, np.zeros(20), 8)
        # per bucket: first and last only (min and max coincide with first)
        assert len(ox) == 2 * 2
        assert np.all(np.diff(ox) > 0)


class TestDispatchWithoutRust:
    @pytest.mark.parametrize("name", ["lttb_downsample", "minmax_downsample", "m4_downsample"])
    def test_public_functions_use_fallback(self, monkeypatch, name):
        monkeypatch.setattr(ds, "RUST_AVAILABLE", False)
        x, y = _signal()
        ox, oy = getattr(ds, name)(x, y, 100)
        py_fn = {"lttb_downsample": _lttb_py, "minmax_downsample": _minmax_py, "m4_downsample": _m4_py}[name]
        ex, ey = py_fn(x, y, 100)
        np.testing.assert_array_equal(ox, ex)
        np.testing.assert_array_equal(oy, ey)
        assert ox.dtype == np.float64
        assert ds.rust_available() is False

    @pytest.mark.parametrize(
        ("name", "attr"),
        [("lttb_downsample", "_lttb_rs"), ("minmax_downsample", "_minmax_rs"), ("m4_downsample", "_m4_rs")],
    )
    def test_public_functions_use_rust_when_flagged(self, monkeypatch, name, attr):
        calls = []

        def fake(x, y, n):
            calls.append((x.dtype, y.dtype, n))
            return x[:1], y[:1]

        monkeypatch.setattr(ds, "RUST_AVAILABLE", True)
        monkeypatch.setattr(ds, attr, fake, raising=False)
        ox, oy = getattr(ds, name)([1, 2, 3], [4, 5, 6], 7)
        assert calls == [(np.float64, np.float64, 7)]
        np.testing.assert_array_equal(ox, [1.0])
        np.testing.assert_array_equal(oy, [4.0])

    def test_inputs_are_coerced_to_float64(self, monkeypatch):
        monkeypatch.setattr(ds, "RUST_AVAILABLE", False)
        x = list(range(100))
        y = [i % 7 for i in range(100)]
        ox, oy = ds.minmax_downsample(x, y, 10)
        assert ox.dtype == oy.dtype == np.float64
