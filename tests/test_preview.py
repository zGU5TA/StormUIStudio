"""Pré-visualização pixelada: (1) chamadas Python == Lua executado; (2) rasterizador."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "storm_ui_studio"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lua_harness import run_lua  # noqa: E402
from lua_gen import compile_lua  # noqa: E402
from preview import draw_calls  # noqa: E402
from rasterizer import Framebuffer, render, circle_segments  # noqa: E402
from pixelfont import glyph, GLYPHS  # noqa: E402
from components import RECT_OUTLINE_EXTRA  # noqa: E402


def sample_objects():
    ex = lambda **k: k  # noqa: E731
    return [
        {"kind": "text", "x": 4, "y": 4, "text": "Hello", "color": "#EAF2F5"},
        {"kind": "value", "x": 4, "y": 12, "text": "SPD", "color": "#69D9F4", "channel": 1,
         "extra": ex(decimals=2, suffix=" kt")},
        {"kind": "value", "x": 50, "y": 4, "text": "", "color": "#FFFFFF", "channel": 1,
         "extra": ex(decimals=0, digits=3, separator=": ", suffix="", align="center", preview=99)},
        {"kind": "value", "x": 90, "y": 4, "text": "ALT", "color": "#FFFFFF", "channel": 1,
         "extra": ex(decimals=1, digits=0, separator=" ", suffix="m", align="right", preview=0)},
        {"kind": "rect", "x": 8, "y": 24, "w": 20, "h": 10, "color": "#FF0000", "stroke": "#FF0000", "fill": "#220000"},
        {"kind": "rect", "x": 40, "y": 24, "w": 20, "h": 10, "color": "#00FF00", "stroke": "#00FF00", "fill": None},
        {"kind": "circle", "x": 70, "y": 20, "w": 24, "h": 24, "color": "#FFFF00", "stroke": "#FFFF00", "fill": "#333300"},
        {"kind": "line", "x": 4, "y": 50, "x2": 30, "y2": 9, "color": "#FFFFFF", "stroke": "#FFFFFF"},
        {"kind": "progress", "x": 8, "y": 60, "w": 64, "h": 12, "color": "#00AAFF", "stroke": "#FFFFFF",
         "fill": "#102030", "channel": 2, "extra": ex(min=0, max=100, preview=42, orientation="horizontal")},
        {"kind": "progress", "x": 80, "y": 56, "w": 12, "h": 40, "color": "#00AAFF", "stroke": None,
         "fill": None, "channel": 3, "extra": ex(min=-10, max=10, preview=5, orientation="vertical")},
        {"kind": "gauge", "x": 100, "y": 60, "w": 48, "h": 40, "color": "#FF8800", "stroke": None,
         "fill": "#221100", "channel": 4, "extra": ex(min=0, max=200, preview=130, thickness=5)},
    ]


def close(a, b):
    if isinstance(a, str) or isinstance(b, str):
        return a == b
    return abs(float(a) - float(b)) < 1e-6


@pytest.mark.parametrize("inputs", [{1: 12.345, 2: 42, 3: 5, 4: 130}, {1: 0, 2: -5, 3: 99, 4: 0},
                                    {1: 1e3, 2: 100, 3: -10, 4: 200}])
def test_python_calls_equal_executed_lua_calls(inputs):
    objs = sample_objects()
    code, _ = compile_lua(objs)
    lua_calls, _ = run_lua(code, inputs)
    py_calls = draw_calls(objs, inputs)
    assert len(py_calls) == len(lua_calls)
    for i, (a, b) in enumerate(zip(py_calls, lua_calls)):
        assert a[0] == b[0] and len(a) == len(b), (i, a, b)
        assert all(close(x, y) for x, y in zip(a[1:], b[1:])), (i, a, b)


def test_default_preview_uses_each_objects_own_preview_value():
    objs = sample_objects()
    calls = draw_calls(objs)   # sem inputs
    assert ["drawRectF", 8, 60, 27, 12] in calls        # 42% de 64 = 26,9 -> 27
    assert ["drawRectF", 80, 66, 12, 30] in calls        # 75% de 40 = 30, base em y=56+40=96 -> topo 66
    assert any(c[0] == "drawText" and c[3] == "SPD: 0.00 kt" for c in calls)


# ------------------------------------------------------------ rasterizador
def px(fb, x, y):
    return fb.get_pixel(x, y)


def test_pixels_are_hard_no_antialiasing():
    objs = sample_objects()
    data, w, h = render(draw_calls(objs), 160, 110)
    colors = {tuple(data[i:i + 3]) for i in range(0, len(data), 4)}
    allowed = {(0, 0, 0), (234, 242, 245), (105, 217, 244), (255, 0, 0), (34, 0, 0), (0, 255, 0),
               (255, 255, 0), (51, 51, 0), (255, 255, 255), (0, 170, 255), (16, 32, 48),
               (255, 136, 0), (34, 17, 0)}
    assert colors <= allowed, colors - allowed     # só as cores pedidas; nenhuma mistura


def test_rect_f_exact_pixels_and_clipping():
    fb = Framebuffer(16, 16); fb.color = (9, 9, 9)
    fb.rect_f(2, 3, 4, 2)
    lit = {(x, y) for x in range(16) for y in range(16) if px(fb, x, y) == (9, 9, 9)}
    assert lit == {(x, y) for x in range(2, 6) for y in range(3, 5)}
    fb2 = Framebuffer(8, 8); fb2.color = (1, 1, 1)
    fb2.rect_f(-5, -5, 100, 100)
    assert all(fb2.get_pixel(x, y) == (1, 1, 1) for x in range(8) for y in range(8))


def test_rect_outline_convention_is_w_plus_extra():
    fb = Framebuffer(20, 20); fb.color = (7, 7, 7)
    fb.rect(2, 2, 5, 4)
    lit = {(x, y) for x in range(20) for y in range(20) if px(fb, x, y) == (7, 7, 7)}
    x1, y1 = 2 + 5 + RECT_OUTLINE_EXTRA - 1, 2 + 4 + RECT_OUTLINE_EXTRA - 1
    border = {(x, y) for x in range(2, x1 + 1) for y in range(2, y1 + 1)
              if x in (2, x1) or y in (2, y1)}
    assert lit == border


def test_lua_generator_makes_outline_cover_exact_box():
    """Retângulo de 20×10 no editor => contorno de exatamente 20×10 pixels."""
    obj = {"kind": "rect", "x": 4, "y": 6, "w": 20, "h": 10, "color": "#FFFFFF", "stroke": "#FFFFFF", "fill": None}
    data, w, h = render(draw_calls([obj]), 40, 30)
    fb = Framebuffer(40, 30); fb.px[:] = data
    lit = [(x, y) for x in range(40) for y in range(30) if fb.get_pixel(x, y) == (255, 255, 255)]
    assert (min(x for x, _ in lit), max(x for x, _ in lit)) == (4, 23)
    assert (min(y for _, y in lit), max(y for _, y in lit)) == (6, 15)


def test_line_bresenham_endpoints_and_diagonal():
    fb = Framebuffer(10, 10); fb.color = (5, 5, 5)
    fb.line(1, 1, 6, 6)
    # medido no jogo (v1.15.33): o ponto inicial é pintado e o final NÃO
    assert [(i, i) for i in range(1, 6)] == [(x, y) for x in range(10) for y in range(10) if px(fb, x, y) == (5, 5, 5)]
    fb = Framebuffer(10, 10); fb.color = (5, 5, 5)
    fb.line(8, 2, 1, 2)
    assert {(x, 2) for x in range(2, 9)} == {(x, y) for x in range(10) for y in range(10) if px(fb, x, y) == (5, 5, 5)}


def test_triangle_and_circle_fill_are_hard_and_inside():
    fb = Framebuffer(30, 30); fb.color = (3, 3, 3)
    fb.triangle_f(2, 2, 22, 2, 2, 22)
    n = sum(1 for x in range(30) for y in range(30) if px(fb, x, y) == (3, 3, 3))
    assert 180 < n < 220                      # área = 200
    assert px(fb, 3, 3) == (3, 3, 3) and px(fb, 20, 20) == (0, 0, 0)
    fb = Framebuffer(40, 40); fb.color = (4, 4, 4)
    fb.circle_f(20, 20, 10)
    n = sum(1 for x in range(40) for y in range(40) if px(fb, x, y) == (4, 4, 4))
    assert 270 < n < 330                       # ~ π·10² (polígono)
    assert px(fb, 20, 20) == (4, 4, 4) and px(fb, 2, 2) == (0, 0, 0)


def test_circles_are_polygons_and_segment_rule():
    assert circle_segments(2) == 16 and circle_segments(15) == 32
    for r in range(1, 200):
        n = circle_segments(r)
        assert n % 4 == 0 and n >= 16


def test_text_cells_and_lowercase_as_uppercase():
    fb = Framebuffer(30, 10); fb.color = (8, 8, 8)
    fb.text(0, 0, "Ab")
    fb2 = Framebuffer(30, 10); fb2.color = (8, 8, 8)
    fb2.text(0, 0, "AB")
    assert fb.px == fb2.px
    lit_cols = {x for x in range(30) for y in range(10) if px(fb, x, y) == (8, 8, 8)}
    assert max(lit_cols) <= 8 and min(lit_cols) >= 0       # 2 caracteres = 10 px de célula
    assert all(len(r) == 4 for ch in GLYPHS for r in glyph(ch))
    assert glyph("ç") == glyph("?")                  # caractere sem glifo -> '?'


def test_text_position_is_exact_top_left():
    fb = Framebuffer(30, 12); fb.color = (8, 8, 8)
    fb.text(7, 3, "A")
    xs = [x for x in range(30) for y in range(12) if px(fb, x, y) == (8, 8, 8)]
    ys = [y for x in range(30) for y in range(12) if px(fb, x, y) == (8, 8, 8)]
    assert min(xs) == 7 and min(ys) == 3 and max(ys) == 7   # glifo 5 de altura


def test_calibration_script_runs_under_game_rules_and_renders():
    code = (Path(__file__).resolve().parent.parent / "docs" / "calibracao" / "calibration.lua").read_text(encoding="utf-8")
    calls, _ = run_lua(code, {}, 288, 160)
    assert calls and calls[0][0] in ("setColor", "drawClear")
    data, w, h = render(calls, 288, 160)
    assert (w, h) == (288, 160) and len(data) == 288 * 160 * 4
    assert any(data[i:i + 3] != b"\x00\x00\x00" for i in range(0, len(data), 4))


def _circle_pixels(size, fill=None):
    obj = {"kind": "circle", "x": 1, "y": 1, "w": size, "h": size, "color": "#FFFFFF", "stroke": "#FFFFFF", "fill": fill}
    data, w, h = render(draw_calls([obj]), size + 2, size + 2)
    fb = Framebuffer(size + 2, size + 2); fb.px[:] = data
    return fb, {(x, y) for x in range(size + 2) for y in range(size + 2) if fb.get_pixel(x, y) == (255, 255, 255)}


@pytest.mark.parametrize("size", [8, 15, 16, 24, 30, 31, 48])
def test_circle_outline_fits_box_exactly_and_is_symmetric(size):
    fb, lit = _circle_pixels(size)
    assert (min(x for x, _ in lit), max(x for x, _ in lit)) == (1, size)      # largura exata = size
    assert (min(y for _, y in lit), max(y for _, y in lit)) == (1, size)
    flip_x = {(size + 1 - x, y) for x, y in lit}
    flip_y = {(x, size + 1 - y) for x, y in lit}
    # simétrico (empates do Bresenham em linhas espelhadas podem trocar poucos pixels)
    assert len(lit & flip_x) / len(lit) >= 0.75 and len(lit & flip_y) / len(lit) >= 0.75


def test_filled_circle_stays_inside_outline_and_is_symmetric():
    fb, lit = _circle_pixels(30, fill="#808080")
    grey = {(x, y) for x in range(32) for y in range(32) if fb.get_pixel(x, y) == (128, 128, 128)}
    assert grey and all(1 <= x <= 30 and 1 <= y <= 30 for x, y in grey)
    assert grey == {(31 - x, y) for x, y in grey} == {(x, 31 - y) for x, y in grey}
    # sem buracos escuros dentro do disco (a linha do contorno cobre a fronteira)
    cx = cy = 15.5
    holes = [(x, y) for x in range(1, 31) for y in range(1, 31)
             if (x + .5 - 16) ** 2 + (y + .5 - 16) ** 2 < 13 ** 2 and fb.get_pixel(x, y) == (0, 0, 0)]
    assert holes == []
