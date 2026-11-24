import re

import pytest

import plothero.graph_objects as go
from plothero.subplots import make_subplots

NO_GRID = re.escape("row/col were given but this figure was not created with make_subplots()")


class TestMakeSubplots:
    def test_rejects_non_positive_grid(self):
        with pytest.raises(ValueError, match=re.escape("rows and cols must both be >= 1")):
            make_subplots(rows=0, cols=1)
        with pytest.raises(ValueError, match=re.escape("rows and cols must both be >= 1")):
            make_subplots(rows=1, cols=0)

    def test_single_cell_spans_full_domain(self):
        fig = make_subplots(rows=1, cols=1)
        d = fig.layout.to_dict()
        assert d["xaxis"]["domain"] == [0.0, 1.0]
        assert d["yaxis"]["domain"] == [0.0, 1.0]

    def test_creates_numbered_axes_for_each_cell(self):
        fig = make_subplots(rows=2, cols=2)
        d = fig.layout.to_dict()
        for key in ("xaxis", "yaxis", "xaxis2", "yaxis2", "xaxis3", "yaxis3", "xaxis4", "yaxis4"):
            assert key in d

    def test_row_1_is_top_row(self):
        fig = make_subplots(rows=2, cols=1)
        d = fig.layout.to_dict()
        row1_y0, row1_y1 = d["yaxis"]["domain"]
        _, row2_y1 = d["yaxis2"]["domain"]
        assert row1_y1 == 1.0
        assert row1_y0 > row2_y1  # row 1 sits above row 2

    def test_columns_left_to_right(self):
        fig = make_subplots(rows=1, cols=2)
        d = fig.layout.to_dict()
        col1_x0, col1_x1 = d["xaxis"]["domain"]
        col2_x0, col2_x1 = d["xaxis2"]["domain"]
        assert col1_x0 == 0.0
        assert col2_x1 == 1.0
        assert col1_x1 < col2_x0  # spacing gap between them

    def test_axes_are_cross_anchored(self):
        fig = make_subplots(rows=2, cols=2)
        d = fig.layout.to_dict()
        assert d["xaxis3"]["anchor"] == "y3"
        assert d["yaxis3"]["anchor"] == "x3"

    def test_custom_column_widths_and_row_heights(self):
        fig = make_subplots(rows=1, cols=2, column_widths=[3, 1], horizontal_spacing=0)
        d = fig.layout.to_dict()
        col1_width = d["xaxis"]["domain"][1] - d["xaxis"]["domain"][0]
        col2_width = d["xaxis2"]["domain"][1] - d["xaxis2"]["domain"][0]
        assert col1_width == pytest.approx(3 * col2_width)

    def test_rejects_mismatched_column_widths_length(self):
        with pytest.raises(ValueError, match=re.escape("column_widths must have length 2, got 3")):
            make_subplots(rows=1, cols=2, column_widths=[1, 2, 3])

    def test_rejects_mismatched_row_heights_length(self):
        with pytest.raises(ValueError, match=re.escape("row_heights must have length 2, got 3")):
            make_subplots(rows=2, cols=1, row_heights=[1, 2, 3])

    def test_rejects_spacing_too_large(self):
        with pytest.raises(ValueError, match=re.escape("horizontal_spacing is too large for the number of columns")):
            make_subplots(rows=1, cols=3, horizontal_spacing=0.6)
        with pytest.raises(ValueError, match=re.escape("vertical_spacing is too large for the number of rows")):
            make_subplots(rows=3, cols=1, vertical_spacing=0.6)

    def test_rejects_non_positive_column_widths(self):
        with pytest.raises(ValueError, match=re.escape("column_widths must be all positive, got [3, -1]")):
            make_subplots(rows=1, cols=2, column_widths=[3, -1])
        with pytest.raises(ValueError, match=re.escape("column_widths must be all positive, got [1, 0]")):
            make_subplots(rows=1, cols=2, column_widths=[1, 0])

    def test_rejects_non_positive_row_heights(self):
        with pytest.raises(ValueError, match=re.escape("row_heights must be all positive, got [2, -1]")):
            make_subplots(rows=2, cols=1, row_heights=[2, -1])

    def test_subplot_titles_become_annotations(self):
        fig = make_subplots(rows=1, cols=2, subplot_titles=("Left", "Right"))
        annotations = fig.layout.to_dict()["annotations"]
        assert [a["text"] for a in annotations] == ["Left", "Right"]
        assert all(a["showarrow"] is False for a in annotations)

    def test_subplot_titles_skips_empty_cells(self):
        fig = make_subplots(rows=1, cols=2, subplot_titles=("Left", None))
        annotations = fig.layout.to_dict().get("annotations", [])
        assert [a["text"] for a in annotations] == ["Left"]

    def test_rejects_wrong_subplot_titles_length(self):
        with pytest.raises(ValueError, match=re.escape("subplot_titles must have length rows*cols=2, got 1")):
            make_subplots(rows=1, cols=2, subplot_titles=("Only one",))

    def test_no_annotations_key_when_no_titles(self):
        fig = make_subplots(rows=1, cols=2)
        assert "annotations" not in fig.layout.to_dict()

    def test_shared_xaxes_hides_labels_and_matches_bottom_row(self):
        fig = make_subplots(rows=2, cols=1, shared_xaxes=True)
        d = fig.layout.to_dict()
        assert d["xaxis"]["matches"] == "x2"
        assert d["xaxis"]["showticklabels"] is False
        assert "matches" not in d["xaxis2"]

    def test_shared_yaxes_hides_labels_and_matches_left_column(self):
        fig = make_subplots(rows=1, cols=2, shared_yaxes=True)
        d = fig.layout.to_dict()
        assert d["yaxis2"]["matches"] == "y"
        assert d["yaxis2"]["showticklabels"] is False
        assert "matches" not in d["yaxis"]

    def test_layout_kwargs_pass_through(self):
        fig = make_subplots(rows=1, cols=1, title="Grid")
        assert fig.layout.to_dict()["title"] == {"text": "Grid"}


class TestMakeSubplotsValidation:
    def test_rejects_negative_horizontal_spacing(self):
        with pytest.raises(ValueError, match="horizontal_spacing must be >= 0"):
            make_subplots(rows=1, cols=2, horizontal_spacing=-0.1)

    def test_rejects_negative_vertical_spacing(self):
        with pytest.raises(ValueError, match="vertical_spacing must be >= 0"):
            make_subplots(rows=2, cols=1, vertical_spacing=-0.1)


class TestMakeSubplotsAnnotations:
    def test_user_annotations_are_appended_after_subplot_titles(self):
        extra = {"text": "note", "x": 0.5, "y": 0.5}
        fig = make_subplots(rows=1, cols=2, subplot_titles=["A", "B"], annotations=[extra])
        texts = [a["text"] for a in fig.layout.to_dict()["annotations"]]
        assert texts == ["A", "B", "note"]

    def test_user_annotations_without_titles(self):
        extra = {"text": "note", "x": 0.5, "y": 0.5}
        fig = make_subplots(rows=1, cols=1, annotations=[extra])
        assert fig.layout.to_dict()["annotations"] == [extra]


class TestFigureSubplotIntegration:
    def test_add_trace_assigns_axis_refs(self):
        fig = make_subplots(rows=1, cols=2)
        fig.add_trace(go.Scatter(y=[1, 2]), row=1, col=1)
        fig.add_trace(go.Scatter(y=[3, 4]), row=1, col=2)
        d = fig.to_dict()
        assert d["data"][0]["xaxis"] == "x"
        assert d["data"][0]["yaxis"] == "y"
        assert d["data"][1]["xaxis"] == "x2"
        assert d["data"][1]["yaxis"] == "y2"

    def test_add_scatter_shortcut_accepts_row_col(self):
        fig = make_subplots(rows=1, cols=2)
        fig.add_scatter(y=[1, 2], row=1, col=2, name="right")
        assert fig.to_dict()["data"][0]["xaxis"] == "x2"

    def test_explicit_xaxis_kwarg_is_not_overridden(self):
        fig = make_subplots(rows=1, cols=2)
        fig.add_trace(go.Scatter(y=[1, 2], xaxis="x9"), row=1, col=2)
        assert fig.to_dict()["data"][0]["xaxis"] == "x9"

    def test_add_bar_and_heatmap_shortcuts_accept_row_col(self):
        fig = make_subplots(rows=1, cols=2)
        fig.add_bar(x=["a", "b"], y=[1, 2], row=1, col=1)
        fig.add_heatmap(z=[[1, 2], [3, 4]], row=1, col=2)
        d = fig.to_dict()
        assert (d["data"][0]["xaxis"], d["data"][0]["yaxis"]) == ("x", "y")
        assert (d["data"][1]["xaxis"], d["data"][1]["yaxis"]) == ("x2", "y2")

    def test_row_col_without_make_subplots_raises(self):
        fig = go.Figure()
        with pytest.raises(ValueError, match=NO_GRID):
            fig.add_trace(go.Scatter(y=[1]), row=1, col=1)

    def test_row_without_col_raises(self):
        fig = make_subplots(rows=1, cols=2)
        with pytest.raises(ValueError, match=re.escape("row and col must be given together")):
            fig.add_trace(go.Scatter(y=[1]), row=1)

    def test_out_of_range_row_col_raises(self):
        fig = make_subplots(rows=2, cols=2)
        with pytest.raises(ValueError, match=re.escape("(row=3, col=1) is out of range for a 2x2 subplot grid")):
            fig.add_trace(go.Scatter(y=[1]), row=3, col=1)

    def test_trace_without_row_col_is_unaffected(self):
        fig = make_subplots(rows=1, cols=2)
        fig.add_trace(go.Scatter(y=[1, 2]))
        assert "xaxis" not in fig.to_dict()["data"][0]

    def test_update_xaxes_targets_specific_panel(self):
        fig = make_subplots(rows=1, cols=2)
        fig.update_xaxes(title="Right panel", row=1, col=2)
        d = fig.layout.to_dict()
        assert d["xaxis2"]["title"] == "Right panel"
        assert "title" not in d["xaxis"]

    def test_update_yaxes_targets_specific_panel(self):
        fig = make_subplots(rows=2, cols=1)
        fig.update_yaxes(range=[0, 10], row=2, col=1)
        d = fig.layout.to_dict()
        assert d["yaxis2"]["range"] == [0, 10]
        assert "range" not in d["yaxis"]

    def test_update_xaxes_without_row_col_still_targets_plain_xaxis(self):
        fig = go.Figure()
        fig.update_xaxes(showgrid=False)
        assert fig.layout.to_dict()["xaxis"] == {"showgrid": False}

    def test_update_xaxes_without_row_col_broadcasts_to_every_panel(self):
        fig = make_subplots(rows=2, cols=2)
        fig.update_xaxes(showgrid=False)
        d = fig.layout.to_dict()
        for key in ("xaxis", "xaxis2", "xaxis3", "xaxis4"):
            assert d[key]["showgrid"] is False

    def test_update_yaxes_without_row_col_broadcasts_to_every_panel(self):
        fig = make_subplots(rows=2, cols=2)
        fig.update_yaxes(range=[0, 1])
        d = fig.layout.to_dict()
        for key in ("yaxis", "yaxis2", "yaxis3", "yaxis4"):
            assert d[key]["range"] == [0, 1]

    def test_broadcast_update_preserves_existing_per_axis_properties(self):
        fig = make_subplots(rows=1, cols=2)
        fig.update_xaxes(title="Only col 2", row=1, col=2)
        fig.update_xaxes(showgrid=False)
        d = fig.layout.to_dict()
        assert d["xaxis2"]["title"] == "Only col 2"
        assert d["xaxis2"]["showgrid"] is False
        assert d["xaxis"]["showgrid"] is False
        assert "title" not in d["xaxis"]

    def test_update_axes_row_without_col_raises(self):
        fig = make_subplots(rows=1, cols=2)
        with pytest.raises(ValueError, match=re.escape("row and col must be given together")):
            fig.update_xaxes(title="X", row=1)

    def test_update_axes_row_col_without_subplot_grid_raises(self):
        fig = go.Figure()
        with pytest.raises(ValueError, match=NO_GRID):
            fig.update_yaxes(title="Y", row=1, col=1)

    def test_full_grid_renders_to_html(self):
        fig = make_subplots(rows=2, cols=2, subplot_titles=("A", "B", "C", "D"))
        for row in (1, 2):
            for col in (1, 2):
                fig.add_scatter(y=[row, col], row=row, col=col)
        html = fig.to_html()
        assert "Plotly.newPlot" in html
