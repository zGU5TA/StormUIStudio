"""Menu de contexto, atalhos, copiar/colar/duplicar, inverter, ordem, bloqueio e seleção múltipla."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "storm_ui_studio"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import edit_ops  # noqa: E402
from lua_harness import run_lua  # noqa: E402
from lua_gen import compile_lua  # noqa: E402
from preview import draw_calls  # noqa: E402
from rasterizer import Framebuffer, render  # noqa: E402


# ------------------------------------------------------------ puros
def test_paste_step_is_multiple_of_grid():
    for g in (1, 2, 3, 4, 8, 16, 32, 100):
        assert edit_ops.paste_step(g) % g == 0 and edit_ops.paste_step(g) >= g
    assert edit_ops.paste_step(8) == 8 and edit_ops.paste_step(1) == 8 and edit_ops.paste_step(32) == 32


def test_clone_is_deep_and_offset_keeps_everything_else():
    d = {"kind": "gauge", "x": 4, "y": 5, "extra": {"min": 0, "nested": [1, 2]}, "color": "#112233"}
    c = edit_ops.offset(d, 8, 8)
    assert (c["x"], c["y"]) == (12, 13) and c["color"] == d["color"] and c["extra"] == d["extra"]
    c["extra"]["nested"].append(3); c["extra"]["min"] = 9
    assert d["extra"] == {"min": 0, "nested": [1, 2]} and d["x"] == 4


def test_clipboard_payload_roundtrip_and_garbage():
    objs = [{"kind": "rect", "x": 1, "y": 2, "w": 3, "h": 4}]
    assert edit_ops.load(edit_ops.dump(objs)) == objs
    for bad in ("", "hello", "{}", '{"mark": "x", "objects": []}', '{"mark": "storm-ui-studio/objects", "objects": 5}',
                '{"mark": "storm-ui-studio/objects", "objects": [{"kind": "rect"}]}', None):
        assert edit_ops.load(bad) is None


def test_flip_line_swaps_endpoints_inside_bbox():
    d = {"kind": "line", "x": 10, "y": 20, "x2": 30, "y2": 8}
    h = edit_ops.flip_changes(d, "h")
    assert h == {"x": 40, "x2": -30}                       # mesma caixa x 10..40
    v = edit_ops.flip_changes(d, "v")
    assert v == {"y": 28, "y2": -8}
    d2 = {**d, **h}
    assert edit_ops.flip_changes(d2, "h") == {"x": 10, "x2": 30}      # duas inversões = original


@pytest.mark.parametrize("axis", ["h", "v"])
@pytest.mark.parametrize("start,sweep,direction", [(135, 270, "cw"), (0, 90, "ccw"), (200, 135, "cw"), (359, 45, "cw")])
def test_flip_gauge_twice_is_identity(axis, start, sweep, direction):
    d = {"kind": "gauge", "extra": {"start_deg": start, "sweep_deg": sweep, "direction": direction}}
    ex = edit_ops.flip_changes(d, axis)["extra"]
    assert ex["direction"] != direction
    back = edit_ops.flip_changes({"kind": "gauge", "extra": ex}, axis)["extra"]
    assert (back["start_deg"] % 360, back["direction"], back["sweep_deg"]) == (start % 360, direction, sweep)


def gauge_obj(start, sweep, direction, size=41):
    return {"kind": "gauge", "x": 0, "y": 0, "w": size, "h": size, "color": "#00FF00", "stroke": None,
            "fill": "#202020", "channel": 1,
            "extra": {"min": 0, "max": 100, "preview": 70, "thickness": 8, "start_deg": start,
                      "sweep_deg": sweep, "direction": direction}}


def lit(objs, size=41):
    data, _, _ = render(draw_calls(objs), size, size)
    fb = Framebuffer(size, size); fb.px[:] = data
    return {(x, y): fb.get_pixel(x, y) for x in range(size) for y in range(size) if fb.get_pixel(x, y) != (0, 0, 0)}


@pytest.mark.parametrize("start,sweep,direction", [(135, 270, "cw"), (0, 90, "ccw"), (200, 135, "cw")])
def test_flipped_gauge_renders_as_mirror_image(start, sweep, direction):
    o = gauge_obj(start, sweep, direction)
    base = lit([o])
    for axis in ("h", "v"):
        f = dict(o); f["extra"] = edit_ops.flip_changes(o, axis)["extra"]
        got = lit([f])
        mirrored = {((40 - x) if axis == "h" else x, (40 - y) if axis == "v" else y): c for (x, y), c in base.items()}
        agree = sum(1 for k, c in mirrored.items() if got.get(k) == c)
        assert agree / len(mirrored) > 0.95 and agree / max(1, len(got)) > 0.95, (axis, agree, len(mirrored), len(got))


@pytest.mark.parametrize("orient,axis,expect_toggle", [("horizontal", "h", True), ("horizontal", "v", False),
                                                       ("vertical", "v", True), ("vertical", "h", False)])
def test_flip_progress_toggles_reverse_only_along_growth_axis(orient, axis, expect_toggle):
    d = {"kind": "progress", "extra": {"orientation": orient}}
    ch = edit_ops.flip_changes(d, axis)
    assert bool(ch) == expect_toggle
    if ch:
        assert ch["extra"]["reverse"] is True


def prog(orient, reverse):
    return {"kind": "progress", "x": 2, "y": 3, "w": 30, "h": 12, "color": "#00AAFF", "stroke": "#FFFFFF",
            "fill": "#102030", "channel": 1, "stroke_w": 1,
            "extra": {"min": 0, "max": 100, "preview": 30, "orientation": orient, "reverse": reverse}}


@pytest.mark.parametrize("orient", ["horizontal", "vertical"])
@pytest.mark.parametrize("reverse", [False, True])
def test_progress_reverse_python_equals_lua_and_mirrors(orient, reverse):
    o = prog(orient, reverse)
    code, _ = compile_lua([o])
    lua, _ = run_lua(code, {1: 30})
    py = draw_calls([o], {1: 30})
    assert [c[0] for c in lua] == [c[0] for c in py]
    assert all(abs(float(a) - float(b)) < 1e-6 for p, l in zip(py, lua) for a, b in zip(p[1:], l[1:]) if not isinstance(a, str))
    a, b = lit([prog(orient, False)], 40), lit([prog(orient, True)], 40)
    # área do preenchimento colorida é espelhada (azul), mesmo número de pixels
    blue = lambda m: {k for k, c in m.items() if c == (0, 170, 255)}  # noqa: E731
    assert len(blue(a)) == len(blue(b)) > 0 and blue(a) != blue(b)


# ------------------------------------------------------------ GUI
pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QContextMenuEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLineEdit  # noqa: E402
from test_gui import win, vp, drag, add_rect, geom, qapp  # noqa: E402,F401
import main as app_main  # noqa: E402

KINDS = ["text", "value", "rect", "circle", "line", "progress", "gauge"]


def objs(win):
    return [i for i in win.scene.items() if i.data(app_main.ROLE_KIND)]


def n(win):
    return len(objs(win))


def labels(menu):
    return [a.text().split("\t")[0] for a in menu.actions() if a.text()]


def enabled(menu, label):
    return [a.isEnabled() for a in menu.actions() if a.text().split("\t")[0] == label][0]


def select(win, *items):
    win.scene.clearSelection()
    for i in items:
        i.setSelected(True)
    QApplication.processEvents()


def key(win, widget, k, mods=Qt.KeyboardModifier.NoModifier):
    widget.setFocus()
    QTest.keyClick(widget, k, mods)
    QApplication.processEvents()


def custom(win, kind):
    it = win.scene.add_object(kind)
    it.setPos(24, 40)
    it.setData(app_main.ROLE_COLOR, "#12AB34")
    it.setData(app_main.ROLE_LAYER_NAME, f"Meu {kind}")
    if kind in ("rect", "circle", "progress", "gauge"):
        it.setRect(0, 0, 30, 24)
    if kind in app_main.STROKE_KINDS:
        it.setData(app_main.ROLE_STROKE_W, 3)
        if kind != "line":
            it.setData(app_main.ROLE_STROKE, "#FF0000")
            it.setData(app_main.ROLE_FILL, "#00FF00" if kind in ("rect", "circle", "progress") else None)
    if kind == "line":
        it.setLine(0, 0, 25, -9)
    if kind in app_main.CHANNEL_KINDS:
        it.setData(app_main.ROLE_CHANNEL, 7)
        ex = app_main.merged_extra(kind, it.data(app_main.ROLE_EXTRA))
        if kind == "gauge":
            ex.update(start_deg=33, sweep_deg=200, direction="ccw", thickness=5, preview=40)
        if kind == "progress":
            ex.update(orientation="vertical", reverse=True, preview=15)
        if kind == "value":
            ex.update(decimals=3, suffix=" kt")
        it.setData(app_main.ROLE_EXTRA, ex)
    return it


@pytest.mark.parametrize("kind", KINDS)
def test_copy_paste_and_duplicate_preserve_all_properties(win, kind):
    src = custom(win, kind)
    original = win.scene.item_to_dict(src)
    select(win, src)
    win.copy_selected()
    (pasted,) = win.paste()
    d = win.scene.item_to_dict(pasted)
    step = edit_ops.paste_step(win.scene.grid_size)
    assert (d["x"], d["y"]) == (original["x"] + step, original["y"] + step)
    for k in set(original) - {"x", "y", "z"}:
        assert d[k] == original[k], (kind, k)
    assert pasted is not src and pasted.data(app_main.ROLE_UID) != src.data(app_main.ROLE_UID)
    assert d["z"] > original["z"]
    # sem referências mutáveis compartilhadas
    if kind in app_main.CHANNEL_KINDS:
        pasted.data(app_main.ROLE_EXTRA)["marker"] = 1
        ex = dict(src.data(app_main.ROLE_EXTRA))
        assert "marker" not in ex
    select(win, src)
    (dup,) = win.duplicate_selected()
    assert win.scene.item_to_dict(dup)["x"] == original["x"] + step
    assert n(win) == 3


def test_paste_offsets_grow_and_clipboard_text_is_ours(win):
    a = add_rect(win, 16, 16)
    select(win, a)
    win.copy_selected()
    assert edit_ops.load(QApplication.clipboard().text())
    p1 = win.paste()[0]; p2 = win.paste()[0]
    assert p1.pos().x() == 16 + 8 and p2.pos().x() == 16 + 16
    win.copy_selected()          # nova cópia (do p2 selecionado) reinicia o deslocamento
    assert win._paste_count == 0


def test_cut_and_undo_redo_of_each_command(win):
    a = add_rect(win, 16, 16); b = add_rect(win, 80, 16)
    win.capture_history()
    base = n(win)
    select(win, a)
    win.cut_selected()
    assert n(win) == base - 1 and edit_ops.load(QApplication.clipboard().text())
    win.undo(); assert n(win) == base
    win.redo(); assert n(win) == base - 1
    win.paste(); assert n(win) == base
    win.undo(); assert n(win) == base - 1
    win.undo(); assert n(win) == base
    sel = [i for i in objs(win)][0]
    select(win, sel)
    win.duplicate_selected(); assert n(win) == base + 1
    win.undo(); assert n(win) == base
    win.redo(); assert n(win) == base + 1


def test_keyboard_shortcuts_on_canvas(win):
    a = add_rect(win, 16, 16)
    select(win, a)
    key(win, win.view, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    key(win, win.view, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
    assert n(win) == 2
    key(win, win.view, Qt.Key.Key_D, Qt.KeyboardModifier.ControlModifier)
    assert n(win) == 3
    key(win, win.view, Qt.Key.Key_X, Qt.KeyboardModifier.ControlModifier)
    assert n(win) == 2
    key(win, win.view, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
    assert len(win.selected_objects()) == 2
    assert win.inspector.name.text() == "2 objetos selecionados" and not win.inspector.isEnabled()
    key(win, win.view, Qt.Key.Key_Delete)
    assert n(win) == 0


def test_shortcuts_do_not_fire_while_typing_in_fields(win):
    a = add_rect(win, 16, 16)
    select(win, a)
    field = win.findChildren(QLineEdit)[0]
    for k in (Qt.Key.Key_D, Qt.Key.Key_V, Qt.Key.Key_X, Qt.Key.Key_A):
        key(win, field, k, Qt.KeyboardModifier.ControlModifier)
    key(win, field, Qt.Key.Key_Delete)
    key(win, field, Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
    assert n(win) == 1 and a.pos().x() == 16 and len(win.selected_objects()) == 1


def test_arrow_keys_nudge_1_and_10_px_without_snap(win):
    a = add_rect(win, 16, 16); b = add_rect(win, 80, 40)
    select(win, a)
    key(win, win.view, Qt.Key.Key_Right)
    assert (a.pos().x(), a.pos().y()) == (17, 16)
    key(win, win.view, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
    assert (a.pos().x(), a.pos().y()) == (17, 26)
    key(win, win.view, Qt.Key.Key_Left); key(win, win.view, Qt.Key.Key_Up)
    assert (a.pos().x(), a.pos().y()) == (16, 25)
    select(win, a, b)
    key(win, win.view, Qt.Key.Key_Right, Qt.KeyboardModifier.ShiftModifier)
    assert (a.pos().x(), b.pos().x()) == (26, 90)


def test_context_menu_object_rules(win):
    a = add_rect(win, 16, 16); b = add_rect(win, 80, 16)
    select(win, a)
    m = win.context_menu(b)                     # botão direito em objeto NÃO selecionado -> seleciona-o
    assert win.selected_objects() == [b]
    assert labels(m) == ["Duplicar", "Copiar", "Recortar", "Colar", "Excluir", "Inverter horizontalmente",
                         "Inverter verticalmente", "Trazer para frente", "Enviar para trás", "Bloquear", "Selecionar tudo"]
    assert any("Ctrl+C" in x.text() for x in m.actions()) and any("Delete" in x.text() for x in m.actions())
    select(win, a, b)
    win.context_menu(a)                         # clicar em objeto já selecionado preserva a seleção
    assert len(win.selected_objects()) == 2


def test_context_menu_on_empty_area_has_no_object_actions(win):
    a = add_rect(win, 16, 16)
    select(win, a)
    win.scene.clearSelection()
    m = win.context_menu(None)
    assert labels(m) == ["Colar", "Selecionar tudo"]
    assert n(win) == 1 and a.pos().x() == 16
    win._clipboard = None
    QApplication.clipboard().setText("")
    assert enabled(win.context_menu(None), "Colar") is False
    empty = app_main.MainWindow()
    assert enabled(empty.context_menu(None), "Selecionar tudo") is False


def test_right_click_event_reaches_menu_handler(win):
    a = add_rect(win, 16, 16)
    got = []
    win.view.contextRequested.disconnect(win.show_context_menu)
    win.view.contextRequested.connect(lambda pos, hit: got.append(hit))
    c = vp(win, 16 + 24, 16 + 12)
    ev = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, c, win.view.viewport().mapToGlobal(c))
    QApplication.sendEvent(win.view.viewport(), ev)
    assert got == [a]
    far = vp(win, 250, 150)
    QApplication.sendEvent(win.view.viewport(), QContextMenuEvent(QContextMenuEvent.Reason.Mouse, far,
                                                                  win.view.viewport().mapToGlobal(far)))
    assert got[1] is None


def test_flip_actions_and_undo(win):
    line = custom(win, "line"); gauge = custom(win, "gauge"); text = custom(win, "text")
    win.capture_history()
    select(win, line)
    before = win.scene.item_to_dict(line)
    assert win.flip_selected("h") == 1
    after = win.scene.item_to_dict(line)
    assert after["x2"] == -before["x2"] and after["x"] == before["x"] + before["x2"] and after["y"] == before["y"]
    win.undo()
    restored = [i for i in objs(win) if i.data(app_main.ROLE_KIND) == "line"][0]
    assert win.scene.item_to_dict(restored)["x2"] == before["x2"]
    text = [i for i in objs(win) if i.data(app_main.ROLE_KIND) == "text"][0]
    select(win, text)
    assert win.flip_selected("h") == 0                         # texto não inverte
    m = win.context_menu(text)
    assert enabled(m, "Inverter horizontalmente") is False
    gauge = [i for i in objs(win) if i.data(app_main.ROLE_KIND) == "gauge"][0]
    select(win, gauge)
    g0 = win.scene.item_to_dict(gauge)["extra"]
    win.flip_selected("v"); win.flip_selected("v")
    g1 = win.scene.item_to_dict(gauge)["extra"]
    assert (g1["start_deg"], g1["direction"], g1["sweep_deg"]) == (g0["start_deg"], g0["direction"], g0["sweep_deg"])


def test_z_order_commands_keep_relative_order(win):
    a, b, c, d = (add_rect(win, 10 + 30 * i, 10) for i in range(4))
    for x, nm in ((a, "a"), (b, "b"), (c, "c"), (d, "d")):
        x.setData(app_main.ROLE_LAYER_NAME, nm)
    def order():
        return [i.data(app_main.ROLE_LAYER_NAME) for i in sorted(objs(win), key=lambda it: it.zValue())]
    assert order() == list("abcd")
    select(win, a, b); win.bring_to_front()
    assert order() == list("cdab")
    select(win, c, d); win.send_to_back()
    assert order() == list("cdab")
    select(win, d); win.send_to_back()
    assert order() == list("dcab")
    select(win, c); win.bring_to_front(); assert order() == list("dabc"); win.undo()
    assert order() == list("dcab")


def test_lock_blocks_move_resize_delete_cut_flip_nudge(win):
    a = custom(win, "line"); r = add_rect(win, 16, 60, 48, 24)
    select(win, r)
    win.toggle_lock_selected()
    assert app_main.EditorScene.is_locked(r) and not (r.flags() & r.GraphicsItemFlag.ItemIsMovable)
    assert "🔒" in win.layers.item(0).text() or any("🔒" in win.layers.item(i).text() for i in range(win.layers.count()))
    assert win.layer_lock_btn.text() == "Desbloquear" and not win.inspector.isEnabled()
    c = vp(win, 16 + 24, 60 + 12)
    drag(win, c, c + QPoint(40, 30))
    assert (r.pos().x(), r.pos().y()) == (16, 60)                          # não move
    assert win.view._hit_handle(vp(win, 64, 84)) is None                   # sem alças
    win.delete_selected(); assert r in objs(win)
    win.cut_selected(); assert r in objs(win)
    assert win.flip_selected("h") == 0
    key(win, win.view, Qt.Key.Key_Right); assert r.pos().x() == 16
    assert enabled(win.context_menu(r), "Excluir") is False and enabled(win.context_menu(r), "Recortar") is False
    assert labels(win.context_menu(r)).count("Desbloquear") == 1
    win.duplicate_selected()                                              # copiar/duplicar é permitido
    copy = win.selected_objects()[0]
    assert not app_main.EditorScene.is_locked(copy) and copy is not r
    select(win, r)
    win.toggle_lock_selected()
    assert not app_main.EditorScene.is_locked(r) and (r.flags() & r.GraphicsItemFlag.ItemIsMovable)
    c = vp(win, 18, 62)                                   # canto só do original (a cópia está +8,+8)
    drag(win, c, c + QPoint(40, 30))
    assert (r.pos().x(), r.pos().y()) != (16, 60)


def test_lock_is_saved_loaded_and_survives_undo(win, tmp_path):
    r = add_rect(win, 16, 60)
    select(win, r); win.toggle_lock_selected()
    data = win.project_data()
    assert [o.get("locked") for o in data["objects"]] == [True]
    win.load_project_data(data)
    (r2,) = objs(win)
    assert app_main.EditorScene.is_locked(r2)
    old = {k: v for k, v in data["objects"][0].items() if k != "locked"}
    win.load_project_data({**data, "objects": [old]})                       # projeto antigo: sem 'locked'
    assert not app_main.EditorScene.is_locked(objs(win)[0])
    code = compile_lua([dict(o) for o in data["objects"]])[0]               # 'locked' não afeta o Lua
    assert "locked" not in code


def test_multi_selection_drag_moves_all_selected_unlocked(win):
    a = add_rect(win, 16, 16); b = add_rect(win, 96, 16); c = add_rect(win, 96, 100)
    select(win, a, b, c)
    win.scene.set_locked(c, True)
    start = vp(win, 16 + 24, 16 + 12)
    drag(win, start, start + QPoint(40, 24))
    assert a.pos().x() > 16 and b.pos().x() > 96 and c.pos() == c.pos().__class__(96, 100)
    assert (b.pos().x() - 96) == (a.pos().x() - 16)


def test_select_all_ignores_hidden_and_commands_on_empty_selection_are_safe(win):
    a = add_rect(win, 16, 16); b = add_rect(win, 96, 16)
    b.setVisible(False)
    win.select_all()
    assert win.selected_objects() == [a]
    win.scene.clearSelection()
    for fn in (win.copy_selected, win.cut_selected, win.delete_selected, win.duplicate_selected,
               win.bring_to_front, win.send_to_back, win.toggle_lock_selected):
        fn()
    assert win.flip_selected("h") == 0
    assert n(win) == 2


def test_export_lua_unchanged_by_editing_features(win):
    a = add_rect(win, 16, 16, 20, 10)
    code_before = compile_lua(win.scene.exportable_items())[0]
    select(win, a); win.toggle_lock_selected(); win.bring_to_front(); win.toggle_lock_selected()
    assert compile_lua(win.scene.exportable_items())[0] == code_before
