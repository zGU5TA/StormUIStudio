"""Espessura de borda/linha e preenchimento que nunca passa da borda."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "storm_ui_studio"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lua_harness import run_lua  # noqa: E402
from lua_gen import compile_lua, compile_blocks  # noqa: E402
from preview import draw_calls  # noqa: E402
from rasterizer import Framebuffer, render  # noqa: E402
from components import normalize_stroke_w, border_bands  # noqa: E402

STROKE, FILL = (255, 255, 255), (128, 128, 128)


def shape(kind, w, h, t, fill="#808080", x=3, y=2):
    return {"kind": kind, "x": x, "y": y, "w": w, "h": h, "color": "#FFFFFF", "stroke": "#FFFFFF",
            "fill": fill, "stroke_w": t}


def fb_of(objs, w=64, h=64):
    data, _, _ = render(draw_calls(objs), w, h)
    fb = Framebuffer(w, h); fb.px[:] = data
    return fb


def pixels(fb, color):
    return {(x, y) for x in range(fb.w) for y in range(fb.h) if fb.get_pixel(x, y) == color}


def close(a, b):
    return a == b if isinstance(a, str) or isinstance(b, str) else abs(float(a) - float(b)) < 1e-6


def same_as_lua(objs, inputs=None):
    code, _ = compile_lua(objs)
    lua, _ = run_lua(code, inputs or {})
    py = draw_calls(objs, inputs)
    assert len(py) == len(lua)
    for i, (a, b) in enumerate(zip(py, lua)):
        assert a[0] == b[0] and len(a) == len(b) and all(close(x, y) for x, y in zip(a[1:], b[1:])), (i, a, b)


def test_normalize():
    assert normalize_stroke_w(None) == 1 and normalize_stroke_w("x") == 1 and normalize_stroke_w(99) == 16
    assert normalize_stroke_w(0, "rect") == 0 and normalize_stroke_w(0, "line") == 1 and normalize_stroke_w(-3) == 0


@pytest.mark.parametrize("kind", ["rect", "circle"])
@pytest.mark.parametrize("t", [0, 1, 2, 3, 5, 9])
@pytest.mark.parametrize("w,h", [(8, 8), (15, 15), (16, 16), (30, 30), (40, 20), (7, 31)])
def test_python_calls_equal_lua(kind, t, w, h):
    same_as_lua([shape(kind, w, h, t)])
    same_as_lua([shape(kind, w, h, t, fill=None)])


@pytest.mark.parametrize("t", [1, 2, 3])
def test_line_and_progress_equal_lua(t):
    same_as_lua([{"kind": "line", "x": 4, "y": 4, "x2": 30, "y2": 12, "color": "#FFFFFF", "stroke": "#FFFFFF", "stroke_w": t},
                 {"kind": "line", "x": 4, "y": 30, "x2": 0, "y2": 20, "color": "#FFFFFF", "stroke": "#FFFFFF", "stroke_w": t},
                 {"kind": "line", "x": 4, "y": 40, "x2": 30, "y2": 0, "color": "#FFFFFF", "stroke": "#FFFFFF", "stroke_w": t}])
    same_as_lua([{"kind": "progress", "x": 4, "y": 4, "w": 40, "h": 10, "color": "#00AAFF", "stroke": "#FFFFFF",
                  "fill": "#102030", "channel": 1, "stroke_w": t,
                  "extra": {"min": 0, "max": 100, "preview": 40, "orientation": "horizontal"}}], {1: 40})


@pytest.mark.parametrize("kind", ["rect", "circle"])
@pytest.mark.parametrize("t", [1, 2, 3, 5])
@pytest.mark.parametrize("size", [8, 12, 15, 16, 24, 30, 31, 47])
def test_fill_never_goes_past_the_border(kind, t, size):
    fb = fb_of([shape(kind, size, size, t)])
    stroke, fill = pixels(fb, STROKE), pixels(fb, FILL)
    assert stroke and (fill or size <= 2 * t + 2)
    lit = stroke | fill
    # a caixa ocupada é exatamente size×size e só a borda toca o limite externo
    assert (min(x for x, _ in lit), max(x for x, _ in lit)) == (3, 3 + size - 1)
    assert (min(y for _, y in lit), max(y for _, y in lit)) == (2, 2 + size - 1)
    for y in range(fb.h):
        row = sorted(x for x, yy in lit if yy == y)
        if row:
            assert (row[0], y) in stroke and (row[-1], y) in stroke, (kind, t, size, y)
    for x in range(fb.w):
        col = sorted(y for xx, y in lit if xx == x)
        if col:
            assert (x, col[0]) in stroke and (x, col[-1]) in stroke, (kind, t, size, x)


@pytest.mark.parametrize("kind", ["rect", "circle"])
def test_zero_width_means_no_border_fill_stays_in_box(kind):
    fb = fb_of([shape(kind, 20, 20, 0)])
    assert not pixels(fb, STROKE) and pixels(fb, FILL)
    assert all(3 <= x <= 22 and 2 <= y <= 21 for x, y in pixels(fb, FILL))
    code, _ = compile_lua([shape(kind, 20, 20, 0, fill=None)])
    assert "drawRect(" not in code.split("onDraw")[1] and "drawCircle(" not in code.split("onDraw")[1]


def test_thick_rect_border_is_exact_inside_the_box():
    fb = fb_of([shape("rect", 20, 10, 2, fill=None)])
    assert len(pixels(fb, STROKE)) == 20 * 10 - 16 * 6
    assert border_bands(0, 0, 4, 4, 5) == [(0, 0, 4, 4)]          # borda maior que o objeto: tudo borda
    assert border_bands(0, 0, 10, 10, 0) == []


def test_thick_circle_ring_is_inside_box_and_round():
    fb = fb_of([shape("circle", 30, 30, 4, fill=None)])
    lit = pixels(fb, STROKE)
    assert (min(x for x, _ in lit), max(x for x, _ in lit)) == (3, 32)
    assert (min(y for _, y in lit), max(y for _, y in lit)) == (2, 31)
    cx, cy = 3 + 15, 2 + 15
    assert (cx, cy) not in lit and (cx + 1, cy + 1) not in lit                 # miolo vazio
    assert all(6.5 ** 2 <= (x + .5 - cx) ** 2 + (y + .5 - cy) ** 2 <= 15.6 ** 2 for x, y in lit)


def test_thick_line_covers_expected_rows_and_columns():
    h = fb_of([{"kind": "line", "x": 4, "y": 10, "x2": 30, "y2": 0, "color": "#FFFFFF", "stroke": "#FFFFFF", "stroke_w": 4}])
    ys = {y for _, y in pixels(h, STROKE)}
    assert len(ys) == 4
    v = fb_of([{"kind": "line", "x": 10, "y": 4, "x2": 0, "y2": 30, "color": "#FFFFFF", "stroke": "#FFFFFF", "stroke_w": 3}])
    assert len({x for x, _ in pixels(v, STROKE)}) == 3
    thin = compile_lua([{"kind": "line", "x": 1, "y": 1, "x2": 9, "y2": 0, "color": "#FFFFFF", "stroke": "#FFFFFF"}])[0]
    assert "drawLine(1, 1, 10, 1)" in thin


def test_old_projects_and_default_output_unchanged():
    old = {"kind": "rect", "x": 4, "y": 4, "w": 20, "h": 10, "color": "#FFFFFF", "stroke": "#FFFFFF", "fill": None}
    assert "screen.drawRect(4, 4, 19, 9)" in compile_lua([old])[0]
    circ = {"kind": "circle", "x": 40, "y": 8, "w": 24, "h": 24, "color": "#112233", "stroke": "#112233", "fill": None}
    assert "screen.drawCircle(51.5, 19.5, 11.5)" in compile_lua([circ])[0]
    assert "local function arc" not in compile_lua([circ, old])[0]            # sem helper se não precisa


def test_thick_circle_adds_helper_and_blocks_stay_valid():
    objs = [shape("circle", 30, 30, 3)] * 3
    code = compile_lua(objs)[0]
    assert "local function arc" in code
    for b in compile_blocks(objs * 10, 1200):
        assert b["size"] <= 1200
        run_lua(b["code"], {})


# ------------------------------------------------------------ GUI
def test_gui_inspector_save_load_export(tmp_path):
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    import main as app_main
    QApplication.instance() or QApplication([])
    w = app_main.MainWindow()
    ins = w.inspector
    circle = w.scene.add_object("circle")
    w.scene.clearSelection(); circle.setSelected(True)
    assert ins.stroke_w.isVisibleTo(ins) and ins.stroke_w.value() == 1
    ins.stroke_w.setValue(4)
    assert circle.data(app_main.ROLE_STROKE_W) == 4
    line = w.scene.add_object("line")
    w.scene.clearSelection(); line.setSelected(True)
    assert ins.stroke_w.minimum() == 1 and "linha" in ins.form.labelForField(ins.stroke_w).text()
    ins.stroke_w.setValue(3)
    text = w.scene.add_object("text")
    w.scene.clearSelection(); text.setSelected(True)
    assert not ins.stroke_w.isVisibleTo(ins)
    data = w.project_data()
    ws = {o["kind"]: o.get("stroke_w") for o in data["objects"]}
    assert ws["circle"] == 4 and ws["line"] == 3 and ws["text"] is None
    w.load_project_data(data)
    back = {i.data(app_main.ROLE_KIND): i.data(app_main.ROLE_STROKE_W) for i in w.scene.items() if i.data(app_main.ROLE_KIND)}
    assert back["circle"] == 4 and back["line"] == 3
    path = w.export_lua_to(str(tmp_path / "s.lua"))[0][0]
    code = Path(path).read_text(encoding="utf-8")
    assert "arc(" in code and "drawTriangleF" in code
    # projeto antigo sem stroke_w
    for o in data["objects"]:
        o.pop("stroke_w", None)
    w.load_project_data(data)
    assert all(o.get("stroke_w") in (None, 1) for o in w.scene.exportable_items())
