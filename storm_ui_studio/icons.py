"""Ícones SVG próprios do Storm UI Studio (arquivos em `svg_icons/`).

Os SVGs usam `currentColor`; aqui a cor é trocada por estado (normal, destaque, desabilitado) e
o resultado vira `QIcon`. Não depende de bibliotecas de ícones externas."""
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QByteArray
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap, QColor
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QProxyStyle, QStyle

ACCENT = "#69D9F4"          # mesmo azul de destaque dos botões de alinhamento
ICON_SIZE = 20
TOOLTIP_DELAY_MS = 600


def icons_dir():
    """Pasta dos SVGs: ao lado do código ou, no executável do PyInstaller, em `_MEIPASS`."""
    base = getattr(sys, "_MEIPASS", None)
    return (Path(base) if base else Path(__file__).resolve().parent) / "svg_icons"


def svg_names():
    return sorted(p.stem for p in icons_dir().glob("*.svg"))


def svg_text(name):
    return (icons_dir() / f"{name}.svg").read_text(encoding="utf-8")


def render_svg(name, color, size=ICON_SIZE, scale=2):
    """Pixmap do SVG `name` na cor `color`, em `size`×`size` px lógicos (renderizado `scale`× maior
    para telas de alta densidade). Devolve um pixmap vazio se o SVG for inválido."""
    color = QColor(color)
    data = svg_text(name).replace("currentColor", color.name())
    renderer = QSvgRenderer(QByteArray(data.encode("utf-8")))
    px = size * scale
    image = QImage(px, px, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    if renderer.isValid():
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setOpacity(color.alphaF())          # a cor do SVG vai sem alfa; o alfa entra aqui
        renderer.render(painter)
        painter.end()
    pm = QPixmap.fromImage(image)
    pm.setDevicePixelRatio(scale)
    return pm


def make_icon(name, color, accent=ACCENT, size=ICON_SIZE):
    """QIcon com estados: normal e desabilitado na `color`; ativo (mouse em cima), selecionado e
    marcado (checked) no `accent`."""
    color, accent = QColor(color), QColor(accent)
    disabled = QColor(color)
    disabled.setAlphaF(0.4)
    icon = QIcon()
    normal = render_svg(name, color, size)
    hot = render_svg(name, accent, size)
    for state in (QIcon.State.Off,):
        icon.addPixmap(normal, QIcon.Mode.Normal, state)
        icon.addPixmap(hot, QIcon.Mode.Active, state)
        icon.addPixmap(hot, QIcon.Mode.Selected, state)
        icon.addPixmap(render_svg(name, disabled, size), QIcon.Mode.Disabled, state)
    icon.addPixmap(hot, QIcon.Mode.Normal, QIcon.State.On)
    icon.addPixmap(hot, QIcon.Mode.Active, QIcon.State.On)
    return icon


class TipDelayStyle(QProxyStyle):
    """Estilo que só muda a espera do tooltip (padrão do Qt: ~700 ms)."""

    def __init__(self, base="Fusion", delay=TOOLTIP_DELAY_MS):
        super().__init__(base)
        self._delay = int(delay)

    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == QStyle.StyleHint.SH_ToolTip_WakeUpDelay:
            return self._delay
        return super().styleHint(hint, option, widget, returnData)
