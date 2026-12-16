"""Barra de ferramentas com ícones SVG: ícones, tooltips, atalhos de letra e nome acessível."""
import os
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "storm_ui_studio"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor, QKeySequence  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLineEdit, QStyle, QToolButton  # noqa: E402
from test_gui import win, qapp  # noqa: E402,F401
import main as app_main  # noqa: E402
import icons  # noqa: E402
from components import TOOL_SPECS, TOOL_GROUPS  # noqa: E402

KINDS = [s[0] for s in TOOL_SPECS]


def kinds_in(win):
    return [o["kind"] for o in win.scene.exportable_items()]


def press(widget, key):
    widget.setFocus()
    QTest.keyClick(widget, key)
    QApplication.processEvents()


def test_specs_cover_the_seven_tools_with_unique_letters_and_icons():
    assert KINDS == ["text", "value", "rect", "circle", "line", "progress", "gauge"]
    letters = [s[2] for s in TOOL_SPECS]
    assert letters == ["T", "N", "R", "C", "L", "B", "M"] and len(set(letters)) == 7
    assert [k for g in TOOL_GROUPS for k in g] == KINDS       # grupos cobrem tudo, na mesma ordem
    for _, _, _, icon in TOOL_SPECS:
        assert icon in icons.svg_names()


def test_every_svg_is_valid_uses_current_color_and_has_no_emoji(qapp):
    names = icons.svg_names()
    assert {"arrow_up", "arrow_down"} <= set(names) and len(names) == 9
    for n in names:
        text = icons.svg_text(n)
        assert "currentColor" in text and "<svg" in text
        assert not re.search(r"[\U0001F300-\U0001FAFF←-⇿☀-➿]", text)
        pm = icons.render_svg(n, "#ffffff")
        img = pm.toImage()
        assert not pm.isNull() and pm.devicePixelRatio() == 2
        opaque = sum(1 for x in range(img.width()) for y in range(img.height())
                     if QColor.fromRgba(img.pixel(x, y)).alpha() > 0)
        assert opaque > 20, n


def test_icon_color_follows_the_requested_color(qapp):
    for color in ("#ff0000", "#00ff00"):
        img = icons.render_svg("rect", color).toImage()
        hits = {QColor.fromRgba(img.pixel(x, y)).name() for x in range(img.width()) for y in range(img.height())
                if QColor.fromRgba(img.pixel(x, y)).alpha() == 255}
        assert hits == {color}


def test_each_tool_button_has_icon_tooltip_shortcut_and_accessible_name(win):
    assert list(win.tool_buttons) == KINDS
    for kind, label, letter, _ in TOOL_SPECS:
        b = win.tool_buttons[kind]
        assert isinstance(b, QToolButton) and not b.icon().isNull() and b.text() == ""
        assert b.toolTip() == f"{label} ({letter})"
        assert b.accessibleName() == label
        assert (b.width(), b.height()) == (36, 36)
        assert not b.icon().pixmap(20, 20).isNull()
        assert b.icon().pixmap(20, 20, app_main.QIcon.Mode.Disabled).toImage() != \
            b.icon().pixmap(20, 20).toImage()


def test_no_text_buttons_left_in_tools_dock(win):
    from PySide6.QtWidgets import QPushButton
    assert not win.docks["tools"].widget().findChildren(QPushButton)


def test_tooltip_wait_is_configured(win):
    b = win.tool_buttons["rect"]
    assert b.style().styleHint(QStyle.StyleHint.SH_ToolTip_WakeUpDelay, None, b) == icons.TOOLTIP_DELAY_MS == 600


@pytest.mark.parametrize("kind,letter", [(s[0], s[2]) for s in TOOL_SPECS])
def test_letter_shortcut_adds_the_right_object_from_canvas_and_toolbar(win, kind, letter):
    key = getattr(Qt.Key, f"Key_{letter}")
    press(win.view, key)
    assert kinds_in(win) == [kind]
    press(win.tool_buttons[kind], key)
    assert kinds_in(win) == [kind, kind]


def test_letters_never_fire_while_typing_in_fields(win):
    fields = win.findChildren(QLineEdit)
    assert fields
    for field in fields[:3]:
        for _, _, letter, _ in TOOL_SPECS:
            press(field, getattr(Qt.Key, f"Key_{letter}"))
    assert kinds_in(win) == []
    press(win.layers, Qt.Key.Key_T)          # lista de camadas também não dispara
    assert kinds_in(win) == []


def test_letters_do_not_clash_with_existing_edit_shortcuts(win):
    letters = {s[2] for s in TOOL_SPECS}
    for sc in win.findChildren(app_main.QShortcut):
        seq = sc.key().toString()
        assert seq not in letters or sc.parent() in (win.view, win.docks["tools"])
    for a in win.findChildren(app_main.QAction):
        seq = a.shortcut().toString()
        assert seq not in letters, (a.text(), seq)


def test_click_still_adds_object_and_selects_it(win):
    win.tool_buttons["circle"].click()
    assert kinds_in(win) == ["circle"]
    assert len(win.selected_objects()) == 1


def test_layer_buttons_use_svg_icons_not_unicode_arrows(win):
    for b, tip in ((win.layer_up_btn, "Mover camada para cima"), (win.layer_down_btn, "Mover camada para baixo")):
        assert b.text() == "" and not b.icon().isNull() and b.toolTip() == tip and b.accessibleName() == tip


def test_build_script_ships_the_svgs():
    bat = (Path(__file__).resolve().parent.parent / "build_windows.bat").read_text(encoding="utf-8", errors="ignore")
    assert "svg_icons" in bat and "--add-data" in bat


def test_alpha_of_the_requested_color_is_applied(qapp):
    solid = icons.render_svg("rect", "#ffffff").toImage()
    faint = icons.render_svg("rect", QColor(255, 255, 255, 100)).toImage()
    alphas = lambda im: {QColor.fromRgba(im.pixel(x, y)).alpha() for x in range(im.width()) for y in range(im.height())}
    assert max(alphas(solid)) == 255 and 90 <= max(alphas(faint)) <= 110
