import io

import numpy as np
import pytest
from PIL import Image, ImageDraw

from plotpoint import canvas, imaging


def encode(img: Image.Image, fmt: str, **kw) -> bytes:
    buf = io.BytesIO()
    img.save(buf, fmt, **kw)
    return buf.getvalue()


def gradient(w=64, h=32):
    x = np.linspace(0, 255, w, dtype=np.float64)
    return np.tile(x, (h, 1)).astype(np.uint8)


# ----------------------------------------------------------------- formats
@pytest.mark.parametrize("fmt, kw", [
    ("PNG", {}), ("JPEG", {"quality": 95}), ("GIF", {}), ("TIFF", {}),
    ("TIFF", {"compression": "tiff_lzw"}), ("TIFF", {"compression": "tiff_adobe_deflate"}),
])
def test_formats_decode(fmt, kw):
    src = Image.fromarray(gradient()).convert("RGB")
    rgb, info = imaging.load_frame(encode(src, fmt, **kw))
    assert rgb.mode == "RGB" and rgb.size == (64, 32)
    assert info.format == fmt and info.n_frames == 1


@pytest.mark.parametrize("mode", ["L", "1", "P", "RGB", "RGBA", "LA", "CMYK"])
def test_modes_normalise_to_rgb(mode):
    src = Image.fromarray(gradient()).convert(mode)
    fmt = "TIFF" if mode == "CMYK" else "PNG"
    rgb, info = imaging.load_frame(encode(src, fmt))
    assert rgb.mode == "RGB" and rgb.size == (64, 32) and info.mode == src.mode


def test_grayscale_flag():
    _, info = imaging.load_frame(encode(Image.fromarray(gradient()), "PNG"))
    assert info.is_grayscale


def test_transparent_background_becomes_white():
    src = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    rgb, _ = imaging.load_frame(encode(src, "PNG"))
    assert rgb.getpixel((5, 5)) == (255, 255, 255)


def test_palette_gif_transparency_white():
    src = Image.new("P", (8, 8), 0)
    src.putpalette([0, 0, 0] + [255, 0, 0] * 255)
    rgb, _ = imaging.load_frame(encode(src, "GIF", transparency=0))
    assert rgb.getpixel((1, 1)) == (255, 255, 255)


def test_16bit_tiff_keeps_dynamic_range():
    arr = np.linspace(0, 65535, 256 * 64).reshape(64, 256).astype(np.uint16)
    rgb, info = imaging.load_frame(encode(Image.fromarray(arr), "TIFF"))
    assert info.mode.startswith("I;16")
    assert len(np.unique(np.asarray(rgb)[..., 0])) > 250


def test_float_tiff():
    arr = np.linspace(-1.0, 1.0, 100 * 10).reshape(10, 100).astype(np.float32)
    rgb, _ = imaging.load_frame(encode(Image.fromarray(arr, "F"), "TIFF"))
    a = np.asarray(rgb)[..., 0]
    assert a.min() == 0 and a.max() == 255


def test_animated_gif_frames_selectable_and_distinct():
    frames = [Image.new("RGB", (20, 20), c) for c in ((255, 0, 0), (0, 255, 0), (0, 0, 255))]
    data = encode(frames[0], "GIF", save_all=True, append_images=frames[1:], duration=100)
    seen = []
    for k in range(3):
        rgb, info = imaging.load_frame(data, k)
        assert info.n_frames == 3
        seen.append(rgb.getpixel((10, 10)))
    assert seen == [(255, 0, 0), (0, 255, 0), (0, 0, 255)]
    with pytest.raises(imaging.ImageLoadError):
        imaging.load_frame(data, 3)


def test_multipage_tiff_different_sizes():
    pages = [Image.new("L", (30, 20), 10), Image.new("L", (50, 40), 200)]
    data = encode(pages[0], "TIFF", save_all=True, append_images=pages[1:])
    assert imaging.load_frame(data, 0)[0].size == (30, 20)
    assert imaging.load_frame(data, 1)[0].size == (50, 40)


def test_exif_orientation_applied():
    src = Image.new("RGB", (40, 20), (0, 0, 0))
    src.putpixel((0, 0), (255, 255, 255))
    exif = Image.Exif()
    exif[0x0112] = 6  # rotate 90 degrees clockwise when displayed
    rgb, info = imaging.load_frame(encode(src, "JPEG", exif=exif.tobytes(), quality=100))
    assert rgb.size == (20, 40) and info.exif_rotated
    assert rgb.getpixel((19, 0))[0] > 200  # top-left pixel moved to top-right


@pytest.mark.parametrize("data, fragment", [
    (b"not an image", "not a readable image"),
    (encode(Image.new("RGB", (5, 5)), "BMP"), "not supported"),
])
def test_rejections(data, fragment):
    with pytest.raises(imaging.ImageLoadError, match=fragment):
        imaging.load_frame(data)


def test_truncated_file_rejected():
    data = encode(Image.fromarray(gradient(400, 400)).convert("RGB"), "PNG")
    with pytest.raises(imaging.ImageLoadError):
        imaging.load_frame(data[: len(data) // 2])


def test_oversized_rejected(monkeypatch):
    monkeypatch.setattr(imaging, "MAX_PIXELS", 100)
    with pytest.raises(imaging.ImageLoadError, match="too large"):
        imaging.load_frame(encode(Image.new("L", (20, 20)), "PNG"))


def test_uppercase_extension_irrelevant():
    # Format is sniffed from content, so the file name never matters.
    assert imaging.load_frame(encode(Image.new("L", (4, 4)), "TIFF"))[1].format == "TIFF"


# ----------------------------------------------------------------- canvas geometry
def layout_for(w=1200, h=800, zoom=1.0, centre=None):
    return canvas.make_layout(canvas.make_view(w, h, zoom, centre))


@pytest.mark.parametrize("w, h", [(1200, 800), (400, 1600), (3000, 500), (37, 23)])
def test_layout_preserves_aspect_and_fits(w, h):
    lay = layout_for(w, h)
    assert lay.rw <= lay.bw - 2 * canvas.PADDING + 1 and lay.rh <= lay.bh - 2 * canvas.PADDING + 1
    assert lay.sx == pytest.approx(lay.sy, rel=0.02)


@pytest.mark.parametrize("zoom, centre", [(1, None), (2, (300, 200)), (8, (1190, 790)), (3, (0, 0))])
@pytest.mark.parametrize("display_w", [1120, 950, 731, 1513])
def test_click_maps_back_to_original(zoom, centre, display_w):
    lay = layout_for(zoom=zoom, centre=centre)
    v = lay.view
    target = (v.x0 + 0.37 * v.cw, v.y0 + 0.81 * v.ch)
    bx, by = canvas.original_to_backdrop(lay, *target)
    dw, dh = display_w, display_w * lay.bh / lay.bw
    payload = {"x": bx * dw / lay.bw, "y": by * dh / lay.bh, "width": dw, "height": dh, "unix_time": 1}
    click = canvas.parse_click(payload, lay, last_ts=None)
    assert click.inside
    assert click.x == pytest.approx(target[0], abs=1e-6) and click.y == pytest.approx(target[1], abs=1e-6)


def test_duplicate_payload_ignored():
    lay = layout_for()
    payload = {"x": 500, "y": 300, "width": 1120, "height": 700, "unix_time": 42}
    assert canvas.parse_click(payload, lay, last_ts=None) is not None
    assert canvas.parse_click(payload, lay, last_ts=42) is None
    assert canvas.parse_click(None, lay, last_ts=None) is None


def test_click_on_backdrop_is_outside():
    lay = layout_for(400, 1600)  # tall image: grey bars left and right
    click = canvas.parse_click({"x": 2, "y": 300, "width": 1120, "height": 700, "unix_time": 1}, lay, None)
    assert not click.inside


def test_view_clamped_to_image():
    v = canvas.make_view(1200, 800, 4, (5000, -50))
    assert v.x0 == pytest.approx(900) and v.y0 == 0 and v.cw == 300


def test_drag_pan_delta():
    lay = layout_for(zoom=2, centre=(600, 400))
    payload = {"x1": 600, "y1": 300, "x2": 500, "y2": 350, "width": 1120, "height": 700, "unix_time": 3}
    dx, dy = canvas.parse_drag(payload, lay, None)
    assert dx == pytest.approx(100 / lay.sx) and dy == pytest.approx(-50 / lay.sy)
    assert canvas.parse_drag(payload, lay, 3) is None


def test_zoom_steps():
    assert canvas.zoom_step(1.0, +1) == 1.5 and canvas.zoom_step(8.0, +1) == 8.0
    assert canvas.zoom_step(1.0, -1) == 1.0 and canvas.zoom_step(3.0, -1) == 2.0


def test_render_and_markers_drawn_at_mapped_position():
    img = Image.new("RGB", (1200, 800), "white")
    lay = layout_for()
    base = imaging.render_base(img, lay)
    assert base.size == canvas.BACKDROP_SIZE
    bx, by = canvas.original_to_backdrop(lay, 600, 400)
    out = imaging.draw_overlay(base, [imaging.MarkerSpec(bx, by, "circle", "#C0392B")], [])
    assert out.getpixel((round(bx), round(by))) == (192, 57, 43)  # centre dot in dataset colour
    assert base.getpixel((round(bx), round(by))) == (255, 255, 255)  # base untouched (cache-safe)
    for shape in ("square", "diamond", "triangle_up", "triangle_down", "cross"):
        imaging.draw_overlay(base, [imaging.MarkerSpec(bx, by, shape, "#000000", True)],
                             [imaging.ReferenceSpec(bx, by, "P1")])


# ----------------------------------------------------------------- M3: extended format / mode coverage
@pytest.mark.parametrize("label, make, fmt, kw, expect_mode", [
    ("16-bit PNG", lambda: Image.fromarray((np.linspace(0, 65535, 64 * 32).reshape(32, 64)).astype(np.uint16)),
     "PNG", {}, "I;16"),
    ("32-bit int TIFF", lambda: Image.fromarray(np.arange(64 * 32, dtype=np.int32).reshape(32, 64) * 1000, "I"),
     "TIFF", {}, "I"),
    ("grayscale JPEG", lambda: Image.fromarray(gradient()), "JPEG", {"quality": 95}, "L"),
    ("CMYK JPEG", lambda: Image.fromarray(gradient()).convert("CMYK"), "JPEG", {"quality": 95}, "CMYK"),
    ("palette PNG", lambda: Image.fromarray(gradient()).convert("P"), "PNG", {}, "P"),
    ("bilevel TIFF G4", lambda: Image.fromarray(gradient()).convert("1"), "TIFF", {"compression": "group4"}, "1"),
    ("JPEG-in-TIFF", lambda: Image.fromarray(gradient()).convert("RGB"), "TIFF", {"compression": "jpeg"}, "RGB"),
    ("RGBA TIFF", lambda: Image.fromarray(gradient()).convert("RGBA"), "TIFF", {}, "RGBA"),
    ("16-bit big-endian TIFF", lambda: Image.fromarray(
        (np.linspace(0, 65535, 64 * 32).reshape(32, 64)).astype(">u2")), "TIFF", {}, "I;16B"),
    ("grayscale GIF", lambda: Image.fromarray(gradient()), "GIF", {}, "P"),  # GIF always stores a palette
])
def test_extended_formats_and_modes(label, make, fmt, kw, expect_mode):
    src = make()
    rgb, info = imaging.load_frame(encode(src, fmt, **kw))
    assert rgb.mode == "RGB" and rgb.size == (64, 32), label
    assert info.mode.split(";")[0] == expect_mode.split(";")[0], f"{label}: decoded mode {info.mode}"
    a = np.asarray(rgb).astype(int)
    assert a.max() - a.min() > 150, f"{label}: image content lost (flat result)"


def test_16bit_png_not_clipped():
    arr = (np.linspace(0, 65535, 256 * 8).reshape(8, 256)).astype(np.uint16)
    rgb, _ = imaging.load_frame(encode(Image.fromarray(arr), "PNG"))
    assert len(np.unique(np.asarray(rgb)[..., 0])) > 250


def test_float_tiff_with_nan():
    arr = np.linspace(0, 1, 100).reshape(10, 10).astype(np.float32)
    arr[0, 0] = np.nan
    rgb, _ = imaging.load_frame(encode(Image.fromarray(arr, "F"), "TIFF"))
    assert np.asarray(rgb).max() == 255


def test_constant_16bit_image_does_not_crash():
    rgb, _ = imaging.load_frame(encode(Image.fromarray(np.full((5, 5), 1234, np.uint16)), "TIFF"))
    assert rgb.size == (5, 5)


def test_rgb_colours_preserved_exactly():
    src = Image.new("RGB", (4, 4), (12, 200, 99))
    rgb, info = imaging.load_frame(encode(src, "PNG"))
    assert rgb.getpixel((2, 2)) == (12, 200, 99) and not info.is_grayscale


def test_mpo_camera_jpeg_reported_as_single_frame_jpeg():
    frames = [Image.new("RGB", (20, 10), (255, 0, 0)), Image.new("RGB", (20, 10), (0, 0, 255))]
    data = encode(frames[0], "MPO", save_all=True, append_images=frames[1:])
    rgb, info = imaging.load_frame(data)
    assert info.format == "JPEG" and info.n_frames == 1 and rgb.getpixel((5, 5))[0] > 200


def test_gif_partial_frame_is_composited_not_corrupted():
    # Frame 2 only changes a small square; the decoded frame must still contain frame 1's content.
    f1 = Image.new("RGB", (30, 30), (0, 128, 255))
    f2 = f1.copy()
    f2.paste((255, 0, 0), (10, 10, 20, 20))
    data = encode(f1, "GIF", save_all=True, append_images=[f2], optimize=True, duration=50)
    rgb, info = imaging.load_frame(data, 1)
    assert info.n_frames == 2
    assert rgb.getpixel((15, 15))[0] > 200  # the changed square
    assert rgb.getpixel((2, 2))[2] > 200  # unchanged background still present


@pytest.mark.parametrize("orientation, expect_size, marker_at", [
    (1, (40, 20), (0, 0)), (2, (40, 20), (39, 0)), (3, (40, 20), (39, 19)), (4, (40, 20), (0, 19)),
    (5, (20, 40), (0, 0)), (6, (20, 40), (19, 0)), (7, (20, 40), (19, 39)), (8, (20, 40), (0, 39)),
])
def test_all_exif_orientations(orientation, expect_size, marker_at):
    src = Image.new("RGB", (40, 20), (0, 0, 0))
    src.paste((255, 255, 255), (0, 0, 3, 3))  # mark the stored top-left corner
    exif = Image.Exif()
    exif[0x0112] = orientation
    rgb, info = imaging.load_frame(encode(src, "JPEG", exif=exif.tobytes(), quality=100))
    assert rgb.size == expect_size
    assert rgb.getpixel(marker_at)[0] > 200
    assert info.exif_rotated == (orientation != 1)


def test_describe_summary():
    _, info = imaging.load_frame(encode(Image.fromarray(gradient(1200, 800)), "PNG"))
    text = imaging.describe(info)
    assert text.startswith("1200 × 800 · PNG · ") and "grayscale" in text


def test_display_format_png_for_plots_jpeg_for_photos():
    plot = Image.new("RGB", canvas.BACKDROP_SIZE, "white")
    ImageDraw.Draw(plot).line((0, 0, 1000, 600), fill="black")
    noise = Image.fromarray(np.random.default_rng(1).integers(0, 255, (700, 1120, 3), dtype=np.uint8))
    assert imaging.display_format(plot) == "PNG"
    assert imaging.display_format(noise) == "JPEG"


@pytest.mark.parametrize("label, img, fmt, expected", [
    ("grayscale GIF (palette mode)", Image.fromarray(gradient()), "GIF", True),
    ("grayscale saved as RGB PNG", Image.fromarray(gradient()).convert("RGB"), "PNG", True),
    ("grayscale JPEG", Image.fromarray(gradient()), "JPEG", True),
    ("16-bit TIFF", Image.fromarray(gradient().astype(np.uint16) * 200), "TIFF", True),
    ("colour PNG", Image.new("RGB", (20, 20), (200, 30, 30)), "PNG", False),
    ("colour GIF", Image.new("RGB", (20, 20), (30, 30, 200)), "GIF", False),
])
def test_grayscale_detected_from_content(label, img, fmt, expected):
    _, info = imaging.load_frame(encode(img, fmt))
    assert info.is_grayscale is expected, label
