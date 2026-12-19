"""Equivalência com o jogo: a tela `calibration_v2.lua` capturada no Stormworks v1.15.33 (print retificado
por homografia a partir do contorno vermelho, amostrado no centro de cada pixel; ver docs/calibracao).

Retângulos, réguas, linhas, triângulos e texto têm de bater PIXEL A PIXEL. Os círculos ainda divergem
(o jogo usa polígonos com poucos lados; falta calibrar a regra) e ficam fora da comparação exata —
há um teto de divergência para não piorarem."""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "storm_ui_studio"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lua_harness import run_lua            # noqa: E402
from rasterizer import render              # noqa: E402

CIRCLES = [((14, 54), 1), ((24, 54), 2), ((36, 54), 3), ((52, 54), 5), ((82, 58), 10), ((125, 64), 20),
           ((168, 105), 30), ((14, 90), 1), ((24, 90), 2), ((36, 90), 3), ((52, 90), 5), ((82, 100), 10),
           ((60, 132), 20)]


@pytest.fixture(scope="module")
def captures():
    code = (ROOT / "docs/calibracao/calibration_v2.lua").read_text(encoding="utf-8")
    calls, _ = run_lua(code, {}, 288, 160, 1)
    data, w, h = render(calls, 288, 160)
    studio = np.frombuffer(data, np.uint8).reshape(h, w, 4)[..., :3].max(2) > 40
    game = np.load(ROOT / "tests/data/game_v2_lit.npz")["lit"]
    return studio, game


def circle_mask():
    """Regiões de círculo + os 4 pixels de canto da tela (na foto caem na moldura do monitor)."""
    m = np.zeros((160, 288), bool)
    m[[0, 0, 159, 159], [0, 287, 0, 287]] = True
    for (cx, cy), r in CIRCLES:
        m[max(0, cy - r - 4):cy + r + 5, max(0, cx - r - 4):cx + r + 5] = True
    return m


def test_everything_but_circles_matches_the_game_pixel_for_pixel(captures):
    studio, game = captures
    diff = (studio ^ game) & ~circle_mask()
    ys, xs = np.nonzero(diff)
    assert diff.sum() == 0, [(int(x), int(y)) for x, y in zip(xs, ys)][:20]


def test_each_primitive_family_has_ink_in_the_capture(captures):
    """Garante que o teste acima não passa por estar vazio."""
    studio, game = captures
    for name, (y0, y1, x0, x1) in {"réguas": (0, 8, 0, 288), "retângulos": (10, 34, 10, 95),
                                   "linhas": (8, 42, 98, 195), "triângulos": (8, 62, 205, 288),
                                   "texto": (62, 140, 198, 288)}.items():
        assert game[y0:y1, x0:x1].sum() > 150, name


def test_circles_do_not_get_worse_than_today(captures):
    """Marco atual (círculos ainda aproximados): divergência total conhecida. Reduza este teto quando a
    regra de segmentos do jogo for implementada."""
    studio, game = captures
    diff = ((studio ^ game) & circle_mask()).sum()
    assert diff <= 700, diff
