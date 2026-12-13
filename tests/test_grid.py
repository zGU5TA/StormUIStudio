"""Grade configurável: espaçamento, exibir x encaixar, zoom, Alt, persistência."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "storm_ui_studio"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from geometry import (GRID_CHOICES, normalize_grid, visible_grid_step, snap_value, snap_drag_delta,  # noqa: E402
                      resize_rect, initial_object_bounds)

# ------------------------------------------------------------ puros
def test_choices_and_normalize():
    assert GRID_CHOICES == (1, 2, 4, 8, 16, 32)
    assert normalize_grid(5) == 5 and normalize_grid("12") == 12 and normalize_grid(7.6) == 8
    for bad in (0, -3, 999, "abc", None, float("nan"), float("inf")):
        assert normalize_grid(bad) == 8


@pytest.mark.parametrize("grid", [1, 2, 3, 4, 5, 8, 16, 32, 100])
def test_snap_and_resize_use_given_grid(grid):
    assert snap_value(37.4, grid) % grid == 0
    dx, dy = snap_drag_delta(10, 10, 13.3, 21.7, True, grid)
    assert (10 + dx) % grid == 0 and (10 + dy) % grid == 0
    x, y, w, h = resize_rect((16, 16, 48, 24), "se", 13, 7, snap=True, grid=grid)
    assert (x + w) % grid == 0 and (y + h) % grid == 0 and (x, y) == (16, 16)
    x, y, w, h = initial_object_bounds(20, 20, 288, 160, snap=True, grid=grid)
    assert x % grid == 0 and y % grid == 0


def test_free_mode_ignores_grid():
    assert snap_drag_delta(10, 10, 13.3, 21.7, False, 32) == (13.3, 21.7)


def test_visible_step_adapts_to_zoom_but_logical_grid_unchanged():
    assert visible_grid_step(8, 2) == 8                 # 16 px na tela: ok
    assert visible_grid_step(1, 2) == 4                 # 1 px -> 2 px na tela: junta demais -> 4 (8 px)
    assert visible_grid_step(1, 12) == 1
    assert visible_grid_step(1, 0.35) == 32             # afastado: poucas linhas
    s = visible_grid_step(3, 1)
    assert s % 3 == 0 and s * 1 >= 6                    # sempre múltiplo do espaçamento lógico
    for g in (1, 2, 4, 8, 16, 32, 5):
        for z in (0.35, 0.5, 1, 2, 4, 12):
            step = visible_grid_step(g, z)
            assert step % g == 0 and step * z >= 6
            assert 288 / step < 1000                    # nunca linhas demais


# ------------------------------------------------------------ GUI
pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPoint  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from test_gui import win, vp, drag, add_rect, geom, qapp  # noqa: E402,F401
import main as app_main  # noqa: E402


def center_drag(win, item, dx, dy):
    x, y, w, h = geom(item)
    c = vp(win, x + w / 2, y + h / 2)
    scale = win.view.transform().m11()
    drag(win, c, c + QPoint(round(dx * scale), round(dy * scale)))


@pytest.mark.parametrize("grid", [1, 2, 4, 8, 16, 32, 5])
def test_move_snaps_to_each_spacing(win, grid):
    win.set_grid_size(grid)
    item = add_rect(win, 16, 16)
    center_drag(win, item, 37, 21)
    x, y = item.pos().x(), item.pos().y()
    assert x % grid == 0 and y % grid == 0 and (x, y) != (16, 16)


@pytest.mark.parametrize("zoom", [1.0, 2.0, 4.0, 8.0])
def test_move_snap_independent_of_zoom(win, zoom):
    win.set_grid_size(4)
    item = add_rect(win, 16, 16)
    win.view.resetTransform(); win.view.scale(zoom, zoom)
    win.view.centerOn(80, 80)
    QApplication.processEvents()
    x0, y0, w, h = geom(item)
    c = vp(win, x0 + w / 2, y0 + h / 2)
    if not win.view.viewport().rect().contains(c):
        pytest.skip("fora da janela offscreen neste zoom")
    drag(win, c, c + QPoint(round(13 * zoom), round(7 * zoom)))
    assert item.pos().x() % 4 == 0 and item.pos().y() % 4 == 0
    assert (item.pos().x(), item.pos().y()) != (16, 16)


def test_resize_uses_spacing(win):
    win.set_grid_size(4)
    item = add_rect(win, 16, 16, 48, 24)
    p = vp(win, 64, 40)
    scale = win.view.transform().m11()
    drag(win, p, p + QPoint(round(13 * scale), round(6 * scale)))
    x, y, w, h = geom(item)
    assert (x + w) % 4 == 0 and (y + h) % 4 == 0 and (x, y) == (16, 16)


def test_creation_uses_spacing(win):
    win.set_grid_size(32)
    item = win.scene.add_object("rect")
    assert item.pos().x() % 32 == 0 and item.pos().y() % 32 == 0


def test_show_and_snap_are_independent(win):
    img_on = win.view.viewport().grab().toImage()
    win.grid_action.trigger()                       # esconde grade, encaixe segue ligado
    assert win.scene.grid_enabled is False and win.snap_enabled is True
    item = add_rect(win, 16, 16)
    center_drag(win, item, 37, 21)
    assert item.pos().x() % 8 == 0 and item.pos().y() % 8 == 0     # grade invisível + encaixe
    img_off = win.view.viewport().grab().toImage()
    assert img_on != img_off                                       # a grade realmente sumiu
    win.grid_action.trigger()                       # mostra de novo
    win.snap_action.trigger()                       # encaixe desligado, grade visível
    assert win.scene.grid_enabled is True and win.snap_enabled is False
    center_drag(win, item, 5, 3)
    assert (item.pos().x() % 8 != 0) or (item.pos().y() % 8 != 0)  # livre com grade visível


def test_alt_moves_freely_without_changing_setting(win, monkeypatch):
    item = add_rect(win, 16, 16)
    monkeypatch.setattr(app_main.QApplication, "keyboardModifiers",
                        staticmethod(lambda: app_main.Qt.KeyboardModifier.AltModifier))
    center_drag(win, item, 13, 7)
    assert win.snap_enabled is True
    assert (item.pos().x() % 8 != 0) or (item.pos().y() % 8 != 0)
    monkeypatch.undo()
    assert win.view.effective_snap() is True


def test_changing_spacing_does_not_move_existing_objects_or_pollute_history(win):
    item = add_rect(win, 13, 11)
    n = len(win.history)
    win.set_grid_size(32)
    win.set_grid_size(1)
    assert (item.pos().x(), item.pos().y()) == (13, 11)
    assert len(win.history) == n
    assert "grid" not in win.project_data()
    win.undo(); win.redo()
    assert win.scene.grid_size == 1                 # desfazer não mexe na interface


def test_custom_spacing_combo_and_labels(win):
    win.set_grid_size(6)
    assert win.scene.grid_size == 6
    assert "6 px" in win.snap_action.text()
    assert "personalizada" in win.grid_combo.itemText(win.grid_combo.count() - 1)
    win.set_grid_size(16)
    assert win.grid_combo.currentData() == 16
    win.set_grid_size(-5)                            # inválido -> padrão
    assert win.scene.grid_size == 8


def test_settings_persist_between_sessions(win, tmp_path):
    win.settings_path = tmp_path / "prefs.ini"
    win.persist_settings = True
    win.set_grid_size(16)
    win.grid_action.trigger()
    win.snap_action.trigger()
    other = app_main.MainWindow()
    other.settings_path = tmp_path / "prefs.ini"
    other.load_view_settings()
    assert other.scene.grid_size == 16 and other.scene.grid_enabled is False and other.snap_enabled is False
    assert other.grid_action.isChecked() is False and other.snap_action.isChecked() is False
    assert other.grid_combo.currentData() == 16
    # arquivo corrompido -> padrões
    (tmp_path / "bad.ini").write_text("[grid]\nsize=abc\nshow=maybe\n", encoding="utf-8")
    third = app_main.MainWindow()
    third.settings_path = tmp_path / "bad.ini"
    third.load_view_settings()
    assert third.scene.grid_size == 8
