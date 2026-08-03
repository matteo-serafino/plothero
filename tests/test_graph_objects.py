import json

import numpy as np
import pandas as pd
import pytest

from plothero import DownsampleMethod
from plothero.graph_objects import Figure, Layout, Scatter, expand_underscore


class TestScatter:
    def test_requires_y(self):
        with pytest.raises(ValueError):
            Scatter(x=[1, 2, 3])

    def test_implicit_x_when_omitted(self):
        s = Scatter(y=[10, 20, 30])
        np.testing.assert_array_equal(s.x_numeric, [0.0, 1.0, 2.0])

    @pytest.mark.parametrize("n,expected_mode", [(5, "lines+markers"), (100, "lines")])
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
            fig.add_trace({"type": "bar", "x": [1], "y": [2]})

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
