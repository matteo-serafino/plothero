import numpy as np
import pytest

from plothero.downsample import (
    DownsampleMethod,
    lttb_downsample,
    minmax_downsample,
    rust_available,
)


def test_rust_available_is_bool():
    assert isinstance(rust_available(), bool)


def test_downsample_method_values():
    assert DownsampleMethod.LTTB.value == "lttb"
    assert DownsampleMethod.MINMAX.value == "minmax"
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


@pytest.mark.parametrize("dtype", [np.float32, np.int64])
def test_downsample_accepts_non_float64_input(dtype):
    x = np.arange(1_000, dtype=dtype)
    y = np.arange(1_000, dtype=dtype)
    x_out, y_out = lttb_downsample(x, y, threshold=100)
    assert len(x_out) == 100
    x_out, y_out = minmax_downsample(x, y, n_out=100)
    assert len(x_out) <= 100
