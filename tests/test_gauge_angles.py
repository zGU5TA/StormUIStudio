"""Medidor circular com ângulo inicial, abertura e direção configuráveis."""
import math
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "storm_ui_studio"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lua_harness import run_lua  # noqa: E402
from lua_gen import compile_lua  # noqa: E402
from preview import draw_calls  # noqa: E402
from rasterizer import Framebuffer, render  # noqa: E402
from components import merged_extra, gauge_segments  # noqa: E402

FILL, ARC = "#202020", "#00FF00"


def gauge(start=135, sweep=270, direction="cw", preview=50, size=61, thick=8):
    return {"kind": "gauge", "x": 0, "y": 0, "w": size, "h": size, "color": ARC, "stroke": None,
            "fill": FILL, "channel": 1,
            "extra": {"min": 0, "max": 100, "preview": preview, "thickness": thick,
                      "start_deg": start, "sweep_deg": sweep, "direction": direction}}


def img(o, size=61):
    data, w, h = render(draw_calls([o]), size, size)
    fb = Framebuffer(size, size); fb.px[:] = data
    return fb


def pixel_at(fb, angle_deg, size=61, thick=8):
    r = size / 2 - thick / 2
    a = math.radians(angle_deg)
    c = size / 2
    return fb.get_pixel(int(c + r * math.cos(a)), int(c + r * math.sin(a)))


def inside(angle, start, extent, direction):
    """O ângulo está dentro de [start, start±extent]?"""
    d = (angle - start) % 360 if direction == "cw" else (start - angle) % 360
    return d <= extent


def test_defaults_and_old_projects_unchanged():
    ex = merged_extra("gauge", {"min": 0, "max": 10, "preview": 5, "thickness": 4})   # projeto antigo
    assert (ex["start_deg"], ex["sweep_deg"], ex["direction"]) == (135, 270, "cw")
    old = {"kind": "gauge", "x": 0, "y": 0, "w": 48, "h": 48, "color": "#69D9F4", "fill": "#1B3038",
           "channel": 2, "extra": {"min": 0, "max": 100, "preview": 60, "thickness": 4}}
    code, _ = compile_lua([old])
    assert "2.3562, 2.3562 + 4.7124, 32)" in code
    assert "2.3562 + 4.7124 * p, math.max(1, math.ceil(32 * p))" in code


def test_sanitizing_ranges():
    ex = merged_extra("gauge", {"start_deg": 725, "sweep_deg": 999, "direction": "xx"})
    assert ex["start_deg"] == 5 and ex["sweep_deg"] == 360 and ex["direction"] == "cw"
    ex = merged_extra("gauge", {"start_deg": -90, "sweep_deg": -5, "direction": "ccw"})
    assert ex["start_deg"] == 270 and ex["sweep_deg"] == 0 and ex["direction"] == "ccw"
    assert merged_extra("gauge", {"start_deg": "abc", "sweep_deg": None})["sweep_deg"] == 270


@pytest.mark.parametrize("direction", ["cw", "ccw"])
@pytest.mark.parametrize("sweep", [0, 45, 90, 135, 180, 270, 360, 200.5, 1])
@pytest.mark.parametrize("start", [0, 90, 200, 359])
def test_python_calls_equal_executed_lua(start, sweep, direction):
    o = gauge(start, sweep, direction)
    code, _ = compile_lua([o])
    for value in (0, 25, 50, 100):
        calls, _ = run_lua(code, {1: value})
        py = draw_calls([o], {1: value})
        assert len(py) == len(calls)
        for a, b in zip(py, calls):
            assert a[0] == b[0] and all(abs(float(x) - float(y)) < 1e-6 if not isinstance(x, str) else x == y
                                        for x, y in zip(a[1:], b[1:]))


@pytest.mark.parametrize("direction", ["cw", "ccw"])
@pytest.mark.parametrize("start,sweep", [(135, 270), (0, 180), (270, 90), (45, 45), (200, 135), (10, 330)])
def test_fill_covers_proportion_of_aperture_and_background_whole_aperture(start, sweep, direction):
    fb = img(gauge(start, sweep, direction, preview=50))
    sgn = 1 if direction == "cw" else -1
    for ang in range(0, 360, 5):
        px = pixel_at(fb, ang)
        d = ((ang - start) * sgn) % 360
        if 6 <= d <= sweep * 0.5 - 6:
            assert px == (0, 255, 0), (ang, px)              # preenchido
        elif sweep * 0.5 + 6 <= d <= sweep - 6:
            assert px == (32, 32, 32), (ang, px)             # trilho (resto da abertura)
        elif d >= sweep + 6 and d <= 360 - 6:
            assert px == (0, 0, 0), (ang, px)                # fora da abertura


def test_full_circle_and_zero_sweep():
    fb = img(gauge(0, 360, "cw", preview=100))
    assert all(pixel_at(fb, a) == (0, 255, 0) for a in range(0, 360, 7))
    fb0 = img(gauge(0, 0, "cw", preview=100))
    assert all(pixel_at(fb0, a) == (0, 0, 0) for a in range(0, 360, 7))
    code, _ = compile_lua([gauge(0, 0)])
    assert "arc(" not in code.split("function onDraw")[1]


def test_min_max_intermediate_values():
    o = gauge(0, 180, "cw")
    assert not any(c[0] == "drawTriangleF" and False for c in draw_calls([o]))
    a = len([c for c in draw_calls([o], {1: 0}) if c[0] == "drawTriangleF"])
    b = len([c for c in draw_calls([o], {1: 50}) if c[0] == "drawTriangleF"])
    c = len([c for c in draw_calls([o], {1: 100}) if c[0] == "drawTriangleF"])
    assert a < b < c                      # 0% só trilho; 50% meio; 100% arco todo


def test_segments_scale_with_aperture():
    assert gauge_segments(270) == 32 and gauge_segments(360) == 43 and gauge_segments(1) == 1


# ------------------------------------------------------------ GUI
def test_gui_controls_save_load_export(tmp_path):
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    import main as app_main
    QApplication.instance() or QApplication([])
    w = app_main.MainWindow()
    item = w.scene.add_object("gauge")
    w.scene.clearSelection(); item.setSelected(True)
    ins = w.inspector
    assert ins.start_deg.isVisibleTo(ins) and ins.sweep_deg.isVisibleTo(ins) and ins.direction.isVisibleTo(ins)
    ins.start_deg.setValue(90); ins.sweep_deg.setValue(180)
    ins.direction.setCurrentIndex(ins.direction.findData("ccw"))
    ex = item.data(app_main.ROLE_EXTRA)
    assert (ex["start_deg"], ex["sweep_deg"], ex["direction"]) == (90, 180, "ccw")
    data = w.project_data()
    w.load_project_data(data)
    again = [i for i in w.scene.items() if i.data(app_main.ROLE_KIND) == "gauge"][0]
    ex2 = again.data(app_main.ROLE_EXTRA)
    assert (ex2["start_deg"], ex2["sweep_deg"], ex2["direction"]) == (90, 180, "ccw")
    paths, _ = w.export_lua_to(str(tmp_path / "g.lua"))
    code = Path(paths[0]).read_text(encoding="utf-8")
    assert "1.5708 - 3.1416" in code
    # o editor mostra o mesmo que o Lua: paridade de imagem
    img_ed = w.scene.pixel_image()
    assert img_ed.width() == w.scene.screen_w
    before = bytes(img_ed.constBits())
    w.scene.clearSelection(); again.setSelected(True)
    ins.sweep_deg.setValue(0)
    assert bytes(w.scene.pixel_image().constBits()) != before
