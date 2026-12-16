"""Testes funcionais da interface (Qt offscreen, mouse simulado).
Execute com:  py -m pytest tests -v     (pulados se PySide6 não estiver instalado)"""
import json
import os
import sys
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "storm_ui_studio"))

from PySide6.QtCore import Qt, QPoint  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import main as app_main  # noqa: E402

ROLE_KIND = app_main.ROLE_KIND
ROLE_EXTRA = app_main.ROLE_EXTRA


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def win(qapp):
    w = app_main.MainWindow()
    w.show()
    qapp.processEvents()
    w.view.fit_screen()
    qapp.processEvents()
    return w


def vp(win, sx, sy):
    """ponto de cena -> ponto no viewport"""
    return win.view.mapFromScene(sx, sy)


def drag(win, p_from, p_to, steps=12):
    v = win.view.viewport()
    QTest.mousePress(v, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p_from)
    for i in range(1, steps + 1):
        x = p_from.x() + (p_to.x() - p_from.x()) * i / steps
        y = p_from.y() + (p_to.y() - p_from.y()) * i / steps
        QTest.mouseMove(v, QPoint(round(x), round(y)))
    QTest.mouseRelease(v, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p_to)
    QApplication.processEvents()


def add_rect(win, x=16, y=16, w=48, h=24):
    item = win.scene.add_object("rect")
    item.setPos(x, y)
    item.setRect(0, 0, w, h)
    QApplication.processEvents()
    return item


def geom(item):
    r = app_main.EditorScene.item_geometry_rect(item)
    return (r.x(), r.y(), r.width(), r.height())


# ------------------------------------------------------------ encaixe
def test_drag_snaps_to_8px(win):
    item = add_rect(win)
    c = vp(win, 16 + 24, 16 + 12)   # centro do retângulo
    drag(win, c, c + QPoint(37, 21))
    x, y = item.pos().x(), item.pos().y()
    assert x % 8 == 0 and y % 8 == 0 and (x, y) != (16, 16)


def test_drag_free_when_snap_off(win):
    win.snap_action.trigger()  # desliga
    assert win.view.snap_enabled is False
    item = add_rect(win)
    c = vp(win, 40, 28)
    drag(win, c, c + QPoint(37, 21))
    assert (item.pos().x() % 8 != 0) or (item.pos().y() % 8 != 0)


def test_click_does_not_move(win):
    item = add_rect(win, 13, 13)
    c = vp(win, 13 + 24, 13 + 12)
    drag(win, c, c, steps=1)
    assert (item.pos().x(), item.pos().y()) == (13, 13)


@pytest.mark.parametrize("handle,corner,delta,fixed", [
    ("se", (64, 40), (13, 6), (16, 16)),
    ("nw", (16, 16), (-10, -9), (64, 40)),
    ("ne", (64, 16), (9, -5), (16, 40)),
    ("sw", (16, 40), (-8, 8), (64, 16)),
])
def test_resize_handles_snap_and_keep_opposite_corner(win, handle, corner, delta, fixed):
    item = add_rect(win)
    assert item.isSelected()
    p = vp(win, *corner)
    scale = win.view.transform().m11()
    drag(win, p, p + QPoint(round(delta[0] * scale), round(delta[1] * scale)))
    x, y, w, h = geom(item)
    # normalizado: rect em (0,0)
    assert (item.rect().x(), item.rect().y()) == (0, 0)
    opp = {"se": (x, y), "nw": (x + w, y + h), "ne": (x, y + h), "sw": (x + w, y)}[handle]
    assert opp == fixed
    moved = {"se": (x + w, y + h), "nw": (x, y), "ne": (x + w, y), "sw": (x, y + h)}[handle]
    assert moved[0] % 8 == 0 and moved[1] % 8 == 0


def test_nw_resize_exports_correct_position(win):
    item = add_rect(win)
    p = vp(win, 16, 16)
    scale = win.view.transform().m11()
    drag(win, p, p + QPoint(round(-8 * scale), round(-8 * scale)))
    objs = win.scene.exportable_items()
    o = [o for o in objs if o["kind"] == "rect"][0]
    assert (o["x"], o["y"], o["w"], o["h"]) == (8, 8, 56, 32)
    code, _ = app_main.compile_lua(objs)
    assert "screen.drawRect(8, 8, 55, 31)" in code


# ---------------------------------------------------------- resolução
@pytest.mark.parametrize("text,wh", [("64 × 64", (64, 64)), ("32 × 32", (32, 32)), ("160 × 96", (160, 96))])
def test_resolution_change_updates_scene_view_and_grid(win, text, wh):
    win.resolution.setCurrentText(text)
    QApplication.processEvents()
    assert (win.scene.screen_w, win.scene.screen_h) == wh
    r = win.scene.sceneRect()
    assert (r.width(), r.height()) == wh
    # a view cobre o monitor + margem
    vr = win.view.sceneRect()
    assert vr.contains(r)
    img = win.view.viewport().grab().toImage()
    assert not img.isNull()


def test_grid_is_painted_within_screen_only(win):
    win.resolution.setCurrentText("64 × 64")
    QApplication.processEvents()
    win.view.fit_screen()
    QApplication.processEvents()
    img = win.view.viewport().grab().toImage()
    inside = img.pixelColor(win.view.mapFromScene(4, 4))
    outside = img.pixelColor(win.view.mapFromScene(-1, -1))
    assert inside.name() == "#000000"                    # tela = preto
    assert outside.name() != "#000000"                   # fora = escurecido/cinza
    # coluna x=8 (linha de grade) é diferente do vazio ao lado
    line = img.pixelColor(win.view.mapFromScene(8, 20))
    gap = img.pixelColor(win.view.mapFromScene(12, 20))
    assert line.name() != gap.name()
    # nenhuma linha de grade além da borda da tela (x=72 > 64)
    beyond = img.pixelColor(win.view.mapFromScene(72, 20))
    assert beyond.name() != line.name()


def test_save_open_restores_resolution(win, tmp_path, monkeypatch):
    win.resolution.setCurrentText("96 × 96")
    add_rect(win, 8, 8, 16, 16)
    path = tmp_path / "p.suis"
    win.project_path = str(path)
    win.save_project()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert (data["width"], data["height"]) == (96, 96)

    win.resolution.setCurrentText("32 × 32")
    monkeypatch.setattr(app_main.QFileDialog, "getOpenFileName", lambda *a, **k: (str(path), ""))
    win.open_project()
    assert (win.scene.screen_w, win.scene.screen_h) == (96, 96)
    assert win.resolution.currentText() == "96 × 96"
    assert len(win.scene.exportable_items()) == 1


def test_open_legacy_v04_project(win, tmp_path, monkeypatch):
    legacy = {"format": "storm-ui-studio", "version": 2, "resolution": "64 × 96",
              "objects": [{"kind": "rect", "x": 8, "y": 8, "w": 16, "h": 16, "layer": "R", "z": 1,
                           "visible": True, "color": "#69D9F4", "stroke": "#69D9F4", "fill": None}]}
    path = tmp_path / "old.suis"
    path.write_text(json.dumps(legacy), encoding="utf-8")
    monkeypatch.setattr(app_main.QFileDialog, "getOpenFileName", lambda *a, **k: (str(path), ""))
    win.open_project()
    assert (win.scene.screen_w, win.scene.screen_h) == (64, 96)


def test_open_custom_resolution_adds_combo_entry(win):
    win.load_project_data({"width": 128, "height": 64, "objects": []})
    assert (win.scene.screen_w, win.scene.screen_h) == (128, 64)
    assert win.resolution.currentText() == "128 × 64"


def test_invalid_resolution_in_project_warns_and_defaults(win):
    warnings = win.load_project_data({"resolution": "lixo", "objects": []})
    assert warnings and (win.scene.screen_w, win.scene.screen_h) == (288, 160)


def test_undo_redo_restores_resolution_and_keeps_path(win):
    win.project_path = "x.suis"
    win.resolution.setCurrentText("64 × 64")
    win.capture_history()
    win.resolution.setCurrentText("32 × 32")
    win.capture_history()
    win.undo()
    assert (win.scene.screen_w, win.scene.screen_h) == (64, 64)
    assert win.project_path == "x.suis"
    win.redo()
    assert (win.scene.screen_w, win.scene.screen_h) == (32, 32)


def test_out_of_bounds_reported(win):
    add_rect(win, 250, 100, 48, 24)
    win.resolution.setCurrentText("64 × 64")
    assert win.scene.out_of_bounds_count() == 1
    assert "Fora da área" in win.statusBar().currentMessage()


# ------------------------------------------------ texto e rastros
def test_view_update_mode_prevents_trails(win):
    from PySide6.QtWidgets import QGraphicsView
    assert win.view.viewportUpdateMode() == QGraphicsView.ViewportUpdateMode.FullViewportUpdate
    assert win.view.cacheMode() == QGraphicsView.CacheModeFlag.CacheNone


def test_no_trails_frame_equals_fresh_render(win):
    """Após cada passo do resize, o quadro do viewport é idêntico a uma
    renderização limpa. (grab() sempre renderiza tudo; este teste detecta erros
    de pintura/estado, mas não substitui olhar a janela real no Windows.)"""
    item = add_rect(win)
    v = win.view.viewport()
    scale = win.view.transform().m11()
    p = vp(win, 64, 40)
    QTest.mousePress(v, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p)
    for i in range(1, 9):
        QTest.mouseMove(v, p + QPoint(round(i * 3 * scale), round(i * 2 * scale)))
        QApplication.processEvents()
        a = v.grab().toImage()
        win.view.resetCachedContent()
        win.view.viewport().repaint()
        b = v.grab().toImage()
        assert a == b
    QTest.mouseRelease(v, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, p)


# ======================================================= v0.5: texto e componentes
def select(win, item):
    win.scene.clearSelection()
    item.setSelected(True)
    QApplication.processEvents()


def find_button(win, label):
    from PySide6.QtWidgets import QPushButton
    return [b for b in win.findChildren(QPushButton) if b.text() == label]


def test_text_uses_game_cells_and_exact_position(win):
    t = win.scene.add_object("text")
    t.setPos(16, 8)
    t.setPlainText("ABCD")
    QApplication.processEvents()
    r = geom(t)
    assert (r[0], r[1], r[2], r[3]) == (16, 8, 20, 5)    # 4 caracteres × 5 px, altura 5, sem margem
    o = [o for o in win.scene.exportable_items() if o["kind"] == "text"][0]
    assert (o["x"], o["y"]) == (16, 8) and "font_size" not in o


def test_text_has_no_resize_handles_and_keeps_size(win):
    t = win.scene.add_object("text")
    t.setPos(40, 40)
    QApplication.processEvents()
    r0 = geom(t)
    p = vp(win, r0[0], r0[1])
    assert win.view._hit_handle(p) is None
    scale = win.view.transform().m11()
    drag(win, p + QPoint(2, 2), p + QPoint(round(-12 * scale), round(-8 * scale)))
    assert geom(t)[2:] == r0[2:]


def test_value_item_shows_exactly_what_lua_draws(win):
    from components import value_label
    v = win.scene.add_object("value")
    ex = dict(v.data(ROLE_EXTRA)); ex["decimals"] = 2; ex["suffix"] = " km/h"
    v.setData(ROLE_EXTRA, ex)
    v.refresh()
    assert v.display_text() == value_label("VALUE", ex) == "VALUE: 0.00 km/h"
    assert geom(v)[2] == 5 * len("VALUE: 0.00 km/h")


def test_new_components_in_scene_layers_and_toolbar(win):
    assert win.tool_buttons["progress"].accessibleName() == "Barra de progresso"
    assert win.tool_buttons["gauge"].accessibleName() == "Medidor circular"
    win.tool_buttons["progress"].click()
    win.tool_buttons["gauge"].click()
    kinds = [o["kind"] for o in win.scene.exportable_items()]
    assert kinds == ["progress", "gauge"]
    names = [win.layers.item(i).text() for i in range(win.layers.count())]
    assert any("Barra de progresso" in n for n in names) and any("Medidor circular" in n for n in names)
    objs = win.scene.exportable_items()
    assert objs[0]["w"] == 64 and objs[0]["h"] == 16 and objs[0]["channel"] == 1
    assert objs[0]["extra"]["min"] == 0 and objs[0]["extra"]["max"] == 100
    assert objs[1]["w"] == 48 and objs[1]["extra"]["thickness"] == 4


@pytest.mark.parametrize("kind", ["progress", "gauge"])
def test_components_resize_with_snap_and_normalized(win, kind):
    item = win.scene.add_object(kind)
    item.setPos(16, 16)
    item.setRect(0, 0, 64, 32)
    select(win, item)
    p = vp(win, 16, 16)    # alça nw
    scale = win.view.transform().m11()
    drag(win, p, p + QPoint(round(-9 * scale), round(-5 * scale)))
    x, y, w, h = geom(item)
    assert (item.rect().x(), item.rect().y()) == (0, 0)
    assert x % 8 == 0 and y % 8 == 0 and (x + w, y + h) == (80, 48)
    o = [o for o in win.scene.exportable_items() if o["kind"] == kind][0]
    assert (o["x"], o["y"], o["w"], o["h"]) == (x, y, w, h)


def test_inspector_rows_follow_kind(win):
    ins = win.inspector
    vis = lambda w: ins.form.isRowVisible(w)  # noqa: E731
    p = win.scene.add_object("progress")
    assert vis(ins.channel) and vis(ins.vmin) and vis(ins.vmax) and vis(ins.orientation)
    assert vis(ins.stroke_btn) and vis(ins.fill_btn) and not vis(ins.thickness) and not vis(ins.text)
    g = win.scene.add_object("gauge")
    assert vis(ins.thickness) and not vis(ins.orientation) and not vis(ins.stroke_btn)
    win.scene.add_object("text")
    assert vis(ins.text) and not vis(ins.channel) and not vis(ins.vmin)
    win.scene.add_object("value")
    assert (vis(ins.decimals) and vis(ins.digits) and vis(ins.separator) and vis(ins.suffix)
            and vis(ins.preview) and vis(ins.align_widget) and vis(ins.channel) and not vis(ins.vmax))
    assert ins.form.labelForField(ins.text).text() == "Rótulo"
    select(win, p)
    assert ins.form.labelForField(ins.color_btn).text() == "Cor da barra"
    assert ins.form.labelForField(ins.fill_btn).text() == "Fundo"
    select(win, g)
    assert ins.form.labelForField(ins.color_btn).text() == "Cor do arco"
    assert ins.form.labelForField(ins.fill_btn).text() == "Trilho"


def test_inspector_edits_progress_and_gauge(win):
    ins = win.inspector
    p = win.scene.add_object("progress")
    ins.channel.setValue(5); ins.vmin.setValue(-10); ins.vmax.setValue(40); ins.preview.setValue(15)
    ins.orientation.setCurrentIndex(ins.orientation.findData("vertical"))
    o = [o for o in win.scene.exportable_items() if o["kind"] == "progress"][0]
    assert o["channel"] == 5
    assert (o["extra"]["min"], o["extra"]["max"], o["extra"]["preview"]) == (-10, 40, 15)
    assert o["extra"]["orientation"] == "vertical"
    g = win.scene.add_object("gauge")
    ins.channel.setValue(9); ins.thickness.setValue(6); ins.vmax.setValue(200)
    o = [o for o in win.scene.exportable_items() if o["kind"] == "gauge"][0]
    assert o["channel"] == 9 and o["extra"]["thickness"] == 6 and o["extra"]["max"] == 200
    # trocar a seleção recarrega os campos do objeto certo
    select(win, p)
    assert ins.channel.value() == 5 and ins.vmin.value() == -10
    assert ins.orientation.currentData() == "vertical"
    code, channels = app_main.compile_lua(win.scene.exportable_items())
    assert channels == [5, 9]


def test_inspector_colors_for_components(win):
    from PySide6.QtGui import QColor
    ins = win.inspector
    p = win.scene.add_object("progress")
    ins.set_color(QColor("#FF0000")); ins.set_stroke(QColor("#00FF00")); ins.set_fill(QColor("#0000FF"))
    o = [o for o in win.scene.exportable_items() if o["kind"] == "progress"][0]
    assert (o["color"], o["stroke"], o["fill"]) == ("#FF0000", "#00FF00", "#0000FF")
    ins.clear_fill()
    assert [o for o in win.scene.exportable_items() if o["kind"] == "progress"][0]["fill"] is None
    g = win.scene.add_object("gauge")
    ins.set_color(QColor("#123456")); ins.set_fill(QColor("#654321"))
    o = [o for o in win.scene.exportable_items() if o["kind"] == "gauge"][0]
    assert o["color"] == "#123456" and o["fill"] == "#654321"


def test_components_save_open_roundtrip(win, tmp_path, monkeypatch):
    ins = win.inspector
    p = win.scene.add_object("progress"); p.setPos(8, 8)
    ins.channel.setValue(3); ins.vmax.setValue(250); ins.orientation.setCurrentIndex(1)
    g = win.scene.add_object("gauge"); g.setPos(80, 8)
    ins.channel.setValue(4); ins.thickness.setValue(7)
    before = win.scene.exportable_items()
    path = tmp_path / "c.suis"
    win.project_path = str(path)
    win.save_project()
    win.new_project()
    assert win.scene.exportable_items() == []
    monkeypatch.setattr(app_main.QFileDialog, "getOpenFileName", lambda *a, **k: (str(path), ""))
    win.open_project()
    after = win.scene.exportable_items()
    assert after == before
    classes = {type(i).__name__ for i in win.scene.items() if i.data(ROLE_KIND)}
    assert classes == {"ProgressItem", "GaugeItem"}


def test_components_undo_redo(win):
    win.new_project()
    win.scene.add_object("progress")
    win.capture_history()
    win.scene.add_object("gauge")
    win.capture_history()
    win.undo()
    assert [o["kind"] for o in win.scene.exportable_items()] == ["progress"]
    win.redo()
    assert [o["kind"] for o in win.scene.exportable_items()] == ["progress", "gauge"]


def test_legacy_v04_text_and_value_open_fixed(win):
    legacy = {"format": "storm-ui-studio", "version": 2, "resolution": "288 × 160", "objects": [
        {"kind": "value", "x": 12, "y": 30, "text": "0.0", "font_size": 12, "color": "#69D9F4",
         "channel": 2, "extra": {"decimals": 1, "suffix": ""}, "layer": "Value", "z": 2, "visible": True},
        {"kind": "text", "x": 12, "y": 12, "text": "TEXT", "font_size": 8, "color": "#EAF2F5",
         "layer": "Text", "z": 1, "visible": True}]}
    assert win.load_project_data(legacy) == []
    objs = {o["kind"]: o for o in win.scene.exportable_items()}
    assert objs["value"]["text"] == "VALUE" and objs["value"]["channel"] == 2
    assert objs["text"]["text"] == "TEXT" and (objs["text"]["x"], objs["text"]["y"]) == (12, 12)


def _parity(win, region=None):
    """Fração de pixels diferentes entre a imagem do editor e o Lua executado sob as regras do jogo."""
    from lua_harness import run_lua
    from rasterizer import render
    objs = win.scene.exportable_items()
    inputs = {}
    for i, o in enumerate(objs):
        if "channel" in o:
            o["channel"] = i + 1
            inputs[i + 1] = o["extra"].get("preview", 0)
    code, _ = app_main.compile_lua(objs)
    calls, _ = run_lua(code, inputs, 288, 160)
    data, w, h = render(calls, 288, 160)
    img = win.scene.pixel_image()
    assert (img.width(), img.height()) == (288, 160)
    ed = bytes(img.constBits())[: 288 * 160 * 4]
    diff = 0
    for i in range(0, 288 * 160 * 4, 4):
        # QImage Format_RGBA8888: bytes R,G,B,A
        if ed[i:i + 3] != data[i:i + 3]:
            diff += 1
    return diff / (288 * 160)


def test_editor_preview_matches_executed_lua_progress(win):
    p = win.scene.add_object("progress"); p.setPos(8, 28)
    q = win.scene.add_object("progress"); q.setPos(8, 52); q.setRect(0, 0, 16, 40)
    ex = dict(q.data(ROLE_EXTRA)); ex["orientation"] = "vertical"; ex["preview"] = 30
    q.setData(ROLE_EXTRA, ex)
    assert _parity(win) == 0


def test_editor_preview_matches_executed_lua_gauge(win):
    g = win.scene.add_object("gauge"); g.setPos(90, 8)
    g2 = win.scene.add_object("gauge"); g2.setPos(150, 8); g2.setRect(0, 0, 64, 64)
    ex = dict(g2.data(ROLE_EXTRA)); ex["preview"] = 100; ex["thickness"] = 8
    g2.setData(ROLE_EXTRA, ex)
    assert _parity(win) == 0


# ------------------------------------------------------------ Delete
def _kinds(win):
    return [it for it in win.scene.items() if it.data(ROLE_KIND)]


def test_delete_key_removes_selected_from_canvas(win):
    a = add_rect(win, 16, 16); b = add_rect(win, 80, 16)
    win.scene.clearSelection(); a.setSelected(True)
    win.view.setFocus()
    QTest.keyClick(win.view, Qt.Key.Key_Delete)
    QApplication.processEvents()
    assert _kinds(win) == [b]
    assert win.layers.count() == 1


def test_delete_key_works_from_layers_list_and_multi_selection(win):
    a = add_rect(win, 16, 16); b = add_rect(win, 80, 16); c = add_rect(win, 140, 16)
    win.scene.clearSelection(); a.setSelected(True); b.setSelected(True)
    win.layers.setFocus()
    QTest.keyClick(win.layers, Qt.Key.Key_Delete)
    QApplication.processEvents()
    assert _kinds(win) == [c]


def test_delete_button_and_undo(win):
    a = add_rect(win)
    win.scene.clearSelection(); a.setSelected(True)
    win.delete_selected()
    assert _kinds(win) == []
    win.delete_selected()          # sem seleção: não quebra
    assert _kinds(win) == []


def test_delete_does_not_steal_key_from_text_fields(win):
    a = add_rect(win)
    win.scene.clearSelection(); a.setSelected(True)
    from PySide6.QtWidgets import QLineEdit
    field = win.findChildren(QLineEdit)[0]
    field.setFocus()
    QTest.keyClick(field, Qt.Key.Key_Delete)
    QApplication.processEvents()
    assert _kinds(win) == [a]


# ------------------------------------------------------------ pixelado
def test_view_shows_hard_blocky_pixels(win):
    from PySide6.QtGui import QColor
    t = win.scene.add_object("text"); t.setPos(8, 8)
    QApplication.processEvents()
    img = win.view.viewport().grab().toImage()
    scale = win.view.transform().m11()
    assert scale >= 2
    # dentro do retângulo de um pixel da tela todos os pixels do viewport têm a mesma cor
    for sx, sy in [(9, 9), (10, 9), (11, 10), (13, 11)]:
        tl = win.view.mapFromScene(sx + 0.3, sy + 0.3); br = win.view.mapFromScene(sx + 0.7, sy + 0.7)
        colors = {img.pixel(x, y) for x in range(tl.x(), br.x() + 1) for y in range(tl.y(), br.y() + 1)}
        assert len(colors) == 1, (sx, sy, len(colors))


# ---------------------------------------- colocação no monitor e valor de sensor
@pytest.mark.parametrize("kind", ["text", "rect", "circle", "line", "progress", "gauge"])
def test_new_objects_always_fit_inside_32x32_monitor(win, kind):
    win.resolution.setCurrentText("32 × 32")
    QApplication.processEvents()
    win.add_tool(kind)
    QApplication.processEvents()
    assert win.scene.out_of_bounds_count() == 0
    r = geom(win.scene.selectedItems()[0])
    assert 0 <= r[0] and r[0] + r[2] <= 32
    assert 0 <= r[1] and r[1] + r[3] <= 32


def test_value_full_customization_and_alignment_in_inspector(win, tmp_path, monkeypatch):
    ins = win.inspector
    v = win.scene.add_object("value")
    v.setPos(20, 8)
    select(win, v)
    ins.text.setText("")
    ins.decimals.setValue(0)
    ins.digits.setValue(0)
    ins.preview.setValue(99)
    QApplication.processEvents()
    assert v.display_text() == "99"

    # Alinhado à direita: passar de 99 (10 px) para 100 (15 px) expande para a esquerda
    ins.align_buttons["right"].click()
    ins.preview.setValue(100)
    QApplication.processEvents()
    assert v.display_text() == "100"
    assert v.pos().x() == 15

    # Centralizado: passar de 100 (15 px) para 5 (5 px) mantém o centro
    ins.align_buttons["center"].click()
    center_before = v.pos().x() + geom(v)[2] / 2
    ins.preview.setValue(5)
    QApplication.processEvents()
    center_after = v.pos().x() + geom(v)[2] / 2
    assert center_after == pytest.approx(center_before)

    # Dígitos com zeros à esquerda + separador personalizado
    ins.text.setText("SPD")
    ins.separator.setText(" ")
    ins.digits.setValue(3)
    ins.suffix.setText("kt")
    QApplication.processEvents()
    assert v.display_text() == "SPD 005kt"

    # Roundtrip salvar/abrir preserva tudo (inclusive rótulo vazio após reset)
    ins.text.setText("")
    QApplication.processEvents()
    before = win.scene.exportable_items()
    path = tmp_path / "val.suis"
    win.project_path = str(path)
    win.save_project()
    win.new_project()
    monkeypatch.setattr(app_main.QFileDialog, "getOpenFileName", lambda *a, **k: (str(path), ""))
    win.open_project()
    assert win.scene.exportable_items() == before


def test_editor_preview_matches_value_when_aligned(win):
    v = win.scene.add_object("value")
    v.setPos(40, 16)
    v.setPlainText("")
    v.setData(ROLE_EXTRA, {"decimals": 1, "digits": 3, "separator": ": ", "suffix": "K",
                           "align": "center", "preview": 12.5})
    v.refresh()
    assert v.display_text() == "012.5K"
    # pixels do editor batem com draw_calls/rasterizer
    from rasterizer import render
    data, _, _ = render(app_main.draw_calls(win.scene.exportable_items()), 288, 160)
    img = win.scene.pixel_image()
    ed = bytes(img.constBits())[: 288 * 160 * 4]
    assert all(ed[i:i + 3] == data[i:i + 3] for i in range(0, 288 * 160 * 4, 4))
