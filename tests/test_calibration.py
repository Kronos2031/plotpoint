import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from plotpoint import calibration as cal
from conftest import SyntheticGraph, solve_for

SAMPLES = [(0.5, 0.5), (3.3, 7.1), (9.9, 0.2), (5.0, 5.0)]


def check(graph, samples, rel=1e-9):
    res = solve_for(graph)
    assert res.valid, res.errors
    for x, y in samples:
        px, py = graph.to_pixel(x, y)
        gx, gy = res.transform.pixel_to_data(px, py)
        assert gx == pytest.approx(x, rel=rel, abs=1e-9)
        assert gy == pytest.approx(y, rel=rel, abs=1e-9)
        bx, by = res.transform.data_to_pixel(gx, gy)
        assert bx == pytest.approx(px, abs=1e-7) and by == pytest.approx(py, abs=1e-7)
    return res


def test_linear_axis_aligned():
    check(SyntheticGraph(), SAMPLES)


def test_linear_non_zero_origin():
    g = SyntheticGraph(x_range=(300.0, 650.0), y_range=(0.0, 2.0))
    check(g, [(325.0, 0.233), (445.714, 1.653), (600.0, 0.0)])


def test_log_log():
    g = SyntheticGraph(cal.LOG, cal.LOG, x_range=(1e-6, 1e6), y_range=(1.0, 1000.0))
    check(g, [(1e-5, 2.0), (3.3e2, 950.0), (1.0, 31.6)])


def test_semilog_y():
    g = SyntheticGraph(cal.LINEAR, cal.LOG, x_range=(0.0, 10.0), y_range=(1.0, 1000.0))
    check(g, [(3.3, 7.0), (9.9, 950.0), (0.1, 1.2)])


def test_semilog_x():
    g = SyntheticGraph(cal.LOG, cal.LINEAR, x_range=(10.0, 1e5), y_range=(-5.0, 5.0))
    check(g, [(20.0, -4.0), (5e4, 4.9), (1e3, 0.0)])


@pytest.mark.parametrize("angle", [-15, -7, -1, 1, 7, 15])
def test_rotated(angle):
    check(SyntheticGraph(cal.LINEAR, cal.LOG, angle_deg=angle, y_range=(1.0, 1000.0)),
          [(3.3, 7.0), (9.9, 950.0), (0.1, 1.2)])


def test_sheared_and_rotated():
    check(SyntheticGraph(angle_deg=4, shear=0.2), SAMPLES)


def test_reversed_axis_still_correct_with_warning():
    g = SyntheticGraph(x_range=(10.0, 0.0))  # values decrease to the right, so data X points left
    res = check(g, [(3.0, 4.0)])
    assert any("left" in w for w in res.warnings)


def test_axis_aligned_inheritance():
    g = SyntheticGraph(x_range=(300.0, 650.0), y_range=(0.0, 2.0))
    pixels = [g.to_pixel(x, y) for x, y in g.references()]
    res = cal.solve(pixels, [("300", "0"), ("650", ""), ("", "2")], cal.LINEAR, cal.LINEAR)
    assert res.valid
    x, y = res.transform.pixel_to_data(*g.to_pixel(400.0, 1.0))
    assert (x, y) == (pytest.approx(400.0), pytest.approx(1.0))


def test_incomplete_reports_next_reference():
    res = cal.solve([(1, 1), None, None], [("", "")] * 3, cal.LINEAR, cal.LINEAR)
    assert not res.valid and res.placed == 1 and "P2" in res.errors[0]


@pytest.mark.parametrize("bad, fragment", [("abc", "not a number"), ("", "empty"), ("inf", "finite")])
def test_bad_numbers(bad, fragment):
    g = SyntheticGraph()
    pixels = [g.to_pixel(x, y) for x, y in g.references()]
    res = cal.solve(pixels, [(bad, "0"), ("10", "0"), ("0", "10")], cal.LINEAR, cal.LINEAR)
    assert not res.valid and fragment in res.errors[0]


def test_unicode_minus_and_scientific():
    assert cal.parse_number("−1e-3") == -0.001


def test_log_domain_rejected():
    g = SyntheticGraph()
    pixels = [g.to_pixel(x, y) for x, y in g.references()]
    res = cal.solve(pixels, [("0", "0"), ("10", "0"), ("0", "10")], cal.LINEAR, cal.LOG)
    assert not res.valid and "greater than 0" in res.errors[0]


def test_exponent_warning():
    g = SyntheticGraph(cal.LINEAR, cal.LOG, y_range=(2.0, 3.0))
    res = solve_for(g)
    assert res.valid and any("exponents" in w for w in res.warnings)


def test_collinear_rejected():
    res = cal.solve([(0, 0), (100, 100), (200, 200)], [("0", "0"), ("1", "0"), ("0", "1")],
                    cal.LINEAR, cal.LINEAR)
    assert not res.valid and "straight line" in res.errors[0]


def test_coincident_rejected():
    res = cal.solve([(0, 0), (2, 0), (0, 100)], [("0", "0"), ("1", "0"), ("0", "1")],
                    cal.LINEAR, cal.LINEAR)
    assert not res.valid and "too close" in res.errors[0]


def test_equal_x_values_rejected():
    res = cal.solve([(0, 100), (100, 100), (0, 0)], [("5", "0"), ("5", "0"), ("5", "1")],
                    cal.LINEAR, cal.LINEAR)
    assert not res.valid and "P2 X must differ" in res.errors[0]


def test_equal_y_values_rejected():
    res = cal.solve([(0, 100), (100, 100), (0, 0)], [("0", "1"), ("5", "1"), ("0", "1")],
                    cal.LINEAR, cal.LINEAR)
    assert not res.valid and "P3 Y must differ" in res.errors[0]


def test_skew_warning():
    res = cal.solve([(0, 100), (100, 100), (30, 0)], [("0", "0"), ("1", "0"), ("0", "1")],
                    cal.LINEAR, cal.LINEAR)
    assert res.valid and any("perpendicular" in w for w in res.warnings)


def test_log_inverse_rejects_non_positive():
    res = solve_for(SyntheticGraph(cal.LINEAR, cal.LOG, y_range=(1.0, 100.0)))
    with pytest.raises(ValueError):
        res.transform.data_to_pixel(1.0, 0.0)


finite = st.floats(min_value=-1e3, max_value=1e3, allow_nan=False)


@settings(max_examples=200, deadline=None)
@given(angle=st.floats(-20, 20), ox=finite, oy=finite, span_x=st.floats(0.01, 1e4),
       span_y=st.floats(0.01, 1e4), fx=st.floats(-0.2, 1.2), fy=st.floats(-0.2, 1.2),
       logx=st.booleans(), logy=st.booleans())
def test_property_roundtrip(angle, ox, oy, span_x, span_y, fx, fy, logx, logy):
    xr = (1.0, 1.0 + span_x) if logx else (ox, ox + span_x)
    yr = (1.0, 1.0 + span_y) if logy else (oy, oy + span_y)
    g = SyntheticGraph(cal.LOG if logx else cal.LINEAR, cal.LOG if logy else cal.LINEAR,
                       angle_deg=angle, x_range=xr, y_range=yr)
    res = solve_for(g)
    assert res.valid, res.errors
    px, py = g.left + fx * 800, g.top + fy * 600
    x, y = res.transform.pixel_to_data(px, py)
    bx, by = res.transform.data_to_pixel(x, y)
    assert math.isclose(bx, px, abs_tol=1e-6) and math.isclose(by, py, abs_tol=1e-6)


# --------------------------------------------------------------------------- explicit configuration matrix
CONFIGS = {
    "linear/linear": (cal.LINEAR, cal.LINEAR, (300.0, 650.0), (0.0, 2.0), [(325.0, 0.233), (612.5, 1.95)]),
    "linear/log": (cal.LINEAR, cal.LOG, (0.0, 10.0), (1.0, 1e4), [(2.5, 3.7), (9.1, 8800.0)]),
    "log/linear": (cal.LOG, cal.LINEAR, (10.0, 1e5), (-40.0, 40.0), [(15.0, -12.5), (7.7e4, 39.0)]),
    "log/log": (cal.LOG, cal.LOG, (1e-3, 1e3), (1e-2, 1e2), [(2e-3, 0.05), (640.0, 75.0)]),
}


@pytest.mark.parametrize("angle", [0.0, 3.0, -8.0, 15.0])
@pytest.mark.parametrize("config", list(CONFIGS))
def test_configuration_matrix_forward_and_inverse(config, angle):
    xs, ys, xr, yr, samples = CONFIGS[config]
    g = SyntheticGraph(xs, ys, angle_deg=angle, x_range=xr, y_range=yr)
    res = solve_for(g)
    assert res.valid, res.errors
    for x, y in samples:
        # forward: pixel -> data
        gx, gy = res.transform.pixel_to_data(*g.to_pixel(x, y))
        assert gx == pytest.approx(x, rel=1e-9, abs=1e-12) and gy == pytest.approx(y, rel=1e-9, abs=1e-12)
        # inverse: data -> pixel (used by the editable table)
        px, py = res.transform.data_to_pixel(x, y)
        ex, ey = g.to_pixel(x, y)
        assert px == pytest.approx(ex, abs=1e-7) and py == pytest.approx(ey, abs=1e-7)
