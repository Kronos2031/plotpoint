import copy

import pytest

from plotpoint import calibration as cal
from plotpoint import export, model
from plotpoint.history import MAX_HISTORY, History
from conftest import SyntheticGraph


def calibrated_doc(graph=None):
    doc = model.new_document()
    (graph or SyntheticGraph(x_range=(300.0, 650.0), y_range=(0.0, 2.0))).calibrate(doc)
    return doc


# ----------------------------------------------------------------- datasets
def test_new_document_has_default_dataset():
    doc = model.new_document()
    assert [d.name for d in doc.datasets] == ["Dataset 1"]
    assert (doc.datasets[0].color, doc.datasets[0].marker) == ("#3574C4", "circle")


def test_design_styles_for_first_three():
    doc = model.new_document()
    model.add_dataset(doc)
    model.add_dataset(doc)
    assert [(d.color, d.marker) for d in doc.datasets] == [
        ("#3574C4", "circle"), ("#C0392B", "square"), ("#27AE60", "diamond")]


def test_ids_stable_and_never_reused():
    doc = model.new_document()
    b = model.add_dataset(doc)
    c = model.add_dataset(doc)
    model.delete_dataset(doc, b.id)
    d = model.add_dataset(doc)
    assert d.id > c.id
    assert c.color == "#27AE60"  # unaffected by deleting b
    assert d.color == "#C0392B"  # first free colour reused


def test_unique_style_pairs_up_to_36():
    doc = model.new_document()
    for _ in range(35):
        model.add_dataset(doc)
    pairs = {(d.color, d.marker) for d in doc.datasets}
    assert len(pairs) == 36


def test_name_validation():
    doc = model.new_document()
    with pytest.raises(model.ModelError):
        model.add_dataset(doc, "  dataset 1 ")
    with pytest.raises(model.ModelError):
        model.rename_dataset(doc, doc.datasets[0].id, "   ")
    model.rename_dataset(doc, doc.datasets[0].id, "  Sample   A ")
    assert doc.datasets[0].name == "Sample A"
    model.rename_dataset(doc, doc.datasets[0].id, "sample a")  # renaming itself is allowed
    assert doc.datasets[0].name == "sample a"


def test_switching_dataset_never_touches_others():
    doc = calibrated_doc()
    a = doc.datasets[0]
    b = model.add_dataset(doc, "B")
    model.add_point(doc, a.id, 200, 300)
    before = copy.deepcopy(a)
    model.add_point(doc, b.id, 400, 300)
    assert a == before and len(b.points) == 1


# ----------------------------------------------------------------- points & calibration
def test_add_point_requires_calibration():
    doc = model.new_document()
    with pytest.raises(model.ModelError):
        model.add_point(doc, doc.datasets[0].id, 1, 1)


def test_add_point_stores_pixel_and_data():
    g = SyntheticGraph(x_range=(300.0, 650.0), y_range=(0.0, 2.0))
    doc = calibrated_doc(g)
    px, py = g.to_pixel(400.0, 1.0)
    pt = model.add_point(doc, doc.datasets[0].id, px, py)
    assert (pt.px, pt.py) == (px, py)
    assert pt.x == pytest.approx(400.0) and pt.y == pytest.approx(1.0)


def test_scale_change_recomputes_and_invalidates():
    g = SyntheticGraph(x_range=(1.0, 100.0), y_range=(0.0, 2.0))
    doc = calibrated_doc(g)
    pt = model.add_point(doc, doc.datasets[0].id, *g.to_pixel(10.0, 1.0))
    model.set_scale(doc, "y", cal.LOG)  # y reference 0 is invalid on a log axis
    assert pt.x is None and pt.y is None and (pt.px, pt.py) == g.to_pixel(10.0, 1.0)
    model.set_scale(doc, "y", cal.LINEAR)
    assert pt.y == pytest.approx(1.0)


def test_recalibration_moves_data_not_pixels():
    g = SyntheticGraph(x_range=(0.0, 10.0), y_range=(0.0, 10.0))
    doc = calibrated_doc(g)
    pt = model.add_point(doc, doc.datasets[0].id, *g.to_pixel(5.0, 5.0))
    model.set_reference_text(doc, 1, "x", "20")
    assert pt.x == pytest.approx(10.0) and pt.y == pytest.approx(5.0)


def test_set_point_data_moves_pixel_and_keeps_typed_values():
    g = SyntheticGraph(x_range=(300.0, 650.0), y_range=(0.0, 2.0), angle_deg=5)
    doc = calibrated_doc(g)
    ds = doc.datasets[0]
    pt = model.add_point(doc, ds.id, 100, 100)
    model.set_point_data(doc, ds.id, pt.id, 400.0, 1.0, g.size)
    assert (pt.x, pt.y) == (400.0, 1.0)
    ex, ey = g.to_pixel(400.0, 1.0)
    assert pt.px == pytest.approx(ex, abs=1e-7) and pt.py == pytest.approx(ey, abs=1e-7)


def test_set_point_data_rejections():
    g = SyntheticGraph(cal.LINEAR, cal.LOG, x_range=(0.0, 10.0), y_range=(1.0, 100.0))
    doc = calibrated_doc(g)
    ds = doc.datasets[0]
    pt = model.add_point(doc, ds.id, *g.to_pixel(5.0, 10.0))
    for x, y in [(5.0, 0.0), (5.0, -1.0), (1e9, 10.0), (float("nan"), 10.0)]:
        with pytest.raises(model.ModelError):
            model.set_point_data(doc, ds.id, pt.id, x, y, g.size)
    assert pt.x == pytest.approx(5.0)


def test_nearest_point_respects_visibility_and_tolerance():
    doc = calibrated_doc()
    a = doc.datasets[0]
    b = model.add_dataset(doc, "B")
    pa = model.add_point(doc, a.id, 100, 100)
    pb = model.add_point(doc, b.id, 104, 100)
    assert model.nearest_point(doc, 103, 100, 8)[1].id == pb.id
    model.set_dataset_visible(doc, b.id, False)
    assert model.nearest_point(doc, 103, 100, 8)[1].id == pa.id
    assert model.nearest_point(doc, 200, 200, 8) is None


def test_delete_points():
    doc = calibrated_doc()
    ds = doc.datasets[0]
    p1 = model.add_point(doc, ds.id, 100, 100)
    model.add_point(doc, ds.id, 200, 100)
    assert model.delete_points(doc, ds.id, [p1.id]) == 1
    assert [p.px for p in ds.points] == [200]


# ----------------------------------------------------------------- history
def apply(history, doc, fn):
    work = copy.deepcopy(doc)
    fn(work)
    history.push(doc)
    return work


def test_undo_redo_cycle():
    h = History()
    doc = calibrated_doc()
    ds_id = doc.datasets[0].id
    doc = apply(h, doc, lambda d: model.add_point(d, ds_id, 100, 100))
    doc = apply(h, doc, lambda d: model.add_point(d, ds_id, 200, 100))
    assert model.total_points(doc) == 2
    doc = h.undo(doc)
    assert model.total_points(doc) == 1 and h.can_redo
    doc = h.redo(doc)
    assert model.total_points(doc) == 2 and not h.can_redo


def test_new_action_clears_redo():
    h = History()
    doc = calibrated_doc()
    ds_id = doc.datasets[0].id
    doc = apply(h, doc, lambda d: model.add_point(d, ds_id, 100, 100))
    doc = h.undo(doc)
    doc = apply(h, doc, lambda d: model.add_point(d, ds_id, 300, 100))
    assert not h.can_redo


def test_undo_dataset_delete_restores_points_and_id():
    h = History()
    doc = calibrated_doc()
    b = model.add_dataset(doc, "B")
    model.add_point(doc, b.id, 100, 100)
    doc = apply(h, doc, lambda d: model.delete_dataset(d, b.id))
    doc = h.undo(doc)
    restored = model.get_dataset(doc, b.id)
    assert restored.name == "B" and len(restored.points) == 1


def test_undo_reference_placement():
    h = History()
    doc = model.new_document()
    doc = apply(h, doc, lambda d: model.place_reference(d, 0, 10, 10))
    doc = h.undo(doc)
    assert not doc.refs[0].placed


def test_history_cap():
    h = History()
    doc = calibrated_doc()
    for _ in range(MAX_HISTORY + 20):
        doc = apply(h, doc, lambda d: None)
    assert len(h.undo_stack) == MAX_HISTORY


# ----------------------------------------------------------------- CSV
def doc_with_points(datasets, x_label="X", y_label="Y"):
    """datasets: list of (name, [(x, y), ...]). Coordinates set directly (calibration not needed)."""
    doc = model.Document(x_label=x_label, y_label=y_label)
    for name, pts in datasets:
        ds = model.add_dataset(doc, name)
        for x, y in pts:
            ds.points.append(model.Point(id=doc.next_point_id, px=0, py=0, x=x, y=y))
            doc.next_point_id += 1
    return doc


def test_csv_golden_two_datasets_unequal_lengths():
    doc = doc_with_points(
        [("Sample A", [(325.0, 0.233), (350.0, 0.4), (375.0, 0.6)]),
         ("Sample B", [(350.0, 0.154), (400.0, 0.36)])],
        "Wavelength (nm)", "Absorbance (AU)")
    expected = (
        "Sample A,,Sample B,\r\n"
        "Wavelength (nm),Absorbance (AU),Wavelength (nm),Absorbance (AU)\r\n"
        "325,0.233,350,0.154\r\n"
        "350,0.4,400,0.36\r\n"
        "375,0.6,,\r\n"
    )
    assert export.build_csv(doc) == expected


def test_csv_single_dataset():
    doc = doc_with_points([("Run", [(1.0, 2.0)])])
    assert export.build_csv(doc) == "Run,\r\nX,Y\r\n1,2\r\n"


def test_csv_every_row_has_2n_cells_and_order_preserved():
    import csv
    import io
    names = [f"D{i}" for i in range(6)]
    doc = doc_with_points([(n, [(float(i), float(j)) for j in range(i + 1)]) for i, n in enumerate(names)])
    rows = list(csv.reader(io.StringIO(export.build_csv(doc))))
    assert all(len(r) == 12 for r in rows)
    assert rows[0][0::2] == names and set(rows[0][1::2]) == {""}
    assert len(rows) == 2 + 6


def test_csv_quoting_and_unicode():
    import csv
    import io
    doc = doc_with_points([('Run "A", 2', [(1.0, 2.0)])], "Length (µm)", "Temp, °C")
    text = export.build_csv(doc)
    rows = list(csv.reader(io.StringIO(text)))
    assert rows[0] == ['Run "A", 2', ""] and rows[1] == ["Length (µm)", "Temp, °C"]


def test_csv_precision_roundtrip():
    import csv
    import io
    values = [0.1 + 0.2, 1e-7, 123456789.123, -0.0004171, 2.5e300]
    doc = doc_with_points([("P", [(v, v) for v in values])])
    rows = list(csv.reader(io.StringIO(export.build_csv(doc))))[2:]
    assert [float(r[0]) for r in rows] == values


def test_csv_significant_figures_option():
    doc = doc_with_points([("P", [(325.00381, 0.000417123)])])
    assert export.build_csv(doc, significant=4).splitlines()[2] == "325,0.0004171"


def test_csv_excludes_empty_datasets_and_ids():
    doc = doc_with_points([("Empty", []), ("Full", [(1.0, 2.0)])])
    assert export.build_csv(doc).splitlines()[0] == "Full,"


def test_csv_preconditions():
    with pytest.raises(export.ExportError):
        export.build_csv(doc_with_points([("A", [])]))
    with pytest.raises(export.ExportError):
        export.build_csv(doc_with_points([("A", [(1.0, 2.0)])], x_label=" "))
    doc = doc_with_points([("A", [(1.0, 2.0)])])
    doc.datasets[0].points[0].x = None
    with pytest.raises(export.ExportError):
        export.build_csv(doc)


def test_negative_zero_normalised():
    assert export.format_number(-0.0) == "0"


def test_file_name():
    assert export.file_name("spectrum analysis.png") == "spectrum_analysis_plotpoint.csv"
    assert export.file_name(None) == "plot_plotpoint.csv"


@pytest.mark.parametrize("value, text", [
    (2.0, "2"), (0.0, "0"), (-3.0, "-3"), (1e16, "1e+16"), (2.5, "2.5"), (0.1 + 0.2, "0.30000000000000004"),
    (-0.0004171, "-0.0004171"), (123456789012.0, "123456789012"),
])
def test_number_format_lossless_and_handout_style(value, text):
    assert export.format_number(value) == text
    assert float(text) == value
