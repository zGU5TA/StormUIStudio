"""Testes da lógica pura (sem Qt). Execute com:  py -m pytest tests -v"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "storm_ui_studio"))

from geometry import (  # noqa: E402
    GRID_SIZE, snap_value, snap_point, snap_drag_delta, resize_rect,
    format_resolution,
    parse_resolution, resolution_from_project, fit_zoom,
    initial_object_bounds,
)


# ----------------------------------------------------------------- encaixe
def test_grid_is_8():
    assert GRID_SIZE == 8


@pytest.mark.parametrize("value,expected", [
    (0, 0), (3, 0), (4, 8), (7, 8), (8, 8), (11, 8), (12, 16), (20, 24),
    (-3, 0), (-4, 0), (-5, -8), (-12, -8), (287, 288), (159.4, 160),
])
def test_snap_value(value, expected):
    assert snap_value(value) == expected


def test_snap_point_disabled_is_free():
    assert snap_point(13.37, 5.5, enabled=False) == (13.37, 5.5)
    assert snap_point(13.37, 5.5, enabled=True) == (16, 8)


def test_drag_delta_snaps_anchor_onto_grid():
    dx, dy = snap_drag_delta(20, 20, 3, 5, enabled=True)
    assert (20 + dx, 20 + dy) == (24, 24)


def test_drag_delta_disabled_is_free():
    assert snap_drag_delta(20, 20, 3.3, 5.1, enabled=False) == (3.3, 5.1)


def test_drag_never_gets_stuck_and_always_on_grid():
    """Simula um arraste de 0,5 px por evento: a posição tem de avançar
    (sem travar) e estar sempre em múltiplos de 8."""
    origin = 20
    positions = []
    for step in range(0, 121):
        dx, _ = snap_drag_delta(origin, 0, step * 0.5, 0, enabled=True)
        positions.append(origin + dx)
    assert all(p % 8 == 0 for p in positions)
    assert positions == sorted(positions)
    assert positions[0] == 24 and positions[-1] == 80  # 20 + 60 = 80


def test_group_drag_keeps_relative_offsets():
    dx, dy = snap_drag_delta(20, 20, 3, 3, enabled=True)
    other = (30 + dx, 41 + dy)
    assert (other[0] - (20 + dx), other[1] - (20 + dy)) == (10, 21)


# ------------------------------------------------------ redimensionamento
RECT = (16, 16, 48, 24)  # esquerda 16, topo 16, direita 64, base 40


def test_resize_se_snaps_dragged_edges_only():
    x, y, w, h = resize_rect(RECT, "se", 13, 6)
    assert (x, y) == (16, 16)              # canto oposto fixo
    assert (x + w, y + h) == (80, 48)      # 77 -> 80 ; 46 -> 48


def test_resize_nw_keeps_opposite_corner_fixed():
    x, y, w, h = resize_rect(RECT, "nw", -10, -9)
    assert (x + w, y + h) == (64, 40)      # canto SE não se move
    assert (x, y) == (8, 8)                # 6 -> 8 ; 7 -> 8
    assert x % 8 == 0 and y % 8 == 0


def test_resize_ne_and_sw():
    # ne: borda direita 64+9=73 -> 72 ; topo 16-5=11 -> 8 ; esquerda/base fixas
    assert resize_rect(RECT, "ne", 9, -5) == (16, 8, 56, 32)
    # sw: borda esquerda 16-8=8 ; base 40+8=48 ; direita/topo fixos
    assert resize_rect(RECT, "sw", -8, 8) == (8, 16, 56, 32)


def test_resize_min_size_with_snap_is_one_grid_cell():
    x, y, w, h = resize_rect(RECT, "se", -500, -500)
    assert (w, h) == (8, 8) and (x, y) == (16, 16)
    x, y, w, h = resize_rect(RECT, "nw", 500, 500)
    assert (w, h) == (8, 8) and (x + w, y + h) == (64, 40)


def test_resize_cannot_flip_over_opposite_edge():
    for handle in ("nw", "ne", "sw", "se"):
        x, y, w, h = resize_rect(RECT, handle, 1000, 1000)
        assert w > 0 and h > 0
        x, y, w, h = resize_rect(RECT, handle, -1000, -1000)
        assert w > 0 and h > 0


def test_resize_without_snap_is_free_and_min_one():
    x, y, w, h = resize_rect(RECT, "se", 13.25, 6.5, snap=False)
    assert (x, y, w, h) == (16, 16, 61.25, 30.5)
    x, y, w, h = resize_rect(RECT, "se", -500, -500, snap=False)
    assert (w, h) == (1, 1)


def test_resize_unaligned_origin_keeps_anchor_unsnapped():
    rect = (13, 13, 30, 30)  # fora da grade (projeto antigo)
    x, y, w, h = resize_rect(rect, "se", 10, 10)
    assert (x, y) == (13, 13)                 # âncora intacta
    assert (x + w) % 8 == 0 and (y + h) % 8 == 0


def test_resize_invalid_handle():
    with pytest.raises(ValueError):
        resize_rect(RECT, "n", 1, 1)


# -------------------------------------------------------------- resolução
@pytest.mark.parametrize("text,expected", [
    ("288 × 160", (288, 160)), ("288x160", (288, 160)), ("  32 X 64 ", (32, 64)),
    ("96×96", (96, 96)), ((64, 32), (64, 32)), ([160, 96], (160, 96)),
])
def test_parse_resolution_ok(text, expected):
    assert parse_resolution(text) == expected


@pytest.mark.parametrize("bad", ["", "abc", "288", "0 × 10", "10 × 0", "5000 × 5000", None, "-3 × 4"])
def test_parse_resolution_bad(bad):
    with pytest.raises(ValueError):
        parse_resolution(bad)


def test_format_roundtrip_matches_combo_text():
    assert format_resolution(288, 160) == "288 × 160"
    assert parse_resolution(format_resolution(64, 96)) == (64, 96)


def test_resolution_from_project_variants():
    assert resolution_from_project({"width": 64, "height": 96, "resolution": "288 × 160"}) == (64, 96, "size")
    assert resolution_from_project({"resolution": "96 × 96"}) == (96, 96, "text")   # projetos v0.4 (version 2)
    assert resolution_from_project({"resolution": "lixo"}) == (288, 160, "default")
    assert resolution_from_project({"width": "x", "height": 3, "resolution": "32 × 32"}) == (32, 32, "text")
    assert resolution_from_project({}) == (288, 160, "default")


def test_open_old_v04_project_restores_resolution():
    legacy = {"format": "storm-ui-studio", "version": 2, "resolution": "64 × 96",
              "objects": [{"kind": "rect", "x": 8, "y": 8, "w": 16, "h": 16}]}
    assert resolution_from_project(legacy)[:2] == (64, 96)


# -------------------------------------------------------------------- zoom
def test_fit_zoom_integer_and_limits():
    assert fit_zoom(800, 600, 288, 160) == 2          # 768/288=2.66 -> 2
    assert fit_zoom(800, 600, 32, 32) == 12           # teto
    assert fit_zoom(0, 0, 288, 160) == 2.0            # view ainda sem tamanho
    # view menor que o monitor: zoom fracionário (268/288), nunca abaixo do piso
    assert fit_zoom(300, 200, 288, 160) == pytest.approx(268 / 288)
    assert fit_zoom(60, 60, 288, 160) == 0.35


# ---------------------------------------------------- colocação inicial
@pytest.mark.parametrize("dw,dh,sw,sh,square", [
    (24, 24, 32, 32, True),     # círculo em 32×32
    (48, 24, 32, 32, False),    # retângulo maior que 32×32
    (48, 48, 32, 32, True),     # medidor maior que 32×32
    (64, 16, 32, 64, False),    # barra maior que largura 32×64
    (48, 48, 32, 64, True),     # medidor quadrado em 32×64
    (40, 0, 32, 32, False),     # linha maior que 32×32
    (24, 24, 288, 160, True),   # monitor padrão
])
@pytest.mark.parametrize("snap", [True, False])
def test_initial_object_bounds_always_fits_inside_monitor(dw, dh, sw, sh, square, snap):
    x, y, w, h = initial_object_bounds(dw, dh, sw, sh, snap=snap, square=square)
    assert 0 <= x and x + w <= sw
    assert 0 <= y and y + h <= sh
    if square and w > 0 and h > 0:
        assert w == h
    if snap:
        assert x % GRID_SIZE == 0 and y % GRID_SIZE == 0


def test_initial_object_bounds_wider_than_screen_starts_at_zero():
    x, y, w, h = initial_object_bounds(50, 5, 32, 32, snap=True)
    assert x == 0 and 0 <= y and y + h <= 32
