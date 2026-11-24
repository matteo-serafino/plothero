import json
import re
import sys

import numpy as np
import pandas as pd
import pytest

from plothero import DownsampleMethod, graph_objects
from plothero.graph_objects import (
    DYNAMIC_RESAMPLE_CACHE_SIZE,
    DYNAMIC_RESAMPLE_PAD,
    DYNAMIC_RESAMPLE_POINTS,
    DYNAMIC_RESAMPLE_ZOOM_TOLERANCE,
    MAX_RESAMPLE_POINTS,
    Bar,
    Figure,
    Heatmap,
    Layout,
    Scatter,
    _datetime64_to_ns,
    _datetime_bound_to_seconds,
    expand_underscore,
    to_numeric,
    to_plotly_json,
)


class TestScatter:
    def test_requires_y(self):
        with pytest.raises(ValueError, match=re.escape("Scatter requires 'y'")):
            Scatter(x=[1, 2, 3])

    def test_implicit_x_when_omitted(self):
        s = Scatter(y=[10, 20, 30])
        np.testing.assert_array_equal(s.x_numeric, [0.0, 1.0, 2.0])

    @pytest.mark.parametrize(("n", "expected_mode"), [(5, "lines+markers"), (100, "lines")])
    def test_default_mode_depends_on_size(self, n, expected_mode):
        s = Scatter(y=np.arange(n))
        assert s.mode == expected_mode

    def test_explicit_mode_overrides_default(self):
        s = Scatter(y=np.arange(100), mode="markers")
        assert s.mode == "markers"

    def test_magic_underscore_kwargs_become_nested(self):
        s = Scatter(x=[1, 2], y=[1, 2], line_color="red", line_width=3, marker_size=8)
        trace = s.to_plotly_json()
        assert trace["line"] == {"color": "red", "width": 3}
        assert trace["marker"] == {"size": 8}

    def test_explicit_dict_kwargs_pass_through(self):
        s = Scatter(x=[1, 2], y=[1, 2], line=dict(color="blue", dash="dot"), opacity=0.5)
        trace = s.to_plotly_json()
        assert trace["line"] == {"color": "blue", "dash": "dot"}
        assert trace["opacity"] == 0.5

    def test_no_downsampling_below_threshold(self):
        s = Scatter(x=np.arange(100), y=np.arange(100), downsample_threshold=5_000)
        trace = s.to_plotly_json()
        assert len(trace["x"]) == 100

    def test_downsamples_above_threshold(self):
        s = Scatter(x=np.arange(20_000), y=np.sin(np.arange(20_000)), downsample_threshold=1_000)
        trace = s.to_plotly_json()
        assert len(trace["x"]) == 1_000
        assert len(trace["y"]) == 1_000

    def test_downsample_method_none_keeps_all_points(self):
        s = Scatter(
            x=np.arange(20_000),
            y=np.arange(20_000),
            downsample_threshold=1_000,
            downsample_method=DownsampleMethod.NONE,
        )
        trace = s.to_plotly_json()
        assert len(trace["x"]) == 20_000

    def test_downsample_method_m4_used_end_to_end(self):
        s = Scatter(
            x=np.arange(20_000),
            y=np.sin(np.arange(20_000)),
            downsample_threshold=1_000,
            downsample_method=DownsampleMethod.M4,
        )
        trace = s.to_plotly_json()
        assert len(trace["x"]) <= 1_000
        assert len(trace["x"]) == len(trace["y"])

    def test_datetime_x_round_trips_to_iso_strings(self):
        ts = pd.date_range("2024-01-01", periods=5, freq="s")
        s = Scatter(x=ts, y=[1, 2, 3, 4, 5])
        trace = s.to_plotly_json()
        assert s.x_is_datetime is True
        assert trace["x"][0].startswith("2024-01-01T00:00:00")

    def test_name_included_only_when_set(self):
        assert "name" not in Scatter(y=[1, 2]).to_plotly_json()
        assert Scatter(y=[1, 2], name="foo").to_plotly_json()["name"] == "foo"

    def test_type_is_scatter(self):
        assert Scatter(y=[1, 2]).to_plotly_json()["type"] == "scatter"

    def test_was_downsampled_true_above_threshold(self):
        s = Scatter(y=np.arange(20_000), downsample_threshold=1_000)
        assert s.was_downsampled() is True

    def test_was_downsampled_false_below_threshold(self):
        s = Scatter(y=np.arange(100), downsample_threshold=1_000)
        assert s.was_downsampled() is False

    def test_was_downsampled_false_when_method_none(self):
        s = Scatter(y=np.arange(20_000), downsample_threshold=1_000, downsample_method=DownsampleMethod.NONE)
        assert s.was_downsampled() is False

    def test_resample_range_reveals_far_more_points_than_the_static_decimation(self):
        # A trace decimated once to 1,000 points spread over 1M samples has
        # ~1 point per 1,000-sample window on average -- zooming into a
        # narrow slice of it shows almost nothing. resample_range()
        # recomputes from the full-resolution data for just that slice, so
        # it should recover close to the true point density there.
        n = 1_000_000
        x = np.arange(n, dtype=np.float64)
        y = np.sin(x / 1000.0)
        s = Scatter(x=x, y=y, downsample_threshold=1_000, downsample_method=DownsampleMethod.MINMAX)

        x_ds, _ = s.downsample()
        static_window_count = int(((x_ds >= 500_000) & (x_ds <= 500_100)).sum())

        zoomed = s.resample_range("500000", "500100", n=200)

        assert static_window_count <= 2
        assert len(zoomed["x"]) >= 90  # ~100 real samples exist in that window

    def test_resample_range_uses_m4_when_configured(self):
        n = 1_000_000
        x = np.arange(n, dtype=np.float64)
        y = np.sin(x / 1000.0)
        s = Scatter(x=x, y=y, downsample_threshold=1_000, downsample_method=DownsampleMethod.M4)

        zoomed = s.resample_range("500000", "500100", n=200)

        assert len(zoomed["x"]) >= 90  # ~100 real samples exist in that window

    def test_resample_range_numeric_bounds_order_independent(self):
        s = Scatter(x=np.arange(10_000, dtype=np.float64), y=np.arange(10_000, dtype=np.float64))
        forward = s.resample_range("100", "200", n=50)
        backward = s.resample_range("200", "100", n=50)
        assert forward == backward

    def test_resample_range_datetime_matches_pandas_range(self):
        ts = pd.date_range("2024-01-01", periods=200_000, freq="10ms")
        y = np.arange(len(ts), dtype=np.float64)
        s = Scatter(x=ts, y=y)

        result = s.resample_range("2024-01-01 00:00:05.0000", "2024-01-01 00:00:05.5000", n=500)

        assert 40 <= len(result["x"]) <= 60  # ~500ms window at 10ms sampling
        assert result["x"][0].startswith("2024-01-01T00:00:0")

    @pytest.mark.parametrize(
        ("x0", "x1"),
        [
            ("2026-01-01 00:05:00", "2026-01-01 00:10:00"),
            ("2026-01-01 00:05:00.5", "2026-01-01 00:10:00.25"),
            ("2026-01-01 00:05:00", "2026-01-01 00:10:00.5"),
            ("2026-01-01 00:05:00.5", "2026-01-01 00:10:00"),
            ("2026-01-01", "2026-01-01 00:10:00"),
        ],
    )
    def test_resample_range_datetime_bounds_with_different_precision(self, x0, x1):
        # Plotly.js trims trailing zeros from range strings, so the two
        # bounds can differ in precision (issue #15). Every combination
        # must resample the requested window instead of raising.
        ts = pd.date_range("2026-01-01", periods=100_000, freq="s")
        s = Scatter(x=ts, y=np.arange(len(ts), dtype=np.float64))

        result = s.resample_range(x0, x1, n=1_000)

        lo, hi = pd.Timestamp(x0), pd.Timestamp(x1)
        step = pd.Timedelta("1s")  # one extra sample past each edge
        x_out = pd.to_datetime(result["x"])
        assert ((x_out >= lo - step) & (x_out <= hi + step)).all()
        assert len(x_out) >= int(((ts >= lo) & (ts <= hi)).sum())

    def test_resample_range_datetime_bounds_order_independent(self):
        ts = pd.date_range("2026-01-01", periods=100_000, freq="s")
        s = Scatter(x=ts, y=np.arange(len(ts), dtype=np.float64))
        forward = s.resample_range("2026-01-01 00:05:00", "2026-01-01 00:10:00.5", n=1_000)
        backward = s.resample_range("2026-01-01 00:10:00.5", "2026-01-01 00:05:00", n=1_000)
        assert forward == backward

    @pytest.mark.parametrize(
        ("x0", "x1"),
        [
            ("2026-01-01 00:05:00", "2026-01-01 00:10:00.5"),
            ("2026-01-01 00:10:00.5", "2026-01-01 00:05:00"),
            ("2026-01-01", "2026-01-01 00:10:00"),
        ],
    )
    def test_resample_range_datetime_bounds_without_pandas(self, monkeypatch, x0, x1):
        # pandas is an optional dependency and numpy datetime64 x data works
        # without it, so zooming must not depend on pandas either.
        x = np.arange("2026-01-01", "2026-01-02", dtype="datetime64[s]")
        s = Scatter(x=x, y=np.arange(len(x), dtype=np.float64))
        expected = s.resample_range(x0, x1, n=1_000)

        monkeypatch.setitem(sys.modules, "pandas", None)
        with pytest.raises(ImportError):
            import pandas  # noqa: F401

        assert s.resample_range(x0, x1, n=1_000) == expected

    @pytest.mark.parametrize(
        ("bad", "message"),
        [
            ("not-a-date", 'Error parsing datetime string "not-a-date"'),
            ("", "invalid datetime range bound: ''"),
            ("NaT", "invalid datetime range bound: 'NaT'"),
        ],
    )
    def test_resample_range_datetime_rejects_unparseable_bound_without_pandas(self, monkeypatch, bad, message):
        x = np.arange("2026-01-01", "2026-01-02", dtype="datetime64[s]")
        s = Scatter(x=x, y=np.arange(len(x), dtype=np.float64))
        monkeypatch.setitem(sys.modules, "pandas", None)
        with pytest.raises(ValueError, match=re.escape(message)):
            s.resample_range(bad, "2026-01-01 00:10:00", n=100)

    @pytest.mark.parametrize(
        ("bad", "message"),
        [
            ("not-a-date", "not-a-date"),
            ("", "invalid datetime range bound: ''"),
            ("NaT", "invalid datetime range bound: 'NaT'"),
        ],
    )
    def test_resample_range_datetime_rejects_unparseable_bound(self, bad, message):
        ts = pd.date_range("2026-01-01", periods=1_000, freq="s")
        s = Scatter(x=ts, y=np.arange(len(ts), dtype=np.float64))
        with pytest.raises(ValueError, match=re.escape(message)):
            s.resample_range(bad, "2026-01-01 00:10:00", n=100)

    @pytest.mark.parametrize("hide_pandas", [False, True], ids=["pandas", "no-pandas"])
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("9999-01-01", 253_370_764_800.0),
            ("1600-01-01", -11_676_096_000.0),
            ("9999-12-31 23:59:59.123456789", 253_402_300_799.123456789),
            ("1600-01-01 00:00:00.5", -11_676_095_999.5),
            ("9999-01-01T05", 253_370_782_800.0),  # not Plotly's format: pandas or numpy fallback
        ],
    )
    def test_datetime_bound_outside_ns_range_is_exact(self, monkeypatch, hide_pandas, raw, expected):
        # Plotly.js reports years like these when a date axis is zoomed far
        # out. datetime64[ns] only covers about 1677 to 2262, and converting
        # through it wrapped such bounds around to wrong values.
        from plothero.graph_objects import _datetime_bound_to_seconds

        if hide_pandas:
            monkeypatch.setitem(sys.modules, "pandas", None)
        assert _datetime_bound_to_seconds(raw) == pytest.approx(expected, abs=1e-4)


class TestBar:
    def test_requires_x_or_y(self):
        with pytest.raises(ValueError, match=re.escape("Bar requires 'x' and/or 'y'")):
            Bar()

    def test_accepts_x_only(self):
        b = Bar(x=["a", "b", "c"])
        trace = b.to_plotly_json()
        assert trace["x"] == ["a", "b", "c"]
        assert "y" not in trace

    def test_accepts_x_and_y(self):
        b = Bar(x=["a", "b"], y=[1, 2])
        trace = b.to_plotly_json()
        assert trace["x"] == ["a", "b"]
        assert trace["y"] == [1, 2]

    def test_never_downsampled(self):
        assert Bar(y=np.arange(20_000)).was_downsampled() is False

    def test_type_is_bar(self):
        assert Bar(y=[1, 2]).to_plotly_json()["type"] == "bar"

    def test_orientation_included_only_when_set(self):
        assert "orientation" not in Bar(y=[1, 2]).to_plotly_json()
        assert Bar(y=[1, 2], orientation="h").to_plotly_json()["orientation"] == "h"

    def test_name_included_only_when_set(self):
        assert "name" not in Bar(y=[1, 2]).to_plotly_json()
        assert Bar(y=[1, 2], name="foo").to_plotly_json()["name"] == "foo"

    def test_magic_underscore_kwargs_become_nested(self):
        b = Bar(x=["a"], y=[1], marker_color="red")
        assert b.to_plotly_json()["marker"] == {"color": "red"}

    def test_numpy_array_values_are_converted_to_lists(self):
        b = Bar(x=np.array([1, 2]), y=np.array([3, 4]))
        trace = b.to_plotly_json()
        assert trace["x"] == [1, 2]
        assert trace["y"] == [3, 4]


class TestHeatmap:
    def test_requires_z(self):
        with pytest.raises(ValueError, match=re.escape("Heatmap requires 'z'")):
            Heatmap()

    def test_never_downsampled(self):
        assert Heatmap(z=[[1, 2], [3, 4]]).was_downsampled() is False

    def test_type_is_heatmap(self):
        assert Heatmap(z=[[1, 2], [3, 4]]).to_plotly_json()["type"] == "heatmap"

    def test_z_round_trips(self):
        z = [[1, 2, 3], [4, 5, 6]]
        trace = Heatmap(z=z).to_plotly_json()
        assert trace["z"] == z

    def test_x_and_y_included_when_set(self):
        trace = Heatmap(z=[[1, 2]], x=["a", "b"], y=["r1"]).to_plotly_json()
        assert trace["x"] == ["a", "b"]
        assert trace["y"] == ["r1"]

    def test_x_and_y_omitted_when_not_set(self):
        trace = Heatmap(z=[[1, 2]]).to_plotly_json()
        assert "x" not in trace
        assert "y" not in trace

    def test_colorscale_included_when_set(self):
        trace = Heatmap(z=[[1, 2]], colorscale="Viridis").to_plotly_json()
        assert trace["colorscale"] == "Viridis"

    def test_name_included_only_when_set(self):
        assert "name" not in Heatmap(z=[[1]]).to_plotly_json()
        assert Heatmap(z=[[1]], name="foo").to_plotly_json()["name"] == "foo"

    def test_numpy_z_is_converted_to_nested_lists(self):
        trace = Heatmap(z=np.array([[1, 2], [3, 4]])).to_plotly_json()
        assert trace["z"] == [[1, 2], [3, 4]]

    def test_magic_underscore_kwargs_become_nested(self):
        trace = Heatmap(z=[[1, 2]], colorbar_title="Scale").to_plotly_json()
        assert trace["colorbar"] == {"title": "Scale"}


class TestExpandUnderscore:
    def test_nests_known_prefixes(self):
        assert expand_underscore({"xaxis_title": "Time"}) == {"xaxis": {"title": "Time"}}
        assert expand_underscore({"marker_color": "red"}) == {"marker": {"color": "red"}}

    def test_leaves_flat_keys_untouched(self):
        assert expand_underscore({"plot_bgcolor": "white"}) == {"plot_bgcolor": "white"}
        assert expand_underscore({"showlegend": True}) == {"showlegend": True}

    def test_leaves_unknown_prefixes_untouched(self):
        assert expand_underscore({"custom_field": 1}) == {"custom_field": 1}

    def test_merges_multiple_keys_into_same_container(self):
        result = expand_underscore({"xaxis_title": "Time", "xaxis_showgrid": True})
        assert result == {"xaxis": {"title": "Time", "showgrid": True}}


class TestLayout:
    def test_string_title_becomes_text_dict(self):
        layout = Layout(title="My Plot")
        assert layout.to_dict()["title"] == {"text": "My Plot"}

    def test_magic_underscore_kwargs(self):
        layout = Layout(xaxis_title="Time", yaxis_title="Amplitude")
        d = layout.to_dict()
        assert d["xaxis"] == {"title": "Time"}
        assert d["yaxis"] == {"title": "Amplitude"}

    def test_update_deep_merges_instead_of_overwriting(self):
        layout = Layout(xaxis_title="Time")
        layout.update(xaxis_showgrid=False)
        d = layout.to_dict()
        assert d["xaxis"] == {"title": "Time", "showgrid": False}

    def test_update_accepts_positional_dict(self):
        layout = Layout()
        layout.update({"showlegend": False})
        assert layout.to_dict()["showlegend"] is False


class TestFigure:
    def test_add_trace_accepts_scatter_instance(self):
        fig = Figure()
        fig.add_trace(Scatter(y=[1, 2, 3]))
        assert len(fig.data) == 1

    def test_add_trace_accepts_plain_dict(self):
        fig = Figure()
        fig.add_trace({"type": "scatter", "x": [1, 2], "y": [3, 4]})
        assert len(fig.data) == 1
        assert isinstance(fig.data[0], Scatter)

    def test_add_trace_rejects_unsupported_type(self):
        fig = Figure()
        with pytest.raises(NotImplementedError):
            fig.add_trace({"type": "pie", "labels": ["a"], "values": [1]})

    def test_add_trace_accepts_bar_dict(self):
        fig = Figure()
        fig.add_trace({"type": "bar", "x": [1], "y": [2]})
        assert len(fig.data) == 1
        assert isinstance(fig.data[0], Bar)

    def test_add_trace_accepts_heatmap_dict(self):
        fig = Figure()
        fig.add_trace({"type": "heatmap", "z": [[1, 2], [3, 4]]})
        assert len(fig.data) == 1
        assert isinstance(fig.data[0], Heatmap)

    def test_add_bar_shortcut(self):
        fig = Figure()
        fig.add_bar(x=["a", "b"], y=[1, 2], name="b")
        assert fig.data[0].name == "b"
        assert fig.to_dict()["data"][0]["type"] == "bar"

    def test_add_heatmap_shortcut(self):
        fig = Figure()
        fig.add_heatmap(z=[[1, 2], [3, 4]], name="h")
        assert fig.data[0].name == "h"
        assert fig.to_dict()["data"][0]["type"] == "heatmap"

    def test_add_trace_rejects_wrong_type(self):
        fig = Figure()
        with pytest.raises(TypeError):
            fig.add_trace(object())

    def test_add_scatter_shortcut(self):
        fig = Figure()
        fig.add_scatter(x=[1, 2], y=[3, 4], name="s")
        assert fig.data[0].name == "s"

    def test_add_traces_multiple(self):
        fig = Figure()
        fig.add_traces([Scatter(y=[1]), Scatter(y=[2])])
        assert len(fig.data) == 2

    def test_constructor_accepts_data_and_layout(self):
        fig = Figure(data=[Scatter(y=[1, 2])], layout={"title": "T"})
        assert len(fig.data) == 1
        assert fig.layout.to_dict()["title"] == {"text": "T"}

    def test_constructor_does_not_mutate_shared_layout_instance(self):
        shared_layout = Layout(title="Shared")
        fig_a = Figure(layout=shared_layout)
        fig_b = Figure(layout=shared_layout)
        fig_a.update_layout(xaxis_title="Only on A")
        assert "xaxis" not in shared_layout.to_dict()
        assert "xaxis" not in fig_b.layout.to_dict()

    def test_update_layout_merges(self):
        fig = Figure()
        fig.update_layout(title="A", xaxis_title="Time")
        fig.update_layout(yaxis_title="Value")
        d = fig.layout.to_dict()
        assert d["title"] == {"text": "A"}
        assert d["xaxis"] == {"title": "Time"}
        assert d["yaxis"] == {"title": "Value"}

    def test_update_xaxes_and_yaxes(self):
        fig = Figure()
        fig.update_xaxes(showgrid=False)
        fig.update_yaxes(range=[0, 10])
        d = fig.layout.to_dict()
        assert d["xaxis"] == {"showgrid": False}
        assert d["yaxis"] == {"range": [0, 10]}

    def test_to_dict_structure(self):
        fig = Figure()
        fig.add_scatter(x=[1, 2], y=[3, 4])
        fig.update_layout(title="T")
        d = fig.to_dict()
        assert set(d.keys()) == {"data", "layout"}
        assert d["data"][0]["type"] == "scatter"
        assert d["layout"]["title"] == {"text": "T"}

    def test_to_json_is_valid_json(self):
        fig = Figure()
        fig.add_scatter(x=[1, 2], y=[3, 4])
        parsed = json.loads(fig.to_json())
        assert parsed["data"][0]["y"] == [3, 4]

    def test_to_html_full_document_contains_doctype_and_plot_call(self):
        fig = Figure()
        fig.add_scatter(x=[1, 2], y=[3, 4])
        html = fig.to_html()
        assert html.startswith("<!DOCTYPE html>")
        assert "Plotly.newPlot" in html
        assert "cdn.plot.ly" in html

    def test_to_html_fragment_has_no_doctype(self):
        fig = Figure()
        fig.add_scatter(y=[1, 2])
        fragment = fig.to_html(full_html=False)
        assert "<!DOCTYPE" not in fragment
        assert "Plotly.newPlot" in fragment

    def test_to_html_without_plotlyjs_tag(self):
        fig = Figure()
        fig.add_scatter(y=[1, 2])
        html = fig.to_html(include_plotlyjs=False)
        assert "<script src=" not in html

    def test_repr_html_matches_fragment(self):
        fig = Figure()
        fig.add_scatter(y=[1, 2])
        assert fig._repr_html_() == fig.to_html(full_html=False, include_plotlyjs="cdn")

    def test_fragment_includes_plotlyjs_tag_so_jupyter_can_render_standalone(self):
        fig = Figure()
        fig.add_scatter(y=[1, 2])
        fragment = fig.to_html(full_html=False, include_plotlyjs="cdn")
        assert "<script src=" in fragment
        assert "cdn.plot.ly" in fragment
        assert fragment.index("<script src=") < fragment.index("Plotly.newPlot")

    def test_fragment_without_plotlyjs_has_no_script_src(self):
        fig = Figure()
        fig.add_scatter(y=[1, 2])
        fragment = fig.to_html(full_html=False, include_plotlyjs=False)
        assert "<script src=" not in fragment

    def test_write_html_writes_file(self, tmp_path):
        fig = Figure()
        fig.add_scatter(y=[1, 2])
        out = tmp_path / "out.html"
        fig.write_html(out)
        assert out.exists()
        assert "Plotly.newPlot" in out.read_text()

    def test_empty_figure_serializes(self):
        fig = Figure()
        assert fig.to_dict() == {"data": [], "layout": {}}

    def test_to_html_without_dynamic_resample_has_no_resample_wiring(self):
        fig = Figure()
        fig.add_scatter(x=np.arange(20_000), y=np.sin(np.arange(20_000)), downsample_threshold=1_000)
        html = fig.to_html()
        assert "_phDownsample" not in html
        assert "/downsample?trace=" not in html

    def test_to_html_dynamic_resample_flags_only_downsampled_traces(self):
        fig = Figure()
        fig.add_scatter(x=np.arange(20_000), y=np.sin(np.arange(20_000)), downsample_threshold=1_000, name="big")
        fig.add_scatter(x=np.arange(10), y=np.arange(10), name="small")
        html = fig.to_html(_dynamic_resample=True)
        assert "/downsample?trace=" in html
        assert html.count('"_phDownsample": true') == 1

    def test_to_html_dynamic_resample_skips_bar_and_heatmap(self):
        fig = Figure()
        fig.add_scatter(x=np.arange(20_000), y=np.sin(np.arange(20_000)), downsample_threshold=1_000)
        fig.add_bar(x=["a", "b"], y=[1, 2])
        fig.add_heatmap(z=[[1, 2], [3, 4]])
        html = fig.to_html(_dynamic_resample=True)
        assert html.count('"_phDownsample": true') == 1

    def test_to_dict_unaffected_by_dynamic_resample(self):
        # _dynamic_resample must only touch the HTML-embedded spec, never
        # the public to_dict()/to_json()/to_plotly_figure() output.
        fig = Figure()
        fig.add_scatter(x=np.arange(20_000), y=np.sin(np.arange(20_000)), downsample_threshold=1_000)
        fig.to_html(_dynamic_resample=True)
        assert "_phDownsample" not in fig.to_dict()["data"][0]

    def test_to_html_full_document_fills_viewport_by_default(self):
        fig = Figure()
        fig.add_scatter(y=[1, 2])
        html = fig.to_html()
        assert "height:100%;" in html
        assert "600px" not in html
        assert "html, body { margin: 0; padding: 0; height: 100%; }" in html

    def test_to_html_full_document_respects_explicit_height(self):
        fig = Figure()
        fig.add_scatter(y=[1, 2])
        fig.update_layout(height=400)
        html = fig.to_html()
        assert "height:400px;" in html
        assert "html, body { margin: 0; padding: 0; height: 100%; }" not in html

    def test_to_html_full_document_respects_explicit_width_only(self):
        fig = Figure()
        fig.add_scatter(y=[1, 2])
        fig.update_layout(width=500)
        html = fig.to_html()
        assert "width:500px;" in html
        assert "height:100%;" in html
        assert "html, body { margin: 0; padding: 0; height: 100%; }" in html

    def test_to_html_fragment_default_height_unchanged(self):
        fig = Figure()
        fig.add_scatter(y=[1, 2])
        fragment = fig.to_html(full_html=False)
        assert "height:600px;" in fragment
        assert "<style>" not in fragment

    def test_to_html_dynamic_resample_uses_generous_zoom_point_budget(self):
        # The zoom fetch's point count is decoupled from the trace's static
        # downsample_threshold (which only sizes the initial full view) --
        # a zoomed-in fetch covers a slice of the timeline, so it can and
        # should request far more points to look like real data.
        fig = Figure()
        fig.add_scatter(x=np.arange(20_000), y=np.sin(np.arange(20_000)), downsample_threshold=1_000)
        html = fig.to_html(_dynamic_resample=True)
        assert f"var phPoints = {DYNAMIC_RESAMPLE_POINTS}," in html

    def test_to_html_dynamic_resample_js_has_original_cache_and_reset_detection(self):
        fig = Figure()
        fig.add_scatter(x=np.arange(20_000), y=np.sin(np.arange(20_000)), downsample_threshold=1_000)
        html = fig.to_html(_dynamic_resample=True)
        assert "original: {x: trace.x.slice(), y: trace.y.slice()}" in html
        assert ".autorange" in html

    def test_to_html_dynamic_resample_js_embeds_pan_cache_settings(self):
        fig = Figure()
        fig.add_scatter(x=np.arange(20_000), y=np.sin(np.arange(20_000)), downsample_threshold=1_000)
        html = fig.to_html(_dynamic_resample=True)
        assert f"phPad = {float(DYNAMIC_RESAMPLE_PAD)!r}," in html
        assert f"phCacheSize = {DYNAMIC_RESAMPLE_CACHE_SIZE}," in html
        assert f"phZoomTol = {float(DYNAMIC_RESAMPLE_ZOOM_TOLERANCE)!r};" in html
        for placeholder in ("__DIV_ID__", "__POINTS__", "__PAD__", "__CACHE_SIZE__", "__ZOOM_TOLERANCE__"):
            assert placeholder not in html

    def test_to_html_dynamic_resample_flags_datetime_traces(self):
        fig = Figure()
        ts = pd.date_range("2026-01-01", periods=20_000, freq="s")
        fig.add_scatter(x=ts, y=np.arange(20_000.0), downsample_threshold=1_000)
        fig.add_scatter(x=np.arange(20_000), y=np.arange(20_000.0), downsample_threshold=1_000)
        html = fig.to_html(_dynamic_resample=True)
        assert html.count('"_phDatetime": true') == 1
        assert "_phDatetime" not in fig.to_dict()["data"][0]

    def test_padded_window_fits_the_endpoint_point_cap(self):
        assert DYNAMIC_RESAMPLE_POINTS * (1 + 2 * DYNAMIC_RESAMPLE_PAD) <= MAX_RESAMPLE_POINTS


class TestShow:
    def _stub_server(self, monkeypatch, url="http://127.0.0.1:9999/"):
        monkeypatch.setattr("webbrowser.open", lambda u: True)
        monkeypatch.setattr(
            "plothero.graph_objects._serve_figure_locally",
            lambda figure: (url, None),
        )

    def _stub_viewer(self, monkeypatch, url="http://127.0.0.1:8888/"):
        from plothero import _viewer

        launched = []
        monkeypatch.setattr("webbrowser.open", lambda u: True)

        def fake_launch(figure):
            launched.append(figure)
            return _viewer.ViewerHandle(url, None)
        monkeypatch.setattr(_viewer, "launch", fake_launch)
        return launched

    def _forbid(self, monkeypatch, target):
        def fail(*args, **kwargs):
            raise AssertionError(f"{target} should not be called")
        monkeypatch.setattr(target, fail)

    def test_show_is_detached_by_default(self, monkeypatch):
        opened = {}
        launched = self._stub_viewer(monkeypatch, url="http://127.0.0.1:8888/")
        self._forbid(monkeypatch, "plothero.graph_objects._serve_figure_locally")
        monkeypatch.setattr("webbrowser.open", lambda url: opened.setdefault("url", url))
        fig = Figure()
        fig.add_scatter(y=[1, 2])
        assert fig.show() is fig
        assert launched == [fig]
        assert opened["url"] == "http://127.0.0.1:8888/"

    def test_detached_show_prints_hint_only_when_a_trace_was_downsampled(self, monkeypatch, capsys):
        self._stub_viewer(monkeypatch)

        small = Figure()
        small.add_scatter(y=[1, 2])
        small.show()
        assert "plothero: serving" not in capsys.readouterr().out

        big = Figure()
        big.add_scatter(x=np.arange(20_000), y=np.sin(np.arange(20_000)), downsample_threshold=1_000)
        big.show()
        out = capsys.readouterr().out
        assert "plothero: serving" in out
        assert "background viewer process" in out
        assert "Ctrl+C" not in out

    def test_show_detached_false_serves_in_process(self, monkeypatch):
        opened = {}
        self._stub_server(monkeypatch, url="http://127.0.0.1:9999/")
        self._forbid(monkeypatch, "plothero._viewer.launch")
        monkeypatch.setattr("webbrowser.open", lambda url: opened.setdefault("url", url))
        fig = Figure()
        fig.add_scatter(y=[1, 2])
        assert fig.show(detached=False) is fig
        assert opened["url"] == "http://127.0.0.1:9999/"

    def test_show_detached_is_keyword_only(self):
        with pytest.raises(TypeError):
            Figure().show(False)

    def test_in_process_show_prints_hint_only_when_a_trace_was_downsampled(self, monkeypatch, capsys):
        self._stub_server(monkeypatch)

        small = Figure()
        small.add_scatter(y=[1, 2])
        small.show(detached=False)
        assert "plothero: serving" not in capsys.readouterr().out

        big = Figure()
        big.add_scatter(x=np.arange(20_000), y=np.sin(np.arange(20_000)), downsample_threshold=1_000)
        big.show(detached=False)
        out = capsys.readouterr().out
        assert "plothero: serving" in out
        assert "Ctrl+C" in out

    @pytest.mark.parametrize("error", [OSError("no python"), RuntimeError("no URL")])
    def test_falls_back_to_in_process_when_viewer_cannot_start(self, monkeypatch, error):
        from plothero import _viewer

        opened = {}
        self._stub_server(monkeypatch, url="http://127.0.0.1:9999/")
        monkeypatch.setattr("webbrowser.open", lambda url: opened.setdefault("url", url))

        def broken_launch(figure):
            raise error
        monkeypatch.setattr(_viewer, "launch", broken_launch)

        fig = Figure()
        fig.add_scatter(y=[1, 2])
        with pytest.warns(RuntimeWarning, match="detached viewer"):
            assert fig.show() is fig
        assert opened["url"] == "http://127.0.0.1:9999/"


class TestServeFigureLocally:
    def test_serves_page_and_resamples_zoomed_range(self):
        import json
        import urllib.request

        from plothero.graph_objects import _serve_figure_locally

        n = 500_000
        x = np.arange(n, dtype=np.float64)
        y = np.sin(x / 1000.0)
        fig = Figure()
        fig.add_trace(Scatter(x=x, y=y, downsample_threshold=1_000, downsample_method=DownsampleMethod.MINMAX))

        url, server = _serve_figure_locally(fig)
        try:
            with urllib.request.urlopen(url, timeout=5) as resp:
                html = resp.read().decode()
            assert "_phDownsample" in html
            assert "plotly_relayout" in html
            assert "phRefresh" in html
            assert "autorange" in html

            with urllib.request.urlopen(f"{url}downsample?trace=0&x0=100000&x1=100100&n=200", timeout=5) as resp:
                data = json.loads(resp.read())
            assert len(data["x"]) >= 90  # ~100 real samples in that 100-unit window
        finally:
            server.shutdown()

    def test_downsample_endpoint_accepts_datetime_bounds_with_different_precision(self):
        import json
        import urllib.parse
        import urllib.request

        from plothero.graph_objects import _serve_figure_locally

        ts = pd.date_range("2026-01-01", periods=100_000, freq="s")
        fig = Figure()
        fig.add_trace(Scatter(x=ts, y=np.arange(len(ts), dtype=np.float64), downsample_threshold=1_000))

        x0, x1 = "2026-01-01 00:05:00", "2026-01-01 00:10:00.5"
        query = urllib.parse.urlencode({"trace": 0, "x0": x0, "x1": x1, "n": 1_000})
        url, server = _serve_figure_locally(fig)
        try:
            with urllib.request.urlopen(f"{url}downsample?{query}", timeout=5) as resp:
                status = resp.status
                data = json.loads(resp.read())
        finally:
            server.shutdown()

        assert status == 200
        x_out = pd.to_datetime(data["x"])
        step = pd.Timedelta("1s")  # one extra sample past each edge
        assert ((x_out >= pd.Timestamp(x0) - step) & (x_out <= pd.Timestamp(x1) + step)).all()
        assert len(x_out) >= 300  # ~300 real samples in that 5-minute window

    def test_downsample_endpoint_rejects_unparseable_datetime_bound(self):
        import urllib.error
        import urllib.parse
        import urllib.request

        from plothero.graph_objects import _serve_figure_locally

        ts = pd.date_range("2026-01-01", periods=1_000, freq="s")
        fig = Figure()
        fig.add_trace(Scatter(x=ts, y=np.arange(len(ts), dtype=np.float64)))

        query = urllib.parse.urlencode({"trace": 0, "x0": "not-a-date", "x1": "2026-01-01 00:10:00", "n": 100})
        url, server = _serve_figure_locally(fig)
        try:
            with pytest.raises(urllib.error.HTTPError) as exc_info:
                urllib.request.urlopen(f"{url}downsample?{query}", timeout=5)
            assert exc_info.value.code == 400
        finally:
            server.shutdown()

    @pytest.mark.parametrize(
        ("x0", "x1", "first", "last"),
        [
            ("1600-01-01", "9999-01-01", "2026-01-01T00:00:00", "2026-01-01T23:59:59"),
            ("2026-01-01 00:10", "9999-01-01", "2026-01-01T00:09:59", "2026-01-01T23:59:59"),
            ("1600-01-01", "2026-01-01 00:10", "2026-01-01T00:00:00", "2026-01-01T00:10:01"),
        ],
    )
    def test_downsample_endpoint_handles_bounds_outside_ns_range(self, x0, x1, first, last):
        # A far zoom-out reports bounds outside the datetime64[ns] range. All
        # data lies inside it, so such a bound includes everything on its side.
        import json
        import urllib.parse
        import urllib.request

        from plothero.graph_objects import _serve_figure_locally

        ts = pd.date_range("2026-01-01", periods=86_400, freq="s")
        fig = Figure()
        fig.add_trace(Scatter(x=ts, y=np.arange(len(ts), dtype=np.float64), downsample_threshold=1_000))

        query = urllib.parse.urlencode({"trace": 0, "x0": x0, "x1": x1, "n": 1_000})
        url, server = _serve_figure_locally(fig)
        try:
            with urllib.request.urlopen(f"{url}downsample?{query}", timeout=5) as resp:
                status = resp.status
                data = json.loads(resp.read())
        finally:
            server.shutdown()

        assert status == 200
        assert data["x"][0].startswith(first)
        assert data["x"][-1].startswith(last)

    def test_downsample_endpoint_answers_400_on_overflow(self):
        # An OverflowError used to escape the handler, so the server dropped
        # the connection without any response.
        import urllib.error
        import urllib.request

        from plothero.graph_objects import _make_request_handler, _start_server

        class OverflowingTrace:
            def resample_range(self, x0_raw, x1_raw, n):
                raise OverflowError("range bound out of range")

        url, server = _start_server(_make_request_handler(b"", [OverflowingTrace()]), daemon=True)
        try:
            with pytest.raises(urllib.error.HTTPError) as exc_info:
                urllib.request.urlopen(f"{url}downsample?trace=0&x0=0&x1=1&n=10", timeout=5)
            assert exc_info.value.code == 400
        finally:
            server.shutdown()
            server.server_close()

    def test_downsample_endpoint_rejects_bad_trace_index(self):
        import urllib.error
        import urllib.request

        from plothero.graph_objects import _serve_figure_locally

        fig = Figure()
        fig.add_scatter(y=[1, 2, 3])
        url, server = _serve_figure_locally(fig)
        try:
            with pytest.raises(urllib.error.HTTPError) as exc_info:
                urllib.request.urlopen(f"{url}downsample?trace=99&x0=0&x1=1&n=10", timeout=5)
            assert exc_info.value.code == 400
        finally:
            server.shutdown()

    @pytest.mark.parametrize(("requested", "expected"), [(60_000, 60_000), (10**7, MAX_RESAMPLE_POINTS)])
    def test_downsample_endpoint_serves_padded_window_up_to_the_cap(self, requested, expected):
        # A padded pan window asks for DYNAMIC_RESAMPLE_POINTS * (1 + 2 * PAD)
        # points, above the old 50 000 cap; larger requests are clamped.
        import urllib.request

        from plothero.graph_objects import _make_request_handler, _start_server

        trace = Scatter(x=np.arange(500_000.0), y=np.random.default_rng(0).normal(size=500_000),
                        downsample_method=DownsampleMethod.LTTB)
        url, server = _start_server(_make_request_handler(b"", [trace]), daemon=True)
        try:
            with urllib.request.urlopen(f"{url}downsample?trace=0&x0=0&x1=499999&n={requested}", timeout=10) as resp:
                data = json.loads(resp.read())
        finally:
            server.shutdown()
        assert len(data["x"]) == expected

    def test_server_thread_is_not_a_daemon(self):
        # A daemon thread here would let the process exit (and silently
        # kill the server) while a plain script still has statements left
        # to run after show() -- see Figure.show()'s docstring.
        import threading

        from plothero.graph_objects import _serve_figure_locally

        fig = Figure()
        fig.add_scatter(y=[1, 2, 3])
        before = set(threading.enumerate())
        _url, server = _serve_figure_locally(fig)
        try:
            new_threads = set(threading.enumerate()) - before
            assert new_threads
            assert all(not t.daemon for t in new_threads)
        finally:
            server.shutdown()

    def test_downsample_endpoint_rejects_non_scatter_trace(self):
        import urllib.error
        import urllib.request

        from plothero.graph_objects import _serve_figure_locally

        fig = Figure()
        fig.add_bar(x=["a", "b"], y=[1, 2])
        url, server = _serve_figure_locally(fig)
        try:
            with pytest.raises(urllib.error.HTTPError) as exc_info:
                urllib.request.urlopen(f"{url}downsample?trace=0&x0=0&x1=1&n=10", timeout=5)
            assert exc_info.value.code == 400
        finally:
            server.shutdown()

    def test_in_process_page_has_no_heartbeat(self):
        import urllib.request

        from plothero.graph_objects import _serve_figure_locally

        fig = Figure()
        fig.add_scatter(y=[1, 2, 3])
        url, server = _serve_figure_locally(fig)
        try:
            with urllib.request.urlopen(url, timeout=5) as resp:
                assert "/heartbeat" not in resp.read().decode()
        finally:
            server.shutdown()


class TestHeartbeatHtml:
    def test_heartbeat_script_only_when_requested(self):
        fig = Figure()
        fig.add_scatter(y=[1, 2, 3])
        assert "/heartbeat" not in fig.to_html()
        html = fig.to_html(_heartbeat_ms=1500)
        assert "/heartbeat?page=" in html
        assert "setInterval(beat, 1500)" in html
        assert "sendBeacon('/closed?page='" in html
        assert "pagehide" in html

    def test_heartbeat_script_loads_before_plotlyjs(self):
        fig = Figure()
        fig.add_scatter(y=[1, 2, 3])
        html = fig.to_html(_heartbeat_ms=1500)
        assert html.index("/heartbeat") < html.index("cdn.plot.ly")


class TestToPlotlyJson:
    def test_numpy_scalar_becomes_python_scalar(self):
        out = to_plotly_json({"a": np.float64(1.5), "b": np.int64(3)})
        assert out == {"a": 1.5, "b": 3}
        assert type(out["a"]) is float
        assert type(out["b"]) is int

    def test_enum_becomes_its_value(self):
        assert to_plotly_json([DownsampleMethod.M4]) == ["m4"]

    def test_object_with_to_plotly_json_is_converted(self):
        class Custom:
            def to_plotly_json(self):
                return {"type": "custom"}

        assert to_plotly_json({"k": Custom()}) == {"k": {"type": "custom"}}

    def test_plain_values_pass_through(self):
        assert to_plotly_json("text") == "text"
        assert to_plotly_json(None) is None


class TestToNumericObjects:
    def test_object_array_of_date_strings_is_datetime(self):
        arr = np.array(["2024-01-01", "2024-01-02"], dtype=object)
        out, is_dt = to_numeric(arr)
        assert is_dt
        np.testing.assert_allclose(np.diff(out), [86400.0])
        assert out[0] == pd.Timestamp("2024-01-01").timestamp()

    @pytest.mark.filterwarnings("ignore:Could not infer format")
    def test_object_array_of_non_dates_is_rejected(self):
        arr = np.array(["abc", "def"], dtype=object)
        with pytest.raises(ValueError, match=re.escape("could not convert string to float: 'abc'")):
            to_numeric(arr)


class TestDatetimeBounds:
    def test_nat_has_no_ns_value(self):
        assert _datetime64_to_ns(np.datetime64("NaT", "ns")) is None

    def test_calendar_units_are_converted_exactly(self):
        assert _datetime64_to_ns(np.datetime64("1970-02", "M")) == 31 * 86400 * 10**9
        assert _datetime64_to_ns(np.datetime64("1970", "Y")) == 0

    def test_numpy_path_without_pandas_matches_pandas(self, monkeypatch):
        raw = "2024-03-05T06:07:08"  # not the zero-padded Plotly format
        expected = _datetime_bound_to_seconds(raw)
        monkeypatch.setitem(sys.modules, "pandas", None)
        assert _datetime_bound_to_seconds(raw) == expected

    def test_numpy_path_keeps_subsecond_digits(self, monkeypatch):
        monkeypatch.setitem(sys.modules, "pandas", None)
        got = _datetime_bound_to_seconds("2024-03-05T06:07:08.123456789")
        assert got == pytest.approx(pd.Timestamp("2024-03-05T06:07:08.123456789").timestamp(), abs=1e-6)

    def test_numpy_path_far_out_year_is_outside_ns_range(self, monkeypatch):
        monkeypatch.setitem(sys.modules, "pandas", None)
        far = _datetime_bound_to_seconds("9999-01-01")
        assert far > pd.Timestamp.max.timestamp()

    def test_pandas_overflow_falls_back_to_numpy(self, monkeypatch):
        def boom(*args, **kwargs):
            raise OverflowError("out of range")

        monkeypatch.setattr(pd, "to_datetime", boom)
        got = _datetime_bound_to_seconds("2024-03-05T06:07:08")
        assert got == pytest.approx(float(np.datetime64("2024-03-05T06:07:08", "s").astype(np.int64)))


class TestReprs:
    def test_trace_reprs(self):
        assert repr(Scatter(y=[1, 2, 3], name="s")) == "Scatter(name='s', mode='lines+markers', n=3)"
        assert repr(Bar(y=[1], name="b")) == "Bar(name='b', orientation=None)"
        assert repr(Heatmap(z=[[1]], name="h")) == "Heatmap(name='h')"

    def test_figure_repr_counts_traces_and_shows_title(self):
        fig = Figure(layout={"title": "T"})
        fig.add_trace(Scatter(y=[1, 2]))
        assert repr(fig) == "Figure(traces=1, title={'text': 'T'})"


class TestFigureConversions:
    def test_figure_to_plotly_json_equals_to_dict(self):
        fig = Figure([Scatter(y=[1, 2, 3])], layout={"title": "T"})
        assert fig.to_plotly_json() == fig.to_dict()

    def test_layout_object_is_copied_and_extended_with_kwargs(self):
        layout = Layout(title="T")
        fig = Figure(layout=layout, xaxis_title="x")
        layout.update(title="changed")
        spec = fig.to_dict()["layout"]
        assert spec["title"] == {"text": "T"}
        assert spec["xaxis"]["title"] == "x"

    def test_layout_object_without_kwargs(self):
        fig = Figure(layout=Layout(title="T"))
        assert fig.to_dict()["layout"]["title"] == {"text": "T"}

    def test_repr_html_is_a_cdn_fragment(self):
        html = Figure([Scatter(y=[1, 2])])._repr_html_()
        assert "cdn.plot.ly" in html
        assert "<html" not in html

    def test_to_plotly_figure_returns_real_plotly_figure(self):
        go = pytest.importorskip("plotly.graph_objects")
        real = Figure([Scatter(y=[1, 2, 3], name="s")]).to_plotly_figure()
        assert isinstance(real, go.Figure)
        assert list(real.data[0].y) == [1, 2, 3]

    def test_to_plotly_figure_without_plotly_raises_helpful_error(self, monkeypatch):
        monkeypatch.setitem(sys.modules, "plotly", None)
        monkeypatch.setitem(sys.modules, "plotly.graph_objects", None)
        with pytest.raises(ImportError, match="pip install plotly"):
            Figure([Scatter(y=[1])]).to_plotly_figure()


class TestInlinePlotlyJs:
    def test_inline_embeds_bundle_when_available(self, tmp_path, monkeypatch):
        import plotly
        pkg = tmp_path / "plotly"
        (pkg / "package_data").mkdir(parents=True)
        (pkg / "package_data" / "plotly.min.js").write_text("window.FAKE_PLOTLY=1;", encoding="utf-8")
        monkeypatch.setattr(plotly, "__file__", str(pkg / "__init__.py"))
        html = Figure([Scatter(y=[1, 2])]).to_html(include_plotlyjs="inline")
        assert "<script>window.FAKE_PLOTLY=1;</script>" in html
        assert "cdn.plot.ly" not in html

    def test_inline_falls_back_to_cdn_without_bundle(self, tmp_path, monkeypatch):
        import plotly
        monkeypatch.setattr(plotly, "__file__", str(tmp_path / "__init__.py"))
        html = Figure([Scatter(y=[1, 2])]).to_html(include_plotlyjs="inline")
        assert 'src="https://cdn.plot.ly' in html

    def test_inline_falls_back_to_cdn_without_plotly(self, monkeypatch):
        monkeypatch.setitem(sys.modules, "plotly", None)
        html = Figure([Scatter(y=[1, 2])]).to_html(include_plotlyjs="inline")
        assert 'src="https://cdn.plot.ly' in html


class TestRequestHandlerPost:
    @pytest.fixture
    def served(self):
        import threading
        from http.server import ThreadingHTTPServer

        class Tracker:
            def __init__(self):
                self.calls = []

            def activity(self):
                self.calls.append(("activity",))

            def closed(self, page_id):
                self.calls.append(("closed", page_id))

        tracker = Tracker()
        handler = graph_objects._make_request_handler(b"<html></html>", [], tracker)
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        yield server, tracker
        server.shutdown()
        server.server_close()

    @staticmethod
    def _post(server, path):
        import urllib.error
        import urllib.request
        url = f"http://127.0.0.1:{server.server_address[1]}{path}"
        req = urllib.request.Request(url, data=b"", method="POST")
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status
        except urllib.error.HTTPError as exc:
            return exc.code

    def test_post_closed_notifies_tracker(self, served):
        server, tracker = served
        assert self._post(server, "/closed?page=abc") == 204
        assert ("activity",) in tracker.calls
        assert any(c[0] == "closed" for c in tracker.calls)

    def test_post_to_unknown_path_is_404(self, served):
        server, _ = served
        assert self._post(server, "/nope") == 404
