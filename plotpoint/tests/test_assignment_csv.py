"""CSV format verification against the NE111 assignment handout example.

The handout example is stored verbatim in tests/fixtures/assignment_example.csv
(see tests/fixtures/README.md). If that file is removed these tests are SKIPPED, not passed.

Two levels of checking:
* structure  - names in the first cell of each pair with the second cell blank,
               shared axis labels in row 2, numeric values equal, padding of short datasets;
* exact text - PlotPoint's output is character-identical to the handout example
               (line endings normalised, because a PDF cannot show them).
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

import pytest

from plotpoint import export, model

FIXTURE = Path(__file__).parent / "fixtures" / "assignment_example.csv"


def _rows(text: str) -> list[list[str]]:
    return [row for row in csv.reader(io.StringIO(text)) if any(cell.strip() for cell in row)]


def _rebuild_document(rows: list[list[str]]) -> model.Document:
    """Recreate the handout's datasets inside PlotPoint's own data model."""
    names_row, labels_row, data_rows = rows[0], rows[1], rows[2:]
    width = len(names_row)
    assert width % 2 == 0, f"Row 1 has {width} cells; expected two per dataset."
    pairs = width // 2
    x_labels = {labels_row[2 * i].strip() for i in range(pairs)}
    y_labels = {labels_row[2 * i + 1].strip() for i in range(pairs)}
    assert len(x_labels) == 1 and len(y_labels) == 1, (
        "The handout uses different axis labels per dataset; PlotPoint's model has one X and one Y label "
        "per image. The model must change before this test can pass."
    )
    doc = model.Document(x_label=x_labels.pop(), y_label=y_labels.pop())
    for i in range(pairs):
        ds = model.add_dataset(doc, names_row[2 * i])
        for row in data_rows:
            row = row + [""] * (width - len(row))
            x_cell, y_cell = row[2 * i].strip(), row[2 * i + 1].strip()
            if not x_cell and not y_cell:
                continue
            ds.points.append(model.Point(id=doc.next_point_id, px=0.0, py=0.0,
                                         x=float(x_cell), y=float(y_cell)))
            doc.next_point_id += 1
    return doc


@pytest.fixture(scope="module")
def handout_text() -> str:
    if not FIXTURE.exists():
        pytest.skip("Handout example not provided yet: add tests/fixtures/assignment_example.csv")
    return FIXTURE.read_text(encoding="utf-8-sig")


def test_handout_header_layout(handout_text):
    rows = _rows(handout_text)
    names = rows[0]
    assert all(names[i].strip() for i in range(0, len(names), 2)), "Every pair must start with a dataset name."
    assert all(not names[i].strip() for i in range(1, len(names), 2)), (
        "The second cell of each pair in row 1 must be blank."
    )


def test_structure_and_values_match(handout_text):
    expected = _rows(handout_text)
    produced = _rows(export.build_csv(_rebuild_document(expected)))
    assert produced[0] == [c.strip() for c in expected[0]]
    assert produced[1] == [c.strip() for c in expected[1]]
    assert len(produced) == len(expected)
    for exp_row, got_row in zip(expected[2:], produced[2:]):
        exp_row = exp_row + [""] * (len(got_row) - len(exp_row))
        for exp_cell, got_cell in zip(exp_row, got_row):
            if exp_cell.strip():
                assert float(got_cell) == float(exp_cell)
            else:
                assert got_cell == ""


def test_matches_assignment_handout_example(handout_text):
    produced = export.build_csv(_rebuild_document(_rows(handout_text)))

    def normalise(text: str) -> str:
        return "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").strip("\n").split("\n"))

    assert normalise(produced) == normalise(handout_text)


# --------------------------------------------------------------------------- machinery self-tests
# These always run. They prove the comparison above can both pass and fail.
SPEC_EXAMPLE = """Sample A,,Sample B,
Wavelength (nm),Absorbance (AU),Wavelength (nm),Absorbance (AU)
325,0.233,350,0.154
350,0.4,400,0.36
375,0.6,,
"""


def test_machinery_accepts_correct_example():
    test_handout_header_layout(SPEC_EXAMPLE)
    test_structure_and_values_match(SPEC_EXAMPLE)
    test_matches_assignment_handout_example(SPEC_EXAMPLE)


def test_machinery_rejects_repeated_names():
    wrong = SPEC_EXAMPLE.replace("Sample A,,Sample B,", "Sample A,Sample A,Sample B,Sample B")
    with pytest.raises(AssertionError):
        test_handout_header_layout(wrong)


def test_machinery_detects_number_format_difference():
    fixed_decimals = SPEC_EXAMPLE.replace("325,0.233", "325.000,0.233")
    test_structure_and_values_match(fixed_decimals)  # same values -> structure passes
    with pytest.raises(AssertionError):
        test_matches_assignment_handout_example(fixed_decimals)  # but text differs


def test_machinery_detects_per_dataset_labels():
    per_dataset = SPEC_EXAMPLE.replace(
        "Wavelength (nm),Absorbance (AU),Wavelength (nm),Absorbance (AU)",
        "Time (s),Voltage (V),Time (s),Current (A)")
    with pytest.raises(AssertionError, match="different axis labels"):
        test_structure_and_values_match(per_dataset)


# --------------------------------------------------------------------------- negative cases on the real handout
# A faulty exporter would produce a *different* CSV for the handout's data. Each mutation below is
# such a plausible wrong output; the comparator must reject every one of them against the fixture.
def _normalise(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").strip("\n").split("\n"))


def assert_candidate_matches_handout(candidate: str, handout: str) -> None:
    """Structural then exact comparison of a candidate CSV against the handout example."""
    exp, got = _rows(handout), _rows(candidate)
    assert len(got) == len(exp), f"{len(got)} rows, expected {len(exp)}"
    assert got[0] == exp[0], f"row 1 (dataset names) is {got[0]}, expected {exp[0]}"
    assert got[1] == exp[1], f"row 2 (axis labels) is {got[1]}, expected {exp[1]}"
    for n, (e, g) in enumerate(zip(exp[2:], got[2:]), start=3):
        assert len(g) == len(e), f"row {n} has {len(g)} cells, expected {len(e)}"
        for ec, gc in zip(e, g):
            assert (float(gc) == float(ec)) if ec.strip() else gc == "", f"row {n}: {g} != {e}"
    assert _normalise(candidate) == _normalise(handout), "text differs from the handout"


WRONG_LAYOUTS = {
    "name repeated in second cell": lambda t: t.replace("Dataset 1,,", "Dataset 1,Dataset 1,", 1),
    "x/y suffixes in name row": lambda t: t.replace("Dataset 1,,Dataset 2,,Dataset 3,", "Dataset 1 x,Dataset 1 y,Dataset 2 x,Dataset 2 y,Dataset 3 x,Dataset 3 y"),
    "blank cells missing": lambda t: t.replace("Dataset 1,,Dataset 2,,Dataset 3,", "Dataset 1,Dataset 2,Dataset 3"),
    "label row swapped": lambda t: t.replace("x-label,y-label,x-label,y-label,x-label,y-label", "y-label,x-label,y-label,x-label,y-label,x-label"),
    "per-dataset labels": lambda t: t.replace("x-label,y-label,x-label,y-label,x-label,y-label", "x1,y1,x2,y2,x3,y3"),
    "header rows swapped": lambda t: "\n".join([t.splitlines()[1], t.splitlines()[0]] + t.splitlines()[2:]) + "\n",
    "label row missing": lambda t: "\n".join([t.splitlines()[0]] + t.splitlines()[2:]) + "\n",
    "extra index column": lambda t: "\n".join("," + line for line in t.splitlines()) + "\n",
    "values rounded to fixed decimals": lambda t: t.replace("0,2,3,1,5,2", "0.000,2.000,3.000,1.000,5.000,2.000"),
    "rows sorted by x (click order lost)": lambda t: t.replace("0,2,3,1,5,2\n1,4,2,2,4,4\n2,6,5,2,3,1", "0,2,2,2,3,1\n1,4,3,1,4,4\n2,6,5,2,5,2"),
    "value changed": lambda t: t.replace("2,6,5,2,3,1", "2,6,5,2,3,9"),
    "point dropped": lambda t: t.replace("2,6,5,2,3,1\n", ""),
    "x and y columns swapped": lambda t: t.replace("0,2,3,1,5,2\n1,4,2,2,4,4\n2,6,5,2,3,1", "2,0,1,3,2,5\n4,1,2,2,4,4\n6,2,2,5,1,3"),
    "semicolon delimiter": lambda t: t.replace(",", ";"),
}


def test_exporter_output_matches_handout(handout_text):
    produced = export.build_csv(_rebuild_document(_rows(handout_text)))
    assert_candidate_matches_handout(produced, handout_text)


@pytest.mark.parametrize("name", sorted(WRONG_LAYOUTS))
def test_wrong_layout_is_rejected(handout_text, name):
    wrong = WRONG_LAYOUTS[name](handout_text)
    assert wrong != handout_text, f"mutation '{name}' did not change the text"
    with pytest.raises((AssertionError, ValueError)):
        assert_candidate_matches_handout(wrong, handout_text)
