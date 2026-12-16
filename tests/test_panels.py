"""Painéis modulares (QDockWidget): mover, redimensionar, destacar, abas, ocultar, restaurar, persistir."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "storm_ui_studio"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from test_gui import win, vp, drag, add_rect, geom, qapp  # noqa: E402,F401
import main as app_main  # noqa: E402

L, R = Qt.DockWidgetArea.LeftDockWidgetArea, Qt.DockWidgetArea.RightDockWidgetArea
T, B = Qt.DockWidgetArea.TopDockWidgetArea, Qt.DockWidgetArea.BottomDockWidgetArea
DEFAULT_AREAS = {"tools": L, "monitor": R, "props": R, "layers": R}


def areas(w):
    return {k: w.dockWidgetArea(d) for k, d in w.docks.items()}


def new_window(tmp_path, name="prefs.ini"):
    w = app_main.MainWindow()
    w.settings_path = tmp_path / name
    w.persist_settings = True
    w.show()
    QApplication.processEvents()
    return w


def test_default_layout_structure(win):
    assert set(win.docks) == {"tools", "monitor", "props", "layers"}
    assert win.centralWidget() is win.view
    assert areas(win) == DEFAULT_AREAS
    for key, d in win.docks.items():
        assert d.objectName() == f"dock_{key}" and d.isVisible() and not d.isFloating()
        f = d.features()
        assert f & d.DockWidgetFeature.DockWidgetClosable and f & d.DockWidgetFeature.DockWidgetMovable \
            and f & d.DockWidgetFeature.DockWidgetFloatable
    assert win.view.width() > 400 and win.view.height() > 300


def test_every_panel_can_move_to_every_area(win):
    for key, dock in win.docks.items():
        for area in (L, R, T, B):
            win.addDockWidget(area, dock)
            QApplication.processEvents()
            assert win.dockWidgetArea(dock) == area and dock.isVisible()
    win.restore_default_layout(save=False)
    assert areas(win) == DEFAULT_AREAS


def test_panels_resize_horizontally_and_vertically(win):
    win.resize(1400, 900); QApplication.processEvents()
    win.resizeDocks([win.docks["props"]], [380], Qt.Orientation.Horizontal)
    win.resizeDocks([win.docks["props"], win.docks["layers"]], [500, 200], Qt.Orientation.Vertical)
    QApplication.processEvents()
    assert abs(win.docks["props"].width() - 380) < 25
    assert win.docks["props"].height() > win.docks["layers"].height() + 100


def test_float_and_redock_keeps_content_and_editor_works(win):
    r = add_rect(win, 16, 16)
    win.scene.clearSelection(); r.setSelected(True)
    for dock in win.docks.values():
        dock.setFloating(True)
    QApplication.processEvents()
    assert all(d.isFloating() for d in win.docks.values())
    assert "Rect" in win.layers.item(0).text() or win.layers.count() == 1
    assert win.inspector.x.value() == 16 if hasattr(win.inspector, "x") else True
    c = vp(win, 16 + 24, 16 + 12)
    drag(win, c, c + QPoint(37, 21))                         # a área de edição segue funcionando
    assert r.pos().x() % 8 == 0 and r.pos().x() != 16
    for key, dock in win.docks.items():
        dock.setFloating(False)
        win.addDockWidget(DEFAULT_AREAS[key], dock)
    QApplication.processEvents()
    assert areas(win) == DEFAULT_AREAS and not any(d.isFloating() for d in win.docks.values())
    assert win.layers.count() >= 1 and win.inspector.isVisibleTo(win.docks["props"])


def test_tabs_grouping(win):
    win.tabifyDockWidget(win.docks["props"], win.docks["layers"])
    QApplication.processEvents()
    assert win.docks["layers"] in win.tabifiedDockWidgets(win.docks["props"])
    win.tabifyDockWidget(win.docks["tools"], win.docks["monitor"])
    assert win.docks["monitor"] in win.tabifiedDockWidgets(win.docks["tools"])


def test_hide_and_restore_from_window_menu(win):
    menu = win.window_menu
    titles = [a.text() for a in menu.actions() if a.text()]
    assert titles[:4] == ["Ferramentas", "Monitor", "Propriedades", "Camadas"]
    assert "Restaurar layout padrão" in titles
    act = win.docks["layers"].toggleViewAction()
    assert act.isChecked()
    act.trigger(); QApplication.processEvents()
    assert not win.docks["layers"].isVisible() and not act.isChecked()
    act.trigger(); QApplication.processEvents()
    assert win.docks["layers"].isVisible()
    win.docks["layers"].close(); win.docks["tools"].close()          # botão X do painel
    assert not win.docks["tools"].isVisible()
    win.restore_layout_action.trigger(); QApplication.processEvents()
    assert all(d.isVisible() for d in win.docks.values()) and areas(win) == DEFAULT_AREAS


def test_layout_persists_between_sessions(tmp_path):
    a = new_window(tmp_path)
    a.addDockWidget(L, a.docks["layers"])
    a.docks["tools"].setFloating(True)
    a.docks["monitor"].close()
    a.tabifyDockWidget(a.docks["props"], a.docks["layers"])
    a.resizeDocks([a.docks["props"]], [333], Qt.Orientation.Horizontal)
    QApplication.processEvents()
    expected_areas = areas(a)
    a.close()                                                   # closeEvent salva
    b = new_window(tmp_path)
    assert b.load_layout() is True
    QApplication.processEvents()
    assert areas(b)["layers"] == expected_areas["layers"] and areas(b)["props"] == expected_areas["props"]
    assert b.docks["tools"].isFloating() and not b.docks["monitor"].isVisible()
    assert b.docks["layers"] in b.tabifiedDockWidgets(b.docks["props"]) or \
        b.docks["props"] in b.tabifiedDockWidgets(b.docks["layers"])


def test_autosave_without_closing(tmp_path):
    a = new_window(tmp_path)
    a.docks["monitor"].close()
    a._layout_timer.stop(); a.save_layout()                     # o temporizador de 400 ms chama isto
    assert a._layout_timer is not None
    b = new_window(tmp_path)
    b.load_layout()
    assert not b.docks["monitor"].isVisible()
    a2 = new_window(tmp_path, "auto.ini")
    a2.docks["props"].setFloating(True)
    assert a2._layout_timer.isActive()                          # alteração agenda o salvamento automático


@pytest.mark.parametrize("payload", [None, "version", "garbage"])
def test_incompatible_or_corrupt_layout_falls_back_to_default(tmp_path, payload):
    from PySide6.QtCore import QByteArray, QSettings
    path = tmp_path / "bad.ini"
    st = QSettings(str(path), QSettings.Format.IniFormat)
    if payload == "version":
        st.setValue("layout/version", app_main.LAYOUT_VERSION - 1)
        st.setValue("layout/state", QByteArray(b"whatever"))
    elif payload == "garbage":
        st.setValue("layout/version", app_main.LAYOUT_VERSION)
        st.setValue("layout/state", QByteArray(b"\x00\x01garbage"))
        st.setValue("layout/geometry", QByteArray(b"xx"))
    st.sync()
    w = new_window(tmp_path, "bad.ini")
    w.docks["tools"].setFloating(True)
    assert w.load_layout() is False
    assert areas(w) == DEFAULT_AREAS and all(d.isVisible() and not d.isFloating() for d in w.docks.values())


def test_offscreen_floating_panel_is_rescued(win):
    d = win.docks["props"]
    d.setFloating(True)
    d.move(-9000, -9000)
    QApplication.processEvents()
    assert not any(d.frameGeometry().intersects(s.availableGeometry()) for s in QApplication.screens())
    win.rescue_docks()
    QApplication.processEvents()
    assert any(d.frameGeometry().intersects(s.availableGeometry()) for s in QApplication.screens())


def test_editor_area_never_collapses(win):
    win.resize(500, 400); QApplication.processEvents()
    assert win.view.width() >= win.view.minimumWidth() and win.view.height() >= win.view.minimumHeight()
    for d in win.docks.values():
        win.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, d)
    QApplication.processEvents()
    assert win.view.width() >= 300


def test_grid_and_project_state_unaffected_by_layout_changes(win):
    r = add_rect(win, 16, 16)
    win.set_grid_size(4)
    before = win.project_data()
    win.docks["props"].setFloating(True); win.docks["layers"].close(); win.restore_default_layout(save=False)
    assert win.project_data() == before and win.scene.grid_size == 4
    assert "layout" not in before


def test_tools_column_is_narrow_and_buttons_fill_it(win):
    """Sem espaço lateral sobrando: a coluna esquerda tem só a largura dos botões + título vertical."""
    d = win.docks["tools"]
    assert d.features() & app_main.QDockWidget.DockWidgetFeature.DockWidgetVerticalTitleBar
    assert d.width() <= 90, d.width()
    assert d.width() >= win.tool_buttons["text"].width()
    assert win.centralWidget().width() > 0


def test_tools_flow_horizontally_when_docked_on_top_or_bottom(win):
    for area, horizontal in ((T, True), (B, True), (R, False), (L, False)):
        win.addDockWidget(area, win.docks["tools"])
        QApplication.processEvents()
        ys = {b.mapTo(win.tools_widget, b.rect().topLeft()).y() for b in win.tool_buttons.values()}
        xs = {b.mapTo(win.tools_widget, b.rect().topLeft()).x() for b in win.tool_buttons.values()}
        assert (len(ys) == 1) if horizontal else (len(xs) == 1), area
        assert win.tools_widget.height() <= 60 if horizontal else win.tools_widget.width() <= 60
        shapes = {s.frameShape() for s in win._tool_seps}
        assert shapes == {app_main.QFrame.Shape.VLine if horizontal else app_main.QFrame.Shape.HLine}
