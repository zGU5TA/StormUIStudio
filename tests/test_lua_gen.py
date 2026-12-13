"""Testes do gerador de Lua: o código é EXECUTADO (lupa) sob as regras do Stormworks."""
import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "storm_ui_studio"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lua_harness import run_lua  # noqa: E402
from lua_gen import compile_lua, lua_num, lua_str  # noqa: E402
from components import fraction, merged_extra, value_label, text_size, GAUGE_SEGMENTS  # noqa: E402


def progress(x=16, y=16, w=64, h=16, ch=1, vmin=0, vmax=100, orient="horizontal",
             color="#FF0000", stroke="#00FF00", fill="#0000FF"):
    return {"kind": "progress", "x": x, "y": y, "w": w, "h": h, "channel": ch, "color": color,
            "stroke": stroke, "fill": fill, "layer": "P",
            "extra": {"min": vmin, "max": vmax, "preview": 50, "orientation": orient}}


def gauge(x=100, y=40, w=48, h=48, ch=1, vmin=0, vmax=100, thickness=4, color="#FF0000", fill="#0000FF"):
    return {"kind": "gauge", "x": x, "y": y, "w": w, "h": h, "channel": ch, "color": color,
            "stroke": None, "fill": fill, "layer": "G",
            "extra": {"min": vmin, "max": vmax, "preview": 50, "thickness": thickness}}


def calls_named(calls, name):
    return [c for c in calls if c[0] == name]


# ------------------------------------------------------------ infraestrutura
def test_harness_rejects_screen_in_ontick_and_input_in_ondraw():
    with pytest.raises(Exception, match="fora de onDraw"):
        run_lua("function onTick() screen.drawClear() end function onDraw() end")
    with pytest.raises(Exception, match="fora de onTick"):
        run_lua("function onTick() end function onDraw() local a = input.getNumber(1) end")
    with pytest.raises(Exception, match="global indisponível"):
        run_lua("function onTick() end function onDraw() io.write('x') end")


def test_helpers():
    assert lua_num(3) == "3" and lua_num(3.0) == "3" and lua_num(2.5) == "2.5" and lua_num(1 / 3) == "0.33"
    assert lua_str('a"b\\c\nd') == '"a\\"b\\\\c d"'


# ------------------------------------------------------------------- básicos
def test_empty_project_runs():
    code, channels = compile_lua([])
    calls, reads = run_lua(code)
    assert channels == [] and reads == []
    assert calls[0] == ["setColor", 0, 0, 0] and calls[1] == ["drawClear"]


def test_text_sets_its_color_before_drawing():
    code, _ = compile_lua([{"kind": "text", "x": 10, "y": 20, "text": 'Oi "mundo"', "color": "#FF8000"}])
    calls, _ = run_lua(code)
    i = [c[0] for c in calls].index("drawText")
    assert calls[i] == ["drawText", 10, 20, 'Oi "mundo"']
    assert calls[i - 1] == ["setColor", 255, 128, 0]


def test_value_formats_decimals_and_suffix():
    obj = {"kind": "value", "x": 4, "y": 4, "text": "VEL", "color": "#69D9F4", "channel": 3,
           "extra": {"decimals": 2, "suffix": " km/h"}}
    code, channels = compile_lua([obj])
    calls, reads = run_lua(code, {3: 3.14159})
    assert channels == [3] and reads == [3]
    assert calls_named(calls, "drawText")[0][3] == "VEL: 3.14 km/h"


def test_value_preview_text_matches_lua_output_with_zero():
    obj = {"kind": "value", "x": 0, "y": 0, "text": "RPM", "color": "#FFFFFF", "channel": 1,
           "extra": {"decimals": 1, "suffix": "%"}}
    calls, _ = run_lua(compile_lua([obj])[0], {1: 0})
    assert calls_named(calls, "drawText")[0][3] == value_label("RPM", obj["extra"])


def test_value_custom_separator_digits_and_alignment_in_lua():
    objs = [
        {"kind": "value", "x": 10, "y": 0, "text": "", "color": "#FFFFFF", "channel": 1,
         "extra": {"decimals": 0, "digits": 3, "separator": ": ", "suffix": "", "align": "left", "preview": 5}},
        {"kind": "value", "x": 20, "y": 8, "text": "SPD", "color": "#FFFFFF", "channel": 2,
         "extra": {"decimals": 0, "digits": 0, "separator": " ", "suffix": "", "align": "center", "preview": 99}},
        {"kind": "value", "x": 30, "y": 16, "text": "", "color": "#FFFFFF", "channel": 2,
         "extra": {"decimals": 0, "digits": 0, "separator": ": ", "suffix": "", "align": "right", "preview": 99}},
    ]
    calls, _ = run_lua(compile_lua(objs)[0], {1: 5, 2: 100})
    texts = calls_named(calls, "drawText")
    assert texts[0] == ["drawText", 10, 0, "005"]
    assert texts[1][3] == "SPD 100"
    assert texts[2] == ["drawText", 25, 16, "100"]


def test_text_size_matches_game_cell():
    assert text_size("ABCD") == (20, 5) and text_size("") == (5, 5)


def test_rect_outline_uses_w_minus_1_so_it_covers_exactly_w_by_h():
    """drawRect desenha (w+1)×(h+1) px (convenção a validar): o gerador compensa."""
    obj = {"kind": "rect", "x": 8, "y": 8, "w": 16, "h": 8, "color": "#FFFFFF", "stroke": "#FFFFFF", "fill": None}
    calls, _ = run_lua(compile_lua([obj])[0])
    assert ["drawRect", 8, 8, 15, 7] in calls


def test_shapes_and_line_still_work():
    objs = [{"kind": "rect", "x": 8, "y": 8, "w": 16, "h": 8, "color": "#112233", "stroke": "#112233", "fill": "#445566"},
            {"kind": "circle", "x": 40, "y": 8, "w": 24, "h": 24, "color": "#112233", "stroke": "#112233", "fill": None},
            {"kind": "line", "x": 4, "y": 4, "x2": 10, "y2": 6, "color": "#FFFFFF", "stroke": "#FFFFFF"}]
    calls, _ = run_lua(compile_lua(objs)[0])
    assert ["drawRectF", 8, 8, 16, 8] in calls and ["drawRect", 8, 8, 15, 7] in calls
    assert ["drawCircle", 51.5, 19.5, 11.5] in calls and not calls_named(calls, "drawCircleF")
    assert ["drawLine", 4, 4, 14, 10] in calls


# ----------------------------------------------------------- barra de progresso
@pytest.mark.parametrize("value,expected_w", [(0, 0), (50, 32), (25, 16), (100, 64), (150, 64), (-20, 0)])
def test_progress_horizontal_bar_width(value, expected_w):
    code, _ = compile_lua([progress(ch=2)])
    calls, reads = run_lua(code, {2: value})
    assert reads == [2]
    # a barra é o drawRectF logo depois de setColor(cor da barra = vermelho)
    i = calls.index(["setColor", 255, 0, 0])
    bar = calls[i + 1]
    if expected_w == 0:
        assert bar[0] != "drawRectF"          # nada desenhado com a cor da barra
    else:
        assert bar == ["drawRectF", 16, 16, expected_w, 16]
    # fundo (cheio) e borda sempre presentes
    assert ["drawRectF", 16, 16, 64, 16] in calls and ["drawRect", 16, 16, 63, 15] in calls


def test_progress_colors_background_bar_border():
    calls, _ = run_lua(compile_lua([progress()])[0], {1: 50})
    seq = [c for c in calls if c[0] in ("setColor", "drawRectF", "drawRect")][1:]  # após o setColor do clear
    assert seq[0] == ["setColor", 0, 0, 255] and seq[1][0] == "drawRectF"          # fundo azul
    assert seq[2] == ["setColor", 255, 0, 0] and seq[3] == ["drawRectF", 16, 16, 32, 16]  # barra vermelha
    assert seq[4] == ["setColor", 0, 255, 0] and seq[5] == ["drawRect", 16, 16, 63, 15]   # borda verde


def test_progress_vertical_grows_from_bottom():
    calls, _ = run_lua(compile_lua([progress(w=16, h=40, orient="vertical", y=10)])[0], {1: 25})
    assert ["drawRectF", 16, 40, 16, 10] in calls   # 25% de 40 = 10, base em y=50


def test_progress_custom_range_and_degenerate_range():
    calls, _ = run_lua(compile_lua([progress(vmin=-50, vmax=50)])[0], {1: 0})
    assert ["drawRectF", 16, 16, 32, 16] in calls
    calls, _ = run_lua(compile_lua([progress(vmin=10, vmax=10)])[0], {1: 10})   # min == max: não quebra
    assert not [c for c in calls if c[0] == "drawRectF" and c[3] not in (64,)]


def test_progress_without_background():
    calls, _ = run_lua(compile_lua([progress(fill=None)])[0], {1: 50})
    assert ["drawRectF", 16, 16, 64, 16] not in calls


# ------------------------------------------------------------ medidor circular
def tri_points(call):
    return [(call[i], call[i + 1]) for i in range(1, 7, 2)]


def test_gauge_empty_full_and_half():
    g = gauge()
    code, channels = compile_lua([g])
    assert channels == [1]
    n_track = 2 * GAUGE_SEGMENTS
    for value, expected in [(0, n_track), (100, 2 * n_track), (50, n_track + 2 * 16)]:
        calls, _ = run_lua(code, {1: value})
        assert len(calls_named(calls, "drawTriangleF")) == expected, value
    # fora da faixa: limitado
    calls, _ = run_lua(code, {1: 999})
    assert len(calls_named(calls, "drawTriangleF")) == 2 * n_track


def test_gauge_geometry_ring_and_angles():
    g = gauge(x=100, y=40, w=48, h=48, thickness=4)
    calls, _ = run_lua(compile_lua([g])[0], {1: 100})
    cx, cy, r, t = 124, 64, 24, 4
    tris = calls_named(calls, "drawTriangleF")
    for c in tris:
        for px, py in tri_points(c):
            d = math.hypot(px - cx, py - cy)
            assert r - t - 1e-6 <= d <= r + 1e-6
            assert 100 <= px <= 148 and 40 <= py <= 88
    # primeiro vértice do arco: 135° (embaixo à esquerda, y para baixo)
    px, py = tri_points(tris[0])[0]
    ang = math.degrees(math.atan2(py - cy, px - cx)) % 360
    assert ang == pytest.approx(135, abs=0.1)
    # último ponto do arco cheio: 405° = 45° (embaixo à direita)
    px, py = tri_points(tris[-1])[1]
    ang = math.degrees(math.atan2(py - cy, px - cx)) % 360
    assert ang == pytest.approx(45, abs=0.1)


def test_gauge_non_square_uses_smaller_side_centered():
    g = gauge(x=0, y=0, w=80, h=40)
    calls, _ = run_lua(compile_lua([g])[0], {1: 100})
    for c in calls_named(calls, "drawTriangleF"):
        for px, py in tri_points(c):
            assert math.hypot(px - 40, py - 20) <= 20 + 1e-6


def test_gauge_without_track_and_colors():
    code, _ = compile_lua([gauge(fill=None)])
    calls, _ = run_lua(code, {1: 0})
    assert not calls_named(calls, "drawTriangleF")
    calls, _ = run_lua(code, {1: 50})
    assert calls_named(calls, "setColor")[-1] == ["setColor", 255, 0, 0]


def test_gauge_range_and_degenerate():
    code, _ = compile_lua([gauge(vmin=-100, vmax=100, fill=None)])
    calls, _ = run_lua(code, {1: 0})
    assert len(calls_named(calls, "drawTriangleF")) == 2 * 16
    code, _ = compile_lua([gauge(vmin=5, vmax=5, fill=None)])
    calls, _ = run_lua(code, {1: 5})
    assert not calls_named(calls, "drawTriangleF")


# ------------------------------------------------------ canais e integração
def test_only_used_channels_are_read_and_shared_channel_read_once():
    objs = [progress(ch=7), gauge(ch=7), {"kind": "value", "x": 0, "y": 0, "text": "A", "color": "#FFFFFF",
                                         "channel": 12, "extra": {"decimals": 0, "suffix": ""}}]
    code, channels = compile_lua(objs)
    _, reads = run_lua(code, {7: 10, 12: 5})
    assert channels == [7, 12] and reads == [7, 12]


def test_helpers_only_emitted_when_needed():
    assert "local function pct" not in compile_lua([{"kind": "text", "x": 0, "y": 0, "text": "a"}])[0]
    code = compile_lua([progress()])[0]
    assert "local function pct" in code and "local function arc" not in code
    assert "local function arc" in compile_lua([gauge()])[0]


def test_python_fraction_matches_lua_pct():
    code, _ = compile_lua([gauge(vmin=-20, vmax=80, fill=None)])
    for v in (-50, -20, 0, 13.7, 30, 80, 200):
        calls, _ = run_lua(code, {1: v})
        n_tri = len(calls_named(calls, "drawTriangleF"))
        p = fraction(v, -20, 80)
        expected = 0 if p <= 0 else 2 * max(1, math.ceil(GAUGE_SEGMENTS * p))
        assert n_tri == expected, v


def test_full_screen_mix_runs_within_limit():
    objs = [progress(y=8 + 20 * i, ch=i + 1) for i in range(6)] + [gauge(x=200, ch=9)] + \
           [{"kind": "value", "x": 2, "y": 2, "text": "T", "color": "#FFFFFF", "channel": 20,
             "extra": {"decimals": 1, "suffix": "u"}}]
    code, channels = compile_lua(objs)
    assert len(code) < 8192
    calls, reads = run_lua(code, {c: 50 for c in channels})
    assert reads == channels


def test_legacy_project_objects_without_extra_still_compile():
    legacy = [{"kind": "value", "x": 12, "y": 30, "text": "VALUE", "color": "#69D9F4", "channel": 1, "font_size": 12},
              {"kind": "text", "x": 12, "y": 12, "text": "TEXT", "color": "#EAF2F5", "font_size": 8}]
    calls, _ = run_lua(compile_lua(legacy)[0], {1: 2})
    assert sorted(c[3] for c in calls_named(calls, "drawText")) == ["TEXT", "VALUE: 2.0"]
    assert merged_extra("progress", None)["orientation"] == "horizontal"
