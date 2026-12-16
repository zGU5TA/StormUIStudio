import sys, json, math
from pathlib import Path
from PySide6.QtCore import Qt, QSize, QPointF, QPoint, QRect, QRectF, QLineF, QTimer, Signal
from PySide6.QtGui import (QAction, QColor, QBrush, QPen, QFont, QPainter, QPainterPath, QImage,
                           QKeySequence, QShortcut, QPixmap, QIcon)
from PySide6.QtWidgets import (
    QInputDialog, QMenu, QScrollArea, QFrame, QTabWidget,
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout,
    QPushButton, QToolButton, QButtonGroup, QGraphicsView, QGraphicsScene, QGraphicsRectItem,
    QGraphicsEllipseItem, QGraphicsLineItem, QGraphicsTextItem, QGraphicsItem, QDockWidget,
    QBoxLayout, QLineEdit, QSpinBox, QComboBox, QColorDialog, QFileDialog, QMessageBox,
    QLabel, QToolBar, QStatusBar, QGroupBox, QDoubleSpinBox, QListWidget, QListWidgetItem, QAbstractItemView
)

try:  # execução como pacote (python -m storm_ui_studio.main)
    from storm_ui_studio.geometry import (
        GRID_SIZE, GRID_CHOICES, normalize_grid, visible_grid_step, DEFAULT_RESOLUTION, snap_point, snap_drag_delta, resize_rect,
        format_resolution, parse_resolution, resolution_from_project, fit_zoom,
        initial_object_bounds)
    from storm_ui_studio.components import (
        CHANNEL_KINDS, RESIZABLE_KINDS, VALUE_ALIGNS, DEFAULT_COLOR, DEFAULT_TRACK,
        GAUGE_START_DEG, GAUGE_SWEEP_DEG, CHAR_W, CHAR_H, default_extra, merged_extra,
        fraction, value_label, text_size, STROKE_KINDS, MAX_STROKE_W, normalize_stroke_w,
        TOOL_SPECS, TOOL_GROUPS)
    from storm_ui_studio.icons import make_icon, TipDelayStyle
    from storm_ui_studio.lua_gen import compile_lua, compile_blocks, DEFAULT_LIMIT
    from storm_ui_studio.guide import wiring_guide
    from storm_ui_studio import edit_ops
    from storm_ui_studio.preview import draw_calls
    from storm_ui_studio.rasterizer import render as render_pixels
except ImportError:  # execução como script (py storm_ui_studio/main.py) e PyInstaller
    from geometry import (
        GRID_SIZE, GRID_CHOICES, normalize_grid, visible_grid_step, DEFAULT_RESOLUTION, snap_point, snap_drag_delta, resize_rect,
        format_resolution, parse_resolution, resolution_from_project, fit_zoom,
        initial_object_bounds)
    from components import (
        CHANNEL_KINDS, RESIZABLE_KINDS, VALUE_ALIGNS, DEFAULT_COLOR, DEFAULT_TRACK,
        GAUGE_START_DEG, GAUGE_SWEEP_DEG, CHAR_W, CHAR_H, default_extra, merged_extra,
        fraction, value_label, text_size, STROKE_KINDS, MAX_STROKE_W, normalize_stroke_w,
        TOOL_SPECS, TOOL_GROUPS)
    from icons import make_icon, TipDelayStyle
    from lua_gen import compile_lua, compile_blocks, DEFAULT_LIMIT
    from guide import wiring_guide
    import edit_ops
    from preview import draw_calls
    from rasterizer import render as render_pixels

APP_NAME = "Storm UI Studio"
APP_VERSION = "0.13.1"
PROJECT_FORMAT_VERSION = 4
ROLE_KIND = 0
ROLE_TEXT = 1
ROLE_COLOR = 2
ROLE_CHANNEL = 3
ROLE_EXTRA = 4
ROLE_LAYER_NAME = 5
ROLE_VISIBLE = 6
ROLE_STROKE = 7
ROLE_FILL = 8
ROLE_STROKE_W = 9      # espessura da borda/linha (0 = sem borda)
LAYOUT_VERSION = 2        # mude ao alterar painéis: layouts salvos antigos são descartados
ROLE_LOCKED = 10       # objeto bloqueado (não move, não redimensiona, não exclui)
ROLE_UID = 11          # identificação interna única (não é salva no projeto)


class GameTextItem(QGraphicsTextItem):
    """Texto/valor. Aqui só existe a GEOMETRIA (células de 5×5 px por caractere, posição
    exata do `screen.drawText`) para seleção e arraste; quem DESENHA é a tela pixelada da
    view (veja EditorScene.pixel_image). Para "value", o tamanho acompanha o texto exato
    que o Lua desenha com valor 0."""

    def __init__(self, text=""):
        super().__init__(text)
        self.document().setDocumentMargin(0)
        self.document().contentsChanged.connect(self.refresh)

    def display_text(self):
        text = self.toPlainText().replace("\n", " ")
        if self.data(ROLE_KIND) == "value":
            return value_label(text, self.data(ROLE_EXTRA))
        return text

    def refresh(self):
        self.prepareGeometryChange()
        self.update()

    def boundingRect(self):
        w, h = text_size(self.display_text())
        return QRectF(0, 0, w, h)

    def shape(self):
        path = QPainterPath()
        path.addRect(self.boundingRect())
        return path

    def paint(self, painter, option, widget=None):
        pass  # desenhado pela tela pixelada


class RectItem(QGraphicsRectItem):
    def paint(self, painter, option, widget=None):
        pass


class CircleItem(QGraphicsEllipseItem):
    def paint(self, painter, option, widget=None):
        pass


class LineItem(QGraphicsLineItem):
    def paint(self, painter, option, widget=None):
        pass


class ProgressItem(QGraphicsRectItem):
    """Barra de progresso (geometria + dados). Roles: ROLE_COLOR (barra), ROLE_FILL (fundo,
    opcional), ROLE_STROKE (borda), ROLE_EXTRA (min, max, preview, orientation). O desenho
    é feito pela tela pixelada; `preview` só existe no editor."""

    def boundingRect(self):
        return self.rect().adjusted(-1, -1, 1, 1)

    def paint(self, painter, option, widget=None):
        pass


class GaugeItem(QGraphicsEllipseItem):
    """Medidor circular (arco de 270°, começa embaixo à esquerda, sentido horário).
    ROLE_COLOR = arco do valor, ROLE_FILL = trilho (opcional). Desenhado pela tela pixelada."""

    def paint(self, painter, option, widget=None):
        pass


class EditorScene(QGraphicsScene):
    """Cena do editor. A cena representa exatamente a tela do monitor:
    sceneRect == (0, 0, screen_w, screen_h). A grade e o fundo são
    desenhados por CanvasView (não são itens, logo nunca são exportados)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.screen_w, self.screen_h = DEFAULT_RESOLUTION
        self.setSceneRect(0, 0, self.screen_w, self.screen_h)
        self.grid_enabled = True        # exibir grade
        self.snap_enabled = True        # encaixar na grade
        self.grid_size = GRID_SIZE      # espaçamento lógico (px do documento)

    def set_resolution(self, w, h):
        self.screen_w, self.screen_h = int(w), int(h)
        self.setSceneRect(0, 0, self.screen_w, self.screen_h)
        self._pixel_key = None
        self.update()

    def pixel_image(self):
        """A tela do monitor exatamente como o jogo a desenha: w×h pixels duros, gerados
        pelas MESMAS chamadas screen.* do Lua exportado (preview.draw_calls) e rasterizados
        sem suavização. A view apenas a amplia por vizinho mais próximo."""
        objs = self.exportable_items()
        key = (self.screen_w, self.screen_h, json.dumps(objs, sort_keys=True, default=str))
        if key != getattr(self, "_pixel_key", None):
            data, w, h = render_pixels(draw_calls(objs), self.screen_w, self.screen_h)
            self._pixel_img = QImage(data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
            self._pixel_key = key
        return self._pixel_img

    def draw_grid(self):
        # Compatibilidade: a grade agora é pintada pela view a partir da
        # resolução atual; basta invalidar o fundo.
        self.update()

    @staticmethod
    def item_geometry_rect(item):
        """Retângulo da geometria do objeto em coordenadas de cena, sem a folga
        da caneta (é o que a exportação Lua desenha)."""
        if isinstance(item, (QGraphicsRectItem, QGraphicsEllipseItem)):
            local = item.rect()
        elif isinstance(item, QGraphicsLineItem):
            line = item.line()
            local = QRectF(line.p1(), line.p2()).normalized()
        else:
            local = item.boundingRect()
        return item.mapRectToScene(local)

    @staticmethod
    def _rect_inside(outer, inner):
        # QRectF.contains() devolve False para retângulos de largura/altura 0 (linhas H/V).
        return (inner.left() >= outer.left() and inner.right() <= outer.right()
                and inner.top() >= outer.top() and inner.bottom() <= outer.bottom())

    def out_of_bounds_count(self):
        screen = QRectF(0, 0, self.screen_w, self.screen_h)
        return sum(1 for it in self.items()
                   if it.data(ROLE_KIND) and not self._rect_inside(screen, self.item_geometry_rect(it)))

    def add_object(self, kind, snap=None):
        if snap is None:
            snap = self.snap_enabled
        if kind == "text":
            item = GameTextItem("TEXT")
            item.setDefaultTextColor(QColor("#EAF2F5"))
            item.setData(ROLE_KIND, "text")
            item.setData(ROLE_TEXT, "TEXT")
            item.setData(ROLE_COLOR, "#EAF2F5")
        elif kind == "value":
            item = GameTextItem("VALUE")
            item.setDefaultTextColor(QColor("#69D9F4"))
            item.setData(ROLE_KIND, "value")
            item.setData(ROLE_TEXT, "VALUE")
            item.setData(ROLE_COLOR, "#69D9F4")
            item.setData(ROLE_CHANNEL, 1)
            item.setData(ROLE_EXTRA, default_extra("value"))
        elif kind == "progress":
            item = ProgressItem(0, 0, 64, 16)
            item.setPen(QPen(Qt.PenStyle.NoPen))
            item.setData(ROLE_KIND, "progress")
            item.setData(ROLE_COLOR, DEFAULT_COLOR)
            item.setData(ROLE_STROKE, DEFAULT_COLOR)
            item.setData(ROLE_FILL, DEFAULT_TRACK)
            item.setData(ROLE_CHANNEL, 1)
            item.setData(ROLE_EXTRA, default_extra("progress"))
        elif kind == "gauge":
            item = GaugeItem(0, 0, 48, 48)
            item.setPen(QPen(Qt.PenStyle.NoPen))
            item.setData(ROLE_KIND, "gauge")
            item.setData(ROLE_COLOR, DEFAULT_COLOR)
            item.setData(ROLE_STROKE, None)
            item.setData(ROLE_FILL, DEFAULT_TRACK)
            item.setData(ROLE_CHANNEL, 1)
            item.setData(ROLE_EXTRA, default_extra("gauge"))
        elif kind == "rect":
            item = RectItem(0, 0, 48, 24)
            item.setBrush(QBrush(QColor(0,0,0,0)))
            item.setPen(QPen(QColor("#69D9F4"), 1))
            item.setData(ROLE_KIND, "rect")
            item.setData(ROLE_COLOR, "#69D9F4")
        elif kind == "filled_rect":
            kind = "rect"
            item = RectItem(0, 0, 48, 24)
            item.setBrush(QBrush(QColor(0,0,0,0)))
            item.setPen(QPen(QColor("#69D9F4"), 1))
            item.setData(ROLE_KIND, "rect")
            item.setData(ROLE_COLOR, "#69D9F4")
        elif kind == "circle":
            item = CircleItem(0, 0, 24, 24)
            item.setBrush(QBrush(QColor(0,0,0,0)))
            item.setPen(QPen(QColor("#69D9F4"), 1))
            item.setData(ROLE_KIND, "circle")
            item.setData(ROLE_COLOR, "#69D9F4")
        elif kind == "line":
            item = LineItem(0, 0, 40, 0)
            item.setPen(QPen(QColor("#69D9F4"), 1))
            item.setData(ROLE_KIND, "line")
            item.setData(ROLE_COLOR, "#69D9F4")
        else:
            return None
        item.setFlag(item.GraphicsItemFlag.ItemIsMovable, True)
        item.setFlag(item.GraphicsItemFlag.ItemIsSelectable, True)
        item.setFlag(item.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        item.setZValue(max([it.zValue() for it in self.items() if it.data(ROLE_KIND)] or [0]) + 1)
        item.setData(ROLE_LAYER_NAME, {"progress": "Barra de progresso",
                                       "gauge": "Medidor circular"}.get(kind, kind.title()))
        item.setData(ROLE_VISIBLE, True)
        if isinstance(item, GameTextItem):
            item.refresh()
        if item.data(ROLE_KIND) in ("rect", "circle"):
            item.setData(ROLE_STROKE, "#69D9F4")
            item.setData(ROLE_FILL, None)
        elif item.data(ROLE_KIND) == "line":
            item.setData(ROLE_STROKE, "#69D9F4")
            item.setData(ROLE_FILL, None)
        self._place_initial(item, snap)
        self.addItem(item)
        self.clearSelection()
        EditorScene._uid_counter += 1
        item.setData(ROLE_UID, EditorScene._uid_counter)
        item.setSelected(True)
        return item

    def _place_initial(self, item, snap):
        kind = item.data(ROLE_KIND)
        if kind in ("rect", "circle", "progress", "gauge"):
            r = item.rect()
            x, y, w, h = initial_object_bounds(
                r.width(), r.height(), self.screen_w, self.screen_h,
                snap=snap, grid=self.grid_size, square=(kind in ("circle", "gauge")))
            item.setRect(0, 0, w, h)
            item.setPos(x, y)
        elif kind == "line":
            l = item.line()
            x, y, w, _ = initial_object_bounds(
                l.x2(), 0, self.screen_w, self.screen_h, snap=snap, grid=self.grid_size)
            item.setLine(0, 0, w, 0)
            item.setPos(x, y)
        else:
            r = item.boundingRect()
            x, y, _, _ = initial_object_bounds(
                r.width(), r.height(), self.screen_w, self.screen_h, snap=snap, grid=self.grid_size)
            item.setPos(x, y)

    _uid_counter = 0

    def set_locked(self, item, locked):
        item.setData(ROLE_LOCKED, bool(locked))
        item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, not locked)

    @staticmethod
    def is_locked(item):
        return bool(item.data(ROLE_LOCKED))

    def exportable_items(self, include_hidden=False):
        result = []
        for item in sorted(self.items(), key=lambda it: it.zValue()):
            kind = item.data(ROLE_KIND)
            if not kind or (not include_hidden and not item.isVisible()):
                continue
            result.append(self.item_to_dict(item))
        return result

    def item_to_dict(self, item):
        """Objeto exportável (dicionário) de UM item; é a base de salvar, copiar e duplicar."""
        if True:
            kind = item.data(ROLE_KIND)
            p = item.pos()
            d = {"kind": kind, "x": round(p.x(), 2), "y": round(p.y(), 2),
                 "color": item.data(ROLE_COLOR) or "#FFFFFF",
                 "layer": item.data(ROLE_LAYER_NAME) or item.data(ROLE_KIND).title(),
                 "z": item.zValue(), "visible": item.isVisible(),
                 "stroke": item.data(ROLE_STROKE) or item.data(ROLE_COLOR) or "#FFFFFF",
                 "fill": item.data(ROLE_FILL)}
            if kind in STROKE_KINDS:
                d["stroke_w"] = normalize_stroke_w(item.data(ROLE_STROKE_W), kind)
            if kind in ("text", "value"):
                d["text"] = item.toPlainText()
            if kind in CHANNEL_KINDS:
                d["channel"] = int(item.data(ROLE_CHANNEL) or 1)
                d["extra"] = merged_extra(kind, item.data(ROLE_EXTRA))
            if kind in ("rect", "filled_rect", "circle", "progress", "gauge"):
                r = item.rect()
                d["w"], d["h"] = round(r.width(),2), round(r.height(),2)
            if kind == "line":
                l = item.line()
                d["x2"], d["y2"] = round(l.x2(),2), round(l.y2(),2)
            if self.is_locked(item):
                d["locked"] = True
            return d

class CanvasView(QGraphicsView):
    nudgeRequested = Signal(int, int)
    contextRequested = Signal(object, object)    # (posição global, objeto sob o cursor ou None)
    HANDLE_RADIUS = 6
    MARGIN = 16  # folga (px de cena) ao redor do monitor na área rolável
    COLOR_OUTSIDE = QColor("#202833")
    COLOR_SCREEN = QColor("#000000")  # a exportação limpa a tela com preto
    COLOR_GRID = QColor(110, 150, 175, 55)   # translúcida: aparece sobre os pixels sem escondê-los
    COLOR_BORDER = QColor("#4A6072")

    def __init__(self, scene):
        super().__init__(scene)
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(520, 360)
        self.scale(2.0, 2.0)
        # redimensionamento por alças
        self._resize_handle = None
        self._resize_item = None
        self._resize_start = None
        self._resize_origin = None      # (x, y, w, h) em coordenadas de cena
        # arraste (movimentação) com encaixe
        self._drag_items = []           # [(item, posição original)]
        self._drag_anchor = None
        self._drag_press = None
        self._drag_press_view = None
        self._dragging = False
        self.snap_enabled = True
        self.setMouseTracking(True)
        self.setCacheMode(QGraphicsView.CacheModeFlag.CacheNone)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.set_screen_size(scene.screen_w, scene.screen_h)

    # ---------------------------------------------------- tela / zoom
    def set_screen_size(self, w, h):
        """A área rolável da view é o monitor mais uma margem; a cena em si
        continua sendo exatamente (0, 0, w, h)."""
        m = self.MARGIN
        self.setSceneRect(QRectF(-m, -m, w + 2 * m, h + 2 * m))

    def fit_screen(self):
        scene = self.scene()
        vp = self.viewport().size()
        zoom = fit_zoom(vp.width(), vp.height(), scene.screen_w, scene.screen_h,
                        margin=self.MARGIN)
        self.resetTransform()
        self.scale(zoom, zoom)
        self.centerOn(scene.screen_w / 2, scene.screen_h / 2)
        self.viewport().update()

    def wheelEvent(self, event):
        factor = 1.15 if event.angleDelta().y() > 0 else (1 / 1.15)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        current = self.transform().m11()
        if 0.35 <= current * factor <= 12:
            self.scale(factor, factor)
        event.accept()

    def effective_snap(self):
        """Encaixe ligado, exceto enquanto Alt estiver pressionado (movimento livre temporário)."""
        free = bool(QApplication.keyboardModifiers() & Qt.KeyboardModifier.AltModifier)
        return self.snap_enabled and not free

    # ------------------------------------------------------ pintura
    def drawBackground(self, painter, rect):
        scene = self.scene()
        w, h = scene.screen_w, scene.screen_h
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.fillRect(rect, self.COLOR_OUTSIDE)
        screen = QRectF(0, 0, w, h)
        painter.fillRect(screen, self.COLOR_SCREEN)
        # Tela do jogo: pixels duros ampliados por vizinho mais próximo (sem suavização).
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        painter.drawImage(screen, scene.pixel_image())
        visible = screen.intersected(rect)
        if not visible.isEmpty() and scene.grid_enabled:
            pen = QPen(self.COLOR_GRID)
            pen.setCosmetic(True)
            pen.setWidth(1)
            painter.setPen(pen)
            lines = []
            step = visible_grid_step(scene.grid_size, self.transform().m11())
            x = math.ceil(visible.left() / step) * step
            while x <= visible.right():
                lines.append(QLineF(x, visible.top(), x, visible.bottom()))
                x += step
            y = math.ceil(visible.top() / step) * step
            while y <= visible.bottom():
                lines.append(QLineF(visible.left(), y, visible.right(), y))
                y += step
            painter.drawLines(lines)
        painter.restore()

    def drawForeground(self, painter, rect):
        super().drawForeground(painter, rect)
        scene = self.scene()
        screen = QRectF(0, 0, scene.screen_w, scene.screen_h)
        # Tudo fora do monitor é escurecido: no jogo isso não aparece.
        painter.save()
        outside = QPainterPath()
        outside.addRect(rect)
        inside = QPainterPath()
        inside.addRect(screen)
        painter.fillPath(outside.subtracted(inside), QBrush(QColor(16, 22, 28, 215)))
        pen = QPen(self.COLOR_BORDER)
        pen.setCosmetic(True)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(screen)
        painter.restore()

        from PySide6.QtCore import QRect
        selected = [it for it in self.scene().selectedItems()
                    if it.data(ROLE_KIND) and it.isVisible()
                    and isinstance(it, (QGraphicsRectItem, QGraphicsEllipseItem, QGraphicsTextItem))]
        single = len(selected) == 1
        for item in selected:
            painter.save()
            painter.resetTransform()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            bounds = self._item_scene_rect(item)
            top_left = self.mapFromScene(bounds.topLeft())
            bottom_right = self.mapFromScene(bounds.bottomRight())
            locked = EditorScene.is_locked(item)
            painter.setPen(QPen(QColor("#F0B35A" if locked else "#55B8FF"), 1, Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRect(top_left, bottom_right))
            painter.setPen(QPen(QColor("#0D2433"), 1))
            painter.setBrush(QBrush(QColor("#EAF6FF")))
            if single and not locked and self._resizable(item):  # texto: tamanho fixo; bloqueado: sem alças
                for point in self._handle_points(item).values():
                    center = self.mapFromScene(point)
                    painter.drawRect(center.x() - 4, center.y() - 4, 8, 8)
            painter.restore()

    # ------------------------------------------------ seleção / alças
    def _selected_item(self):
        """O item selecionado, só quando há exatamente um (alças de redimensionar)."""
        selected = [it for it in self.scene().selectedItems() if it.data(ROLE_KIND)]
        return selected[0] if len(selected) == 1 else None

    def object_at(self, view_pos):
        hit = self.itemAt(view_pos)
        while hit is not None and not hit.data(ROLE_KIND):
            hit = hit.parentItem()
        return hit

    def contextMenuEvent(self, event):
        self.contextRequested.emit(event.globalPos(), self.object_at(event.pos()))
        event.accept()

    ARROW_KEYS = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0), Qt.Key.Key_Up: (0, -1),
                  Qt.Key.Key_Down: (0, 1)}

    def keyPressEvent(self, event):
        """Setas movem 1 px; Shift+setas movem 10 px (sem encaixe: ajuste fino)."""
        if event.key() in self.ARROW_KEYS and not (event.modifiers() & (
                Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)):
            step = 10 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
            dx, dy = self.ARROW_KEYS[event.key()]
            self.nudgeRequested.emit(dx * step, dy * step)
            event.accept()
            return
        super().keyPressEvent(event)

    @staticmethod
    def _item_scene_rect(item):
        return EditorScene.item_geometry_rect(item)

    @staticmethod
    def _resizable(item):
        return isinstance(item, (QGraphicsRectItem, QGraphicsEllipseItem))

    def _handle_points(self, item):
        r = self._item_scene_rect(item)
        return {
            "nw": r.topLeft(), "ne": r.topRight(),
            "sw": r.bottomLeft(), "se": r.bottomRight()
        }

    def _hit_handle(self, pos):
        item = self._selected_item()
        if item is None or not item.data(ROLE_KIND) or not item.isVisible():
            return None
        if not self._resizable(item) or EditorScene.is_locked(item):
            return None
        for name, point in self._handle_points(item).items():
            view_point = self.mapFromScene(point)
            if (view_point - pos).manhattanLength() <= self.HANDLE_RADIUS * 2:
                return name
        return None

    # --------------------------------------------- redimensionamento
    def _begin_resize(self, item, handle, scene_pos):
        self._resize_handle = handle
        self._resize_item = item
        self._resize_start = scene_pos
        r = self._item_scene_rect(item)
        self._resize_origin = (r.x(), r.y(), r.width(), r.height())

    def _update_resize(self, scene_pos):
        item = self._resize_item
        dx = scene_pos.x() - self._resize_start.x()
        dy = scene_pos.y() - self._resize_start.y()
        handle = self._resize_handle
        origin = self._resize_origin
        if isinstance(item, (QGraphicsRectItem, QGraphicsEllipseItem)):
            # Só as bordas arrastadas encaixam na grade de 8 px; a geometria é
            # sempre normalizada (rect em 0,0 e posição em pos) para que Lua e
            # projeto salvo reflitam exatamente o que aparece na tela.
            x, y, w, h = resize_rect(origin, handle, dx, dy, snap=self.effective_snap(),
                                     grid=self.scene().grid_size)
            item.setPos(x, y)
            item.setRect(0, 0, w, h)
        self.viewport().update()

    def _end_resize(self):
        self._resize_handle = None
        self._resize_item = None
        self._resize_start = None
        self._resize_origin = None
        self.viewport().update()

    # ---------------------------------------------------- movimentação
    def _begin_drag(self, view_pos):
        self._drag_items = []
        self._dragging = False
        hit = self.itemAt(view_pos)
        while hit is not None and not hit.data(ROLE_KIND):
            hit = hit.parentItem()
        if hit is None:
            return
        selected = [it for it in self.scene().selectedItems()
                    if it.data(ROLE_KIND) and not EditorScene.is_locked(it)]
        if hit not in selected:
            return                      # objeto bloqueado (ou fora da seleção): não arrasta
        self._drag_items = [(it, QPointF(it.pos())) for it in selected]
        self._drag_anchor = QPointF(hit.pos())
        self._drag_press = self.mapToScene(view_pos)
        self._drag_press_view = view_pos

    def _update_drag(self, view_pos):
        if not self._dragging:
            if (view_pos - self._drag_press_view).manhattanLength() < QApplication.startDragDistance():
                # Um simples clique não pode deslocar (nem encaixar) o objeto.
                for item, origin in self._drag_items:
                    item.setPos(origin)
                return
            self._dragging = True
        current = self.mapToScene(view_pos)
        dx = current.x() - self._drag_press.x()
        dy = current.y() - self._drag_press.y()
        dx, dy = snap_drag_delta(self._drag_anchor.x(), self._drag_anchor.y(),
                                 dx, dy, self.effective_snap(), self.scene().grid_size)
        # Posição sempre calculada a partir da origem do arraste: sobrescreve
        # o deslocamento incremental do Qt e mantém o encaixe estável.
        for item, origin in self._drag_items:
            item.setPos(origin.x() + dx, origin.y() + dy)

    # ----------------------------------------------------------- mouse
    def mousePressEvent(self, event):
        left = event.button() == Qt.MouseButton.LeftButton
        if left:
            pos = event.position().toPoint()
            handle = self._hit_handle(pos)
            item = self._selected_item()
            if handle and item is not None:
                self._begin_resize(item, handle, self.mapToScene(pos))
                event.accept()
                return
        self._drag_items = []
        self._dragging = False
        super().mousePressEvent(event)
        if left:
            self._begin_drag(event.position().toPoint())

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        if self._resize_handle and self._resize_item is not None:
            self._update_resize(self.mapToScene(pos))
            event.accept()
            return
        if self._drag_items and (event.buttons() & Qt.MouseButton.LeftButton):
            super().mouseMoveEvent(event)
            self._update_drag(pos)
            return
        handle = self._hit_handle(pos)
        if handle:
            self.setCursor(Qt.CursorShape.SizeFDiagCursor if handle in ("nw", "se") else Qt.CursorShape.SizeBDiagCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._resize_handle:
            self._end_resize()
            event.accept()
            return
        super().mouseReleaseEvent(event)
        self._drag_items = []
        self._dragging = False
        self.viewport().update()

def _make_align_icon(align, color):
    pm = QPixmap(16, 16)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setPen(QPen(color, 1.5))
    for i, w in enumerate((12, 7, 12, 9)):
        y = 3 + i * 3
        x0 = 2 if align == "left" else (8 - w / 2 if align == "center" else 14 - w)
        p.drawLine(QLineF(x0, y, x0 + w, y))
    p.end()
    return QIcon(pm)


class Inspector(QWidget):
    LABELS = {  # rótulos dos botões de cor conforme o tipo de objeto
        "text": ("Cor do texto", None, None),
        "value": ("Cor do texto", None, None),
        "rect": (None, "Borda", "Preenchimento"),
        "circle": (None, "Borda", "Preenchimento"),
        "line": (None, "Cor da linha", None),
        "progress": ("Cor da barra", "Borda", "Fundo"),
        "gauge": ("Cor do arco", None, "Trilho"),
    }

    def __init__(self, changed):
        super().__init__()
        self.changed = changed
        self.current = None
        self.form = QFormLayout(self)
        self.name = QLabel("Selecione um objeto")
        self.x = QDoubleSpinBox(); self.x.setRange(-1000,1000); self.x.setDecimals(1)
        self.y = QDoubleSpinBox(); self.y.setRange(-1000,1000); self.y.setDecimals(1)
        self.text = QLineEdit()
        self.separator = QLineEdit()
        self.channel = QSpinBox(); self.channel.setRange(1,32)
        self.vmin = QDoubleSpinBox(); self.vmax = QDoubleSpinBox(); self.preview = QDoubleSpinBox()
        for w in (self.vmin, self.vmax, self.preview):
            w.setRange(-1000000, 1000000); w.setDecimals(2)
        self.orientation = QComboBox()
        self.orientation.addItem("Horizontal", "horizontal")
        self.orientation.addItem("Vertical", "vertical")
        self.thickness = QDoubleSpinBox(); self.thickness.setRange(1, 64); self.thickness.setDecimals(1)
        self.stroke_w = QSpinBox(); self.stroke_w.setRange(0, MAX_STROKE_W); self.stroke_w.setSuffix(" px")
        self.stroke_w.setToolTip("Espessura da borda (0 = sem borda). A borda cresce para dentro e o "
                                 "preenchimento nunca passa dela.")
        self.start_deg = QDoubleSpinBox(); self.start_deg.setRange(0, 359); self.start_deg.setDecimals(1)
        self.start_deg.setSuffix("°"); self.start_deg.setWrapping(True)
        self.sweep_deg = QDoubleSpinBox(); self.sweep_deg.setRange(0, 360); self.sweep_deg.setDecimals(1)
        self.sweep_deg.setSuffix("°")
        self.direction = QComboBox()
        self.direction.addItem("Horário", "cw")
        self.direction.addItem("Anti-horário", "ccw")
        self.digits = QSpinBox(); self.digits.setRange(0, 12); self.digits.setSpecialValueText("Auto")
        self.decimals = QSpinBox(); self.decimals.setRange(0, 6)
        self.suffix = QLineEdit()
        self.align_widget = QWidget()
        align_layout = QHBoxLayout(self.align_widget)
        align_layout.setContentsMargins(0, 0, 0, 0)
        align_layout.setSpacing(4)
        self.align_group = QButtonGroup(self.align_widget)
        self.align_group.setExclusive(True)
        self.align_buttons = {}
        icon_color = self.palette().color(self.foregroundRole())
        align_tips = {
            "left": "Esquerda (amplia para a direita)",
            "center": "Centralizado (permanece centralizado)",
            "right": "Direita (amplia para a esquerda)",
        }
        for key in VALUE_ALIGNS:
            btn = QToolButton(self.align_widget)
            btn.setCheckable(True)
            btn.setIcon(_make_align_icon(key, icon_color))
            btn.setToolTip(align_tips[key])
            btn.setFixedSize(30, 24)
            btn.setStyleSheet(
                "QToolButton { border: 1px solid palette(mid); border-radius: 4px; }"
                "QToolButton:checked { background: rgba(105, 217, 244, 70); border-color: #69D9F4; }"
            )
            self.align_group.addButton(btn)
            self.align_buttons[key] = btn
            align_layout.addWidget(btn)
        align_layout.addStretch()
        self.align_buttons["left"].setChecked(True)
        self.color_btn = QPushButton("Cor")
        self.stroke_btn = QPushButton("Cor da borda")
        self.fill_btn = QPushButton("Escolher preenchimento")
        self.fill_clear_btn = QPushButton("Remover preenchimento")
        self.color_btn.clicked.connect(self.pick_color)
        self.stroke_btn.clicked.connect(self.pick_stroke)
        self.fill_btn.clicked.connect(self.pick_fill)
        self.fill_clear_btn.clicked.connect(self.clear_fill)
        self.form.addRow(self.name)
        self.form.addRow("X", self.x); self.form.addRow("Y", self.y)
        self.form.addRow("Texto", self.text)
        self.form.addRow("Separador", self.separator)
        self.form.addRow("Canal Composite (número)", self.channel)
        self.form.addRow("Valor mínimo", self.vmin)
        self.form.addRow("Valor máximo", self.vmax)
        self.form.addRow("Pré-visualização", self.preview)
        self.form.addRow("Sentido", self.orientation)
        self.form.addRow("Espessura do arco", self.thickness)
        self.form.addRow("Espessura da borda", self.stroke_w)
        self.form.addRow("Ângulo inicial", self.start_deg)
        self.form.addRow("Abertura do arco", self.sweep_deg)
        self.form.addRow("Direção", self.direction)
        self.form.addRow("Dígitos inteiros", self.digits)
        self.form.addRow("Casas decimais", self.decimals)
        self.form.addRow("Sufixo", self.suffix)
        self.form.addRow("Alinhamento", self.align_widget)
        self.form.addRow("Cor", self.color_btn)
        self.form.addRow("Borda", self.stroke_btn)
        self.form.addRow("Preenchimento", self.fill_btn)
        self.form.addRow("", self.fill_clear_btn)
        self._optional = [self.text, self.separator, self.channel, self.vmin, self.vmax, self.preview,
                          self.orientation, self.thickness, self.stroke_w, self.start_deg, self.sweep_deg, self.direction,
                          self.digits, self.decimals, self.suffix,
                          self.align_widget, self.color_btn, self.stroke_btn, self.fill_btn, self.fill_clear_btn]
        self._inputs = [self.x, self.y, self.text, self.separator, self.channel, self.vmin, self.vmax,
                        self.preview, self.orientation, self.thickness, self.stroke_w, self.start_deg, self.sweep_deg,
                        self.direction, self.digits, self.decimals,
                        self.suffix, self.align_group]
        for w in (self.x, self.y, self.channel, self.vmin, self.vmax, self.preview,
                  self.thickness, self.stroke_w, self.start_deg, self.sweep_deg, self.digits, self.decimals):
            w.valueChanged.connect(self.apply)
        self.orientation.currentIndexChanged.connect(self.apply)
        self.direction.currentIndexChanged.connect(self.apply)
        self.align_group.buttonClicked.connect(self.apply)
        self.text.textChanged.connect(self.apply)
        self.separator.textChanged.connect(self.apply)
        self.suffix.textChanged.connect(self.apply)
        self.vmin.setToolTip("Valor do canal que corresponde a 0%")
        self.vmax.setToolTip("Valor do canal que corresponde a 100%")
        self.preview.setToolTip("Valor usado só para desenhar no editor; não vai para o Lua")
        self.separator.setToolTip("Texto entre o rótulo e o número (ignorado se o rótulo estiver vazio)")
        self.digits.setToolTip("Mínimo de dígitos inteiros com zeros à esquerda (Auto = sem zeros extras)")
        self._show_rows(None)

    def _row_label(self, widget, text):
        label = self.form.labelForField(widget)
        if label is not None:
            label.setText(text)

    def _current_align(self):
        for key, btn in self.align_buttons.items():
            if btn.isChecked():
                return key
        return "left"

    def _set_align_ui(self, align):
        key = align if align in self.align_buttons else "left"
        self.align_buttons[key].setChecked(True)

    def _show_rows(self, kind):
        visible = {
            "text": {self.text, self.color_btn},
            "value": {self.text, self.separator, self.channel, self.digits, self.decimals,
                      self.suffix, self.preview, self.align_widget, self.color_btn},
            "rect": {self.stroke_btn, self.stroke_w, self.fill_btn, self.fill_clear_btn},
            "circle": {self.stroke_btn, self.stroke_w, self.fill_btn, self.fill_clear_btn},
            "line": {self.stroke_btn, self.stroke_w},
            "progress": {self.channel, self.vmin, self.vmax, self.preview, self.orientation, self.stroke_w,
                         self.color_btn, self.stroke_btn, self.fill_btn, self.fill_clear_btn},
            "gauge": {self.channel, self.vmin, self.vmax, self.preview, self.thickness,
                      self.start_deg, self.sweep_deg, self.direction,
                      self.color_btn, self.fill_btn, self.fill_clear_btn},
        }.get(kind, set())
        for w in self._optional:
            self.form.setRowVisible(w, w in visible)
        self.x.setEnabled(kind is not None); self.y.setEnabled(kind is not None)
        if kind:
            color, stroke, fill = self.LABELS[kind]
            if color: self._row_label(self.color_btn, color)
            if stroke: self._row_label(self.stroke_btn, stroke)
            if fill: self._row_label(self.fill_btn, fill)
            self._row_label(self.text, "Rótulo" if kind == "value" else "Texto")

    def set_multi(self, count):
        """Várias seleções: o painel só informa; edições são feitas por comandos (mover, inverter...)."""
        self.current = None
        self.setEnabled(False)
        self.name.setText(f"{count} objetos selecionados")
        self._show_rows(None)

    def set_item(self, item):
        self.current = None
        self.setEnabled(True)
        if not item or not item.data(ROLE_KIND):
            self.name.setText("Selecione um objeto")
            self._show_rows(None)
            return
        kind = item.data(ROLE_KIND)
        locked = bool(item.data(ROLE_LOCKED))
        self.name.setText(f"Objeto: {item.data(ROLE_LAYER_NAME) or kind}" + ("  🔒 bloqueado" if locked else ""))
        self.setEnabled(not locked)
        self._show_rows(kind)
        for w in self._inputs:
            w.blockSignals(True)
        self.x.setValue(item.pos().x()); self.y.setValue(item.pos().y())
        self.text.setText(item.toPlainText() if kind in ("text", "value") else "")
        self.channel.setValue(int(item.data(ROLE_CHANNEL) or 1))
        if kind in STROKE_KINDS:
            self.stroke_w.setMinimum(1 if kind == "line" else 0)
            self.stroke_w.setValue(normalize_stroke_w(item.data(ROLE_STROKE_W), kind))
            self._row_label(self.stroke_w, "Espessura da linha" if kind == "line" else "Espessura da borda")
        if kind in ("progress", "gauge"):
            ex = merged_extra(kind, item.data(ROLE_EXTRA))
            self.vmin.setValue(ex["min"]); self.vmax.setValue(ex["max"]); self.preview.setValue(ex["preview"])
            if kind == "progress":
                self.orientation.setCurrentIndex(max(0, self.orientation.findData(ex["orientation"])))
            else:
                self.thickness.setValue(ex["thickness"])
                self.start_deg.setValue(ex["start_deg"]); self.sweep_deg.setValue(ex["sweep_deg"])
                self.direction.setCurrentIndex(max(0, self.direction.findData(ex["direction"])))
        if kind == "value":
            ex = merged_extra(kind, item.data(ROLE_EXTRA))
            self.separator.setText(ex["separator"])
            self.digits.setValue(int(ex["digits"]))
            self.decimals.setValue(int(ex["decimals"]))
            self.suffix.setText(ex["suffix"])
            self.preview.setValue(ex["preview"])
            self._set_align_ui(ex["align"])
        for w in self._inputs:
            w.blockSignals(False)
        self.current = item
        self._refresh_fill_buttons()

    def _refresh_fill_buttons(self):
        item = self.current
        has_fill = bool(item and item.data(ROLE_FILL))
        self.fill_btn.setText("Alterar cor" if has_fill else "Escolher cor")
        self.fill_clear_btn.setText("Remover")
        self.fill_clear_btn.setEnabled(has_fill)

    def sync_position(self):
        """Mantém X/Y iguais à posição real do objeto após arrastar/redimensionar
        (senão editar só o X reaplicaria um Y desatualizado)."""
        item = self.current
        if not item or not item.data(ROLE_KIND) or item.scene() is None:
            return
        if self.x.hasFocus() or self.y.hasFocus():
            return
        p = item.pos()
        if abs(self.x.value() - p.x()) < 0.05 and abs(self.y.value() - p.y()) < 0.05:
            return
        self.x.blockSignals(True); self.y.blockSignals(True)
        self.x.setValue(p.x()); self.y.setValue(p.y())
        self.x.blockSignals(False); self.y.blockSignals(False)

    def pick_color(self):
        if not self.current:
            return
        c = QColorDialog.getColor(QColor(self.current.data(ROLE_COLOR) or "#FFFFFF"), self)
        if not c.isValid():
            return
        self.set_color(c)

    def set_color(self, c):
        self.current.setData(ROLE_COLOR, c.name().upper())
        if isinstance(self.current, QGraphicsTextItem):
            self.current.setDefaultTextColor(c)
        self.current.update()
        self.changed()

    def pick_stroke(self):
        if not self.current or not self.current.data(ROLE_KIND) in ("rect","circle","line","progress"):
            return
        initial = QColor(self.current.data(ROLE_STROKE) or "#69D9F4")
        c = QColorDialog.getColor(initial, self, "Cor da borda")
        if not c.isValid(): return
        self.set_stroke(c)

    def set_stroke(self, c):
        self.current.setData(ROLE_STROKE, c.name().upper())
        if self.current.data(ROLE_KIND) in ("rect", "circle", "line"):
            pen = self.current.pen(); pen.setColor(c); self.current.setPen(pen)
        self.current.update()
        self.changed()

    def pick_fill(self):
        if not self.current or self.current.data(ROLE_KIND) not in ("rect","circle","progress","gauge"):
            return
        initial = QColor(self.current.data(ROLE_FILL) or DEFAULT_TRACK)
        c = QColorDialog.getColor(initial, self, "Cor do preenchimento")
        if not c.isValid(): return
        self.set_fill(c)

    def set_fill(self, c):
        self.current.setData(ROLE_FILL, c.name().upper())
        if self.current.data(ROLE_KIND) in ("rect", "circle"):
            self.current.setBrush(QBrush(c))
        self.current.update()
        self._refresh_fill_buttons()
        self.changed()

    def clear_fill(self):
        if not self.current or self.current.data(ROLE_KIND) not in ("rect","circle","progress","gauge"):
            return
        self.current.setData(ROLE_FILL, None)
        if self.current.data(ROLE_KIND) in ("rect", "circle"):
            self.current.setBrush(QBrush(Qt.BrushStyle.NoBrush))
        self.current.update()
        self._refresh_fill_buttons()
        self.changed()

    def apply(self, *_):
        item = self.current
        if not item:
            return
        kind = item.data(ROLE_KIND)
        old_w = text_size(item.display_text())[0] if kind == "value" else 0
        old_x = self.x.value()
        item.setPos(old_x, self.y.value())
        if kind in ("text", "value"):
            item.setPlainText(self.text.text())
        if kind in CHANNEL_KINDS:
            item.setData(ROLE_CHANNEL, self.channel.value())
        if kind in STROKE_KINDS:
            item.setData(ROLE_STROKE_W, normalize_stroke_w(self.stroke_w.value(), kind))
        if kind == "value":
            ex = merged_extra(kind, item.data(ROLE_EXTRA))
            ex["separator"] = self.separator.text()
            ex["digits"] = self.digits.value()
            ex["decimals"] = self.decimals.value()
            ex["suffix"] = self.suffix.text()
            ex["preview"] = self.preview.value()
            ex["align"] = self._current_align()
            item.setData(ROLE_EXTRA, ex)
        elif kind in ("progress", "gauge"):
            ex = merged_extra(kind, item.data(ROLE_EXTRA))
            ex["min"], ex["max"], ex["preview"] = self.vmin.value(), self.vmax.value(), self.preview.value()
            if kind == "progress":
                ex["orientation"] = self.orientation.currentData() or "horizontal"
            else:
                ex["thickness"] = self.thickness.value()
                ex["start_deg"] = self.start_deg.value()
                ex["sweep_deg"] = self.sweep_deg.value()
                ex["direction"] = self.direction.currentData() or "cw"
            item.setData(ROLE_EXTRA, ex)
        if isinstance(item, GameTextItem):
            item.refresh()
        if kind == "value":
            new_w = text_size(item.display_text())[0]
            if new_w != old_w:
                align = ex["align"]
                if align == "center":
                    new_x = round(old_x + (old_w - new_w) / 2.0, 2)
                elif align == "right":
                    new_x = round(old_x + (old_w - new_w), 2)
                else:
                    new_x = old_x
                if new_x != old_x:
                    item.setPos(new_x, self.y.value())
                    self.x.blockSignals(True)
                    self.x.setValue(new_x)
                    self.x.blockSignals(False)
        item.update()
        self.changed()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} {APP_VERSION} — Editor visual")
        self.resize(1280, 800)
        self.scene = EditorScene(self)
        self.view = CanvasView(self.scene)
        self.inspector = Inspector(self.update_status)
        self.project_path = None
        self.limit = DEFAULT_LIMIT
        self.snap_enabled = True
        self.history = []
        self.history_index = -1
        self._history_restoring = False
        self._history_timer = QTimer(self)
        self._history_timer.setSingleShot(True)
        self._history_timer.timeout.connect(self.capture_history)

        # --- painéis (QDockWidget): arrastar, redimensionar, destacar, agrupar em abas, ocultar
        self.view.setMinimumSize(320, 240)           # a área de edição nunca é "engolida" pelos painéis
        self.setCentralWidget(self.view)
        self.setDockOptions(QMainWindow.DockOption.AnimatedDocks | QMainWindow.DockOption.AllowNestedDocks
                            | QMainWindow.DockOption.AllowTabbedDocks | QMainWindow.DockOption.GroupedDragging)
        self.setTabPosition(Qt.DockWidgetArea.AllDockWidgetAreas, QTabWidget.TabPosition.North)

        tools = QWidget(); tl = QBoxLayout(QBoxLayout.Direction.TopToBottom, tools)
        self.tools_widget, self.tools_layout, self._tool_seps = tools, tl, []
        tl.setContentsMargins(6, 6, 6, 6); tl.setSpacing(4)
        self.tool_buttons = {}
        self._tip_style = TipDelayStyle()           # mantém referência (o Qt não assume a posse)
        icon_color = self.palette().color(self.foregroundRole())
        specs = {s[0]: s for s in TOOL_SPECS}
        for gi, group in enumerate(TOOL_GROUPS):
            if gi:
                sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine); sep.setFrameShadow(QFrame.Shadow.Plain)
                tl.addWidget(sep); self._tool_seps.append(sep)
            for kind in group:
                _, label, key, icon_name = specs[kind]
                b = QToolButton()
                b.setIcon(make_icon(icon_name, icon_color)); b.setIconSize(QSize(20, 20))
                b.setFixedSize(36, 36)
                b.setStyle(self._tip_style)
                b.setToolTip(f"{label} ({key})")
                b.setStatusTip(f"Adicionar {label.lower()} ({key})")
                b.setAccessibleName(label)
                b.setStyleSheet(
                    "QToolButton { border: 1px solid transparent; border-radius: 4px; }"
                    "QToolButton:hover { background: rgba(255, 255, 255, 20); border-color: palette(mid); }"
                    "QToolButton:pressed { background: rgba(105, 217, 244, 70); border-color: #69D9F4; }"
                    "QToolButton:focus { border-color: #69D9F4; }")
                b.clicked.connect(lambda checked=False, k=kind: self.add_tool(k))
                tl.addWidget(b, 0, Qt.AlignmentFlag.AlignCenter)
                self.tool_buttons[kind] = b
        tl.addStretch()
        self.set_tools_orientation(Qt.DockWidgetArea.LeftDockWidgetArea)

        monitor = QWidget(); ml = QVBoxLayout(monitor)
        self.resolution = QComboBox()
        self.resolution.addItems(["32 × 32","32 × 64","32 × 96","64 × 64","64 × 96","96 × 96","160 × 96","288 × 160"])
        self.resolution.setCurrentText("288 × 160")
        self.resolution.currentTextChanged.connect(self.change_resolution)
        ml.addWidget(self.resolution)
        ml.addStretch()

        props = QScrollArea(); props.setWidgetResizable(True); props.setFrameShape(QFrame.Shape.NoFrame)
        props.setWidget(self.inspector)

        layers = QWidget(); ll = QVBoxLayout(layers)
        self.layers = QListWidget()
        self.layers.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.layers.currentRowChanged.connect(self.layer_selected)
        ll.addWidget(self.layers, 1)
        layer_buttons = QHBoxLayout()
        self.layer_up_btn = QPushButton(); self.layer_down_btn = QPushButton()
        _lc = self.palette().color(self.foregroundRole())
        for _b, _n, _t in ((self.layer_up_btn, "arrow_up", "Mover camada para cima"),
                           (self.layer_down_btn, "arrow_down", "Mover camada para baixo")):
            _b.setIcon(make_icon(_n, _lc)); _b.setToolTip(_t); _b.setAccessibleName(_t)
        self.layer_visibility_btn = QPushButton("Ocultar")
        self.layer_rename_btn = QPushButton("Renomear")
        self.layer_lock_btn = QPushButton("Bloquear")
        self.layer_lock_btn.clicked.connect(self.toggle_lock_selected)
        self.layer_up_btn.clicked.connect(lambda: self.move_layer(-1))
        self.layer_down_btn.clicked.connect(lambda: self.move_layer(1))
        self.layer_visibility_btn.clicked.connect(self.toggle_layer_visibility)
        self.layer_rename_btn.clicked.connect(self.rename_layer)
        for btn in (self.layer_up_btn, self.layer_down_btn):
            btn.setMaximumWidth(42)
            layer_buttons.addWidget(btn)
        layer_buttons.addStretch()
        ll.addLayout(layer_buttons)
        ll.addWidget(self.layer_visibility_btn)
        ll.addWidget(self.layer_lock_btn)
        ll.addWidget(self.layer_rename_btn)

        self.docks = {}
        for key, title, widget, area, min_w in [
                ("tools", "Ferramentas", tools, Qt.DockWidgetArea.LeftDockWidgetArea, 0),
                ("monitor", "Monitor", monitor, Qt.DockWidgetArea.RightDockWidgetArea, 150),
                ("props", "Propriedades", props, Qt.DockWidgetArea.RightDockWidgetArea, 275),
                ("layers", "Camadas", layers, Qt.DockWidgetArea.RightDockWidgetArea, 200)]:
            dock = QDockWidget(title, self)
            dock.setObjectName(f"dock_{key}")          # obrigatório para salvar/restaurar o layout
            dock.setWidget(widget)
            widget.setMinimumWidth(min_w)
            dock.setAllowedAreas(Qt.DockWidgetArea.AllDockWidgetAreas)
            self.addDockWidget(area, dock)
            self.docks[key] = dock
            dock.dockLocationChanged.connect(self.layout_changed)
            dock.topLevelChanged.connect(self.layout_changed)
            dock.visibilityChanged.connect(self.layout_changed)
        # Ferramentas: coluna estreita à esquerda, título na vertical (não gasta largura); o seletor de
        # resolução fica na coluna da direita, que já é larga.
        self.docks["tools"].setFeatures(self.docks["tools"].features() | QDockWidget.DockWidgetFeature.DockWidgetVerticalTitleBar)
        self.docks["tools"].dockLocationChanged.connect(self.set_tools_orientation)
        self.set_tools_orientation(Qt.DockWidgetArea.LeftDockWidgetArea)
        self.resizeDocks([self.docks["monitor"], self.docks["props"], self.docks["layers"]], [70, 380, 250], Qt.Orientation.Vertical)
        self.resizeDocks([self.docks["tools"], self.docks["props"]], [70, 290], Qt.Orientation.Horizontal)
        self._layout_timer = QTimer(self)
        self._layout_timer.setSingleShot(True)
        self._layout_timer.timeout.connect(self.save_layout)
        self._default_state = self.saveState(LAYOUT_VERSION)       # disposição de fábrica
        self._default_geometry = self.saveGeometry()
        self._layout_ready = True
        self.create_window_menu()

        self.scene.selectionChanged.connect(self.selection_changed)
        self.view.contextRequested.connect(self.show_context_menu)
        self.view.nudgeRequested.connect(self.nudge)
        self.install_edit_shortcuts()
        self.scene.changed.connect(lambda *_: self.update_status())
        self.scene.changed.connect(lambda *_: self.inspector.sync_position())
        self.scene.changed.connect(lambda *_: self.schedule_history())
        self.refresh_layers()
        self.create_toolbar()
        self.capture_history(force=True)
        self.setStatusBar(QStatusBar())
        self.update_status()

    # ------------------------------------------------------ painéis / menu Janela
    def create_window_menu(self):
        menu = self.menuBar().addMenu("Janela")
        self.window_menu = menu
        for key in ("tools", "monitor", "props", "layers"):
            menu.addAction(self.docks[key].toggleViewAction())      # mostrar/ocultar (nativo)
        menu.addSeparator()
        self.restore_layout_action = QAction("Restaurar layout padrão", self)
        self.restore_layout_action.triggered.connect(self.restore_default_layout)
        menu.addAction(self.restore_layout_action)

    def set_tools_orientation(self, area):
        """Barra de ferramentas em coluna (esquerda/direita) ou em linha (topo/base)."""
        horizontal = area in (Qt.DockWidgetArea.TopDockWidgetArea, Qt.DockWidgetArea.BottomDockWidgetArea)
        box = QBoxLayout.Direction.LeftToRight if horizontal else QBoxLayout.Direction.TopToBottom
        self.tools_layout.setDirection(box)
        for sep in self._tool_seps:
            sep.setFrameShape(QFrame.Shape.VLine if horizontal else QFrame.Shape.HLine)
            sep.setFrameShadow(QFrame.Shadow.Plain)
        side = 36 + 12                                     # botão + margens
        w = self.tools_widget
        w.setMinimumSize(0, 0); w.setMaximumSize(16777215, 16777215)
        if horizontal:
            w.setFixedHeight(side)
        else:
            w.setFixedWidth(side)

    def layout_changed(self, *_):
        if getattr(self, "_layout_ready", False):
            self._layout_timer.start(400)           # salva sozinho, sem martelar o disco

    def closeEvent(self, event):
        self.save_layout()
        super().closeEvent(event)

    def save_layout(self):
        if not getattr(self, "persist_settings", False):
            return
        st = self._settings()
        st.setValue("layout/version", LAYOUT_VERSION)
        st.setValue("layout/state", self.saveState(LAYOUT_VERSION))
        st.setValue("layout/geometry", self.saveGeometry())
        st.sync()

    def load_layout(self):
        """Restaura a disposição salva. Retorna False (e usa a padrão) se não houver ou for incompatível."""
        st = self._settings()
        try:
            ok = (int(st.value("layout/version", 0)) == LAYOUT_VERSION)
        except (TypeError, ValueError):
            ok = False
        state, geometry = st.value("layout/state"), st.value("layout/geometry")
        if ok and state is not None:
            if geometry is not None:
                self.restoreGeometry(geometry)
            ok = bool(self.restoreState(state, LAYOUT_VERSION))
        else:
            ok = False
        if not ok:
            self.restore_default_layout(save=False)
        self.rescue_docks()
        return ok

    def restore_default_layout(self, save=True):
        for dock in self.docks.values():
            dock.setFloating(False)
            dock.show()
        self.restoreState(self._default_state, LAYOUT_VERSION)
        for dock in self.docks.values():
            dock.setFloating(False)
            dock.show()
        self.rescue_docks()
        if save:
            self.layout_changed()

    def rescue_docks(self):
        """Painéis flutuantes fora de qualquer tela (monitor removido, layout antigo) voltam à janela."""
        screens = [s.availableGeometry() for s in QApplication.screens()] or [QRect(0, 0, 1280, 800)]
        for dock in self.docks.values():
            if not dock.isFloating():
                continue
            g = dock.frameGeometry()
            if not any(g.intersects(r) and g.intersected(r).width() > 60 and g.intersected(r).height() > 30
                       for r in screens):
                top_left = self.mapToGlobal(QPoint(60, 80))
                dock.move(top_left)

    def create_toolbar(self):
        tb = QToolBar("Projeto"); self.addToolBar(tb)
        for label, fn in [("Novo",self.new_project),("Abrir",self.open_project),("Salvar",self.save_project),
                          ("Desfazer",self.undo),("Refazer",self.redo),("Excluir",self.delete_selected),
                          ("Exportar Lua",self.export_lua),("Guia de montagem",self.show_wiring)]:
            a = QAction(label, self); a.triggered.connect(fn); tb.addAction(a)
            if label == "Desfazer": a.setShortcut("Ctrl+Z")
            if label == "Refazer": a.setShortcut("Ctrl+Y")
        self.grid_action = QAction("Exibir grade", self)
        self.grid_action.setCheckable(True); self.grid_action.setChecked(True)
        self.grid_action.setToolTip("Mostra ou esconde as linhas da grade (não altera o encaixe)")
        self.grid_action.triggered.connect(self.toggle_grid_visible)
        tb.addAction(self.grid_action)
        self.snap_action = QAction(f"Encaixe: ligado ({self.scene.grid_size} px)", self)
        self.snap_action.setCheckable(True); self.snap_action.setChecked(True)
        self.snap_action.setToolTip("Encaixa objetos na grade ao criar, mover e redimensionar. "
                                    "Segure Alt para mover livremente.")
        self.snap_action.triggered.connect(self.toggle_snap)
        tb.addAction(self.snap_action)
        self.grid_combo = QComboBox()
        self.grid_combo.setToolTip("Espaçamento da grade / encaixe (px)")
        for g in GRID_CHOICES:
            self.grid_combo.addItem(f"Grade {g} px", g)
        self.grid_combo.addItem("Grade personalizada…", -1)
        self.grid_combo.setCurrentIndex(GRID_CHOICES.index(GRID_SIZE))
        self.grid_combo.activated.connect(self._grid_combo_activated)
        tb.addWidget(self.grid_combo)
        # Delete só vale com o foco no canvas ou na lista de camadas (não rouba a tecla
        # dos campos de texto/números do painel de propriedades).
        for widget in (self.view, self.layers):
            sc = QShortcut(QKeySequence(Qt.Key.Key_Delete), widget)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(self.delete_selected)
        self.limit_action = QAction(f"Limite por bloco: {self.limit}", self)
        self.limit_action.triggered.connect(self.cycle_limit)
        tb.addAction(self.limit_action)
        fit_action = QAction("Ajustar zoom", self)
        fit_action.setShortcut("Ctrl+0")
        fit_action.triggered.connect(self.view.fit_screen)
        tb.addAction(fit_action)

    # ------------------------------------------------------------------
    # Comandos de edição: o menu de contexto, os atalhos e os botões chamam ESTES métodos.
    # ------------------------------------------------------------------
    _clipboard = None          # lista de objetos copiados (reserva se a área de transferência do sistema falhar)
    _paste_count = 0

    def selected_objects(self):
        items = [it for it in self.scene.selectedItems() if it.data(ROLE_KIND)]
        return sorted(items, key=lambda it: it.zValue())

    def editable_selected(self):
        return [it for it in self.selected_objects() if not EditorScene.is_locked(it)]

    def _commit(self, message=None):
        """Fecha um comando: atualiza a interface e registra UM passo no desfazer."""
        self.view._drag_items = []
        self.view._dragging = False
        self.refresh_layers()
        self.update_status()
        self.view.viewport().update()
        self._history_timer.stop()
        self.capture_history()
        if message:
            self.statusBar().showMessage(message, 3000)

    def _select_items(self, items):
        self.scene.blockSignals(True)
        self.scene.clearSelection()
        for it in items:
            it.setSelected(True)
        self.scene.blockSignals(False)
        self.selection_changed()

    def copy_selected(self):
        items = self.selected_objects()
        if not items:
            return False
        objs = [edit_ops.clone(self.scene.item_to_dict(it)) for it in items]
        self._clipboard = objs
        self._paste_count = 0
        QApplication.clipboard().setText(edit_ops.dump(objs))
        self.statusBar().showMessage(f"{len(objs)} objeto(s) copiado(s).", 3000)
        return True

    def cut_selected(self):
        items = self.editable_selected()
        if not items:
            return
        if len(items) != len(self.selected_objects()):
            self.statusBar().showMessage("Objetos bloqueados não podem ser recortados.", 3000)
            return
        self.copy_selected()
        self.delete_selected()

    def _clipboard_objects(self):
        objs = edit_ops.load(QApplication.clipboard().text())
        return objs if objs else self._clipboard

    def can_paste(self):
        return bool(self._clipboard_objects())

    def _spawn(self, objs, dx, dy):
        """Cria cópias independentes (sem referências compartilhadas), acima de tudo, e as seleciona."""
        top = max([it.zValue() for it in self.scene.items() if it.data(ROLE_KIND)] or [0])
        new = []
        warnings = []
        for i, o in enumerate(objs):
            c = edit_ops.offset(o, dx, dy)
            c.pop("locked", None)                   # a cópia nasce desbloqueada
            c["z"] = top + 1 + i
            c["visible"] = True
            item = self._item_from_object(c, PROJECT_FORMAT_VERSION, warnings)
            if item is not None:
                new.append(item)
        self._select_items(new)
        return new

    def paste(self):
        objs = self._clipboard_objects()
        if not objs:
            return []
        self._paste_count += 1
        step = edit_ops.paste_step(self.scene.grid_size) * self._paste_count
        new = self._spawn(objs, step, step)
        self._commit(f"{len(new)} objeto(s) colado(s).")
        return new

    def duplicate_selected(self):
        items = self.selected_objects()
        if not items:
            return []
        objs = [self.scene.item_to_dict(it) for it in items]
        step = edit_ops.paste_step(self.scene.grid_size)
        new = self._spawn(objs, step, step)
        self._commit(f"{len(new)} objeto(s) duplicado(s).")
        return new

    def delete_selected(self):
        """Exclui os objetos selecionados (Delete / botão Excluir). Bloqueados são preservados."""
        selected = self.selected_objects()
        items = [it for it in selected if not EditorScene.is_locked(it)]
        if not items:
            if selected:
                self.statusBar().showMessage("Objetos bloqueados não podem ser excluídos.", 3000)
            return
        self.view._drag_items = []
        self.view._dragging = False
        for item in items:
            self.scene.removeItem(item)
        self.inspector.set_item(None)
        self._commit(f"{len(items)} objeto(s) excluído(s).")

    def select_all(self):
        self._select_items([it for it in self.scene.items() if it.data(ROLE_KIND) and it.isVisible()])

    def flip_selected(self, axis):
        count = 0
        for item in self.editable_selected():
            d = self.scene.item_to_dict(item)
            if not edit_ops.can_flip(d["kind"], axis):
                continue
            changes = edit_ops.flip_changes(d, axis)
            if not changes:
                continue
            self._apply_changes(item, changes)
            count += 1
        self.selection_changed()
        self._commit("Objeto(s) invertido(s)." if count else None)
        return count

    def _apply_changes(self, item, changes):
        if "x" in changes or "y" in changes:
            item.setPos(changes.get("x", item.pos().x()), changes.get("y", item.pos().y()))
        if "x2" in changes or "y2" in changes:
            l = item.line()
            item.setLine(0, 0, changes.get("x2", l.x2()), changes.get("y2", l.y2()))
        if "extra" in changes:
            item.setData(ROLE_EXTRA, changes["extra"])

    def bring_to_front(self):
        items = self.selected_objects()
        if not items:
            return
        others = [it.zValue() for it in self.scene.items() if it.data(ROLE_KIND) and it not in items]
        top = max(others or [0])
        for i, it in enumerate(items):
            it.setZValue(top + 1 + i)
        self._commit()

    def send_to_back(self):
        items = self.selected_objects()
        if not items:
            return
        others = [it.zValue() for it in self.scene.items() if it.data(ROLE_KIND) and it not in items]
        bottom = min(others or [0])
        for i, it in enumerate(items):
            it.setZValue(bottom - len(items) + i)
        self._commit()

    def toggle_lock_selected(self):
        items = self.selected_objects()
        if not items:
            return
        lock = any(not EditorScene.is_locked(it) for it in items)
        for it in items:
            self.scene.set_locked(it, lock)
        self.selection_changed()
        self._commit("Objeto(s) bloqueado(s)." if lock else "Objeto(s) desbloqueado(s).")

    def nudge(self, dx, dy):
        items = self.editable_selected()
        if not items:
            return
        for it in items:
            it.setPos(it.pos().x() + dx, it.pos().y() + dy)
        self.inspector.sync_position()
        self.view.viewport().update()
        self.schedule_history()          # várias setas seguidas viram um único passo

    # ------------------------------------------------------ menu de contexto
    def context_menu(self, hit=None):
        """Monta o menu conforme o objeto sob o cursor e a seleção atual (sem executar nada)."""
        if hit is not None and hit.data(ROLE_KIND) and hit not in self.scene.selectedItems():
            self._select_items([hit])          # botão direito num objeto não selecionado o seleciona
        sel = self.selected_objects()
        editable = self.editable_selected()
        menu = QMenu(self)
        def add(label, shortcut, fn, enabled=True):
            act = menu.addAction(f"{label}\t{shortcut}" if shortcut else label)
            act.setEnabled(bool(enabled))
            act.triggered.connect(lambda _=False, f=fn: f())
            return act
        if sel:
            add("Duplicar", "Ctrl+D", self.duplicate_selected)
            add("Copiar", "Ctrl+C", self.copy_selected)
            add("Recortar", "Ctrl+X", self.cut_selected, editable and len(editable) == len(sel))
        add("Colar", "Ctrl+V", self.paste, self.can_paste())
        if sel:
            add("Excluir", "Delete", self.delete_selected, editable)
            menu.addSeparator()
            flip_h = [it for it in editable if edit_ops.can_flip(it.data(ROLE_KIND), "h")]
            flip_v = [it for it in editable if edit_ops.can_flip(it.data(ROLE_KIND), "v")]
            add("Inverter horizontalmente", "", lambda: self.flip_selected("h"), flip_h)
            add("Inverter verticalmente", "", lambda: self.flip_selected("v"), flip_v)
            menu.addSeparator()
            add("Trazer para frente", "Ctrl+]", self.bring_to_front)
            add("Enviar para trás", "Ctrl+[", self.send_to_back)
            menu.addSeparator()
            all_locked = all(EditorScene.is_locked(it) for it in sel)
            add("Desbloquear" if all_locked else "Bloquear", "Ctrl+L", self.toggle_lock_selected)
        else:
            menu.addSeparator()
        add("Selecionar tudo", "Ctrl+A", self.select_all, any(it.data(ROLE_KIND) for it in self.scene.items()))
        return menu

    def show_context_menu(self, global_pos, hit):
        self.context_menu(hit).exec(global_pos)

    def install_edit_shortcuts(self):
        """Atalhos só valem com o foco na área de edição ou na lista de camadas: nunca roubam
        teclas dos campos de texto/número do painel de propriedades."""
        keys = [("Ctrl+C", self.copy_selected), ("Ctrl+X", self.cut_selected), ("Ctrl+V", self.paste),
                ("Ctrl+D", self.duplicate_selected), ("Ctrl+A", self.select_all),
                ("Ctrl+L", self.toggle_lock_selected), ("Ctrl+]", self.bring_to_front),
                ("Ctrl+[", self.send_to_back)]
        for widget in (self.view, self.layers):
            for seq, fn in keys:
                sc = QShortcut(QKeySequence(seq), widget)
                sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
                sc.activated.connect(fn)
        # Atalhos de letra das ferramentas: só na área de edição e na barra de ferramentas (nunca
        # no painel de propriedades nem na lista de camadas, onde o usuário digita).
        for widget in (self.view, self.docks["tools"]):
            for kind, _label, letter, _icon in TOOL_SPECS:
                sc = QShortcut(QKeySequence(letter), widget)
                sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
                sc.activated.connect(lambda k=kind: self.add_tool(k))

    LIMIT_CHOICES = (4096, 8192)

    def set_limit(self, limit):
        self.limit = int(limit) if int(limit) in self.LIMIT_CHOICES else DEFAULT_LIMIT
        self.limit_action.setText(f"Limite por bloco: {self.limit}")
        self.update_status()

    def cycle_limit(self):
        """Alterna 4096 <-> 8192 (fontes divergem conforme a versão do jogo)."""
        i = self.LIMIT_CHOICES.index(self.limit) if self.limit in self.LIMIT_CHOICES else 0
        self.set_limit(self.LIMIT_CHOICES[(i + 1) % len(self.LIMIT_CHOICES)])
        self.schedule_history()

    def toggle_snap(self, checked):
        self.snap_enabled = checked
        self.view.snap_enabled = checked
        self.scene.snap_enabled = checked
        self.snap_action.setChecked(checked)
        self.snap_action.setText(f"Encaixe: ligado ({self.scene.grid_size} px)" if checked else "Encaixe: desligado")
        self.save_view_settings()

    def toggle_grid_visible(self, checked):
        self.scene.grid_enabled = bool(checked)
        self.grid_action.setChecked(bool(checked))
        self.view.viewport().update()
        self.save_view_settings()

    def set_grid_size(self, size):
        """Espaçamento lógico da grade/encaixe. Não mexe nos objetos existentes."""
        size = normalize_grid(size)
        self.scene.grid_size = size
        self.grid_combo.blockSignals(True)
        i = self.grid_combo.findData(size)
        self.grid_combo.setCurrentIndex(i if i >= 0 else self.grid_combo.count() - 1)
        self.grid_combo.setItemText(self.grid_combo.count() - 1,
                                    "Grade personalizada…" if i >= 0 else f"Grade {size} px (personalizada)")
        self.grid_combo.blockSignals(False)
        self.toggle_snap(self.snap_enabled)
        self.view.viewport().update()
        self.save_view_settings()

    def _grid_combo_activated(self, index):
        value = self.grid_combo.itemData(index)
        if value == -1:
            n, ok = QInputDialog.getInt(self, "Grade personalizada", "Espaçamento (px):",
                                        self.scene.grid_size, 1, 256)
            if not ok:
                self.set_grid_size(self.scene.grid_size)
                return
            value = n
        self.set_grid_size(value)

    # Preferências de visualização (não fazem parte do projeto nem do desfazer).
    settings_path = None        # None = não persiste (testes); main() ativa

    def _settings(self):
        from PySide6.QtCore import QSettings
        if self.settings_path:
            return QSettings(str(self.settings_path), QSettings.Format.IniFormat)
        return QSettings("StormUIStudio", "Editor")

    def save_view_settings(self):
        if not getattr(self, "persist_settings", False):
            return
        st = self._settings()
        st.setValue("grid/size", self.scene.grid_size)
        st.setValue("grid/show", self.scene.grid_enabled)
        st.setValue("grid/snap", self.snap_enabled)
        st.sync()

    def load_view_settings(self):
        st = self._settings()
        show = str(st.value("grid/show", "true")).lower() not in ("false", "0")
        snap = str(st.value("grid/snap", "true")).lower() not in ("false", "0")
        self.scene.grid_enabled = show
        self.grid_action.setChecked(show)
        self.set_grid_size(normalize_grid(st.value("grid/size", GRID_SIZE)))
        self.toggle_snap(snap)
        self.view.viewport().update()

    def add_tool(self, kind):
        self.scene.add_object(kind, snap=self.snap_enabled)

    def schedule_history(self):
        if not self._history_restoring:
            self._history_timer.start(500)

    def capture_history(self, force=False):
        if self._history_restoring: return
        state = json.dumps(self.project_data(), sort_keys=True, ensure_ascii=False)
        if self.history and self.history[self.history_index] == state: return
        if self.history_index < len(self.history)-1:
            self.history = self.history[:self.history_index+1]
        self.history.append(state)
        if len(self.history) > 80: self.history.pop(0)
        self.history_index = len(self.history)-1

    def undo(self):
        self._history_timer.stop()
        if self.history_index <= 0: return
        self.history_index -= 1
        self.restore_history(self.history[self.history_index])

    def redo(self):
        self._history_timer.stop()
        if self.history_index >= len(self.history)-1: return
        self.history_index += 1
        self.restore_history(self.history[self.history_index])

    def restore_history(self, state):
        self._history_restoring = True
        try:
            self.load_project_data(json.loads(state))
        finally:
            self._history_restoring = False

    def selection_changed(self):
        selected = self.selected_objects()
        if len(selected) > 1:
            self.inspector.set_multi(len(selected))
        else:
            self.inspector.set_item(selected[0] if selected else None)
        self.view.viewport().update()
        self.refresh_layers(selected[0] if selected else None)

    def refresh_layers(self, select_item=None):
        """Rebuild the Photoshop-style layer list; top row is the frontmost layer."""
        current = select_item
        if current is None:
            selected = self.scene.selectedItems()
            current = selected[0] if selected else None
        self.layers.blockSignals(True)
        self.layers.clear()
        objects = [it for it in self.scene.items() if it.data(ROLE_KIND)]
        objects.sort(key=lambda it: it.zValue(), reverse=True)
        for item in objects:
            name = item.data(ROLE_LAYER_NAME) or item.data(ROLE_KIND).title()
            visible = item.isVisible()
            label = name if visible else f"◌ {name} (oculta)"
            if EditorScene.is_locked(item):
                label = f"🔒 {label}"
            row = QListWidgetItem(label)
            row.setData(Qt.ItemDataRole.UserRole, item)
            self.layers.addItem(row)
            if item is current:
                self.layers.setCurrentItem(row)
        self.layers.blockSignals(False)
        self.layer_visibility_btn.setText("Mostrar" if current and not current.isVisible() else "Ocultar")
        self.layer_lock_btn.setText("Desbloquear" if current is not None and EditorScene.is_locked(current) else "Bloquear")

    def layer_selected(self, row):
        if row < 0:
            return
        item = self.layers.item(row).data(Qt.ItemDataRole.UserRole)
        if item and item.scene() is self.scene:
            self.scene.clearSelection()
            if item.isVisible():
                item.setSelected(True)
            self.inspector.set_item(item)

    def move_layer(self, direction):
        row = self.layers.currentRow()
        target = row + direction
        if row < 0 or target < 0 or target >= self.layers.count():
            return
        current = self.layers.item(row).data(Qt.ItemDataRole.UserRole)
        neighbor = self.layers.item(target).data(Qt.ItemDataRole.UserRole)
        # Swap stacking values. Larger Z is visually in front.
        current_z, neighbor_z = current.zValue(), neighbor.zValue()
        current.setZValue(neighbor_z)
        neighbor.setZValue(current_z)
        self.refresh_layers(current)
        self.update_status()

    def toggle_layer_visibility(self):
        row = self.layers.currentRow()
        if row < 0:
            return
        item = self.layers.item(row).data(Qt.ItemDataRole.UserRole)
        item.setVisible(not item.isVisible())
        if not item.isVisible():
            item.setSelected(False)
        self.refresh_layers(item)
        self.update_status()

    def rename_layer(self):
        row = self.layers.currentRow()
        if row < 0:
            return
        item = self.layers.item(row).data(Qt.ItemDataRole.UserRole)
        from PySide6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self, "Renomear camada", "Nome da camada:",
                                        text=item.data(ROLE_LAYER_NAME) or item.data(ROLE_KIND).title())
        if ok and name.strip():
            item.setData(ROLE_LAYER_NAME, name.strip())
            self.refresh_layers(item)

    def update_status(self):
        objs = self.scene.exportable_items()
        blocks = compile_blocks(objs, self.limit)
        sizes = " + ".join(str(b["size"]) for b in blocks)
        msg = (f"Monitor: {self.scene.screen_w}×{self.scene.screen_h}  |  Objetos: {len(objs)}  |  "
               f"Blocos Lua: {len(blocks)}  ({sizes} / {self.limit} caracteres)")
        if any(b["oversize"] for b in blocks):
            msg += "  |  ATENÇÃO: um objeto sozinho passa do limite"
        outside = self.scene.out_of_bounds_count()
        if outside:
            msg += f"  |  Fora da área do monitor: {outside}"
        self.statusBar().showMessage(msg)

    def set_resolution(self, w, h, fit=True):
        """Aplica a resolução em TODOS os pontos: cena (área real de desenho),
        view (grade, fundo e área rolável) e combo. Retorna True se mudou."""
        changed = (w, h) != (self.scene.screen_w, self.scene.screen_h)
        self.scene.set_resolution(w, h)
        self.view.set_screen_size(w, h)
        text = format_resolution(w, h)
        self.resolution.blockSignals(True)
        if self.resolution.findText(text) < 0:
            self.resolution.addItem(text)  # resolução personalizada vinda de um projeto
        self.resolution.setCurrentText(text)
        self.resolution.blockSignals(False)
        if fit and changed:
            self.view.fit_screen()
        self.view.viewport().update()
        return changed

    def change_resolution(self, text):
        try:
            w, h = parse_resolution(text)
        except ValueError as e:
            self.statusBar().showMessage(str(e), 5000)
            self.set_resolution(self.scene.screen_w, self.scene.screen_h, fit=False)
            return
        self.set_resolution(w, h)
        self.update_status()
        self.schedule_history()

    def new_project(self):
        self.scene.clear(); self.project_path=None; self.refresh_layers(); self.update_status()
        self.history=[]; self.history_index=-1; self.capture_history(force=True)

    def project_data(self):
        return {"format":"storm-ui-studio","version":PROJECT_FORMAT_VERSION,
                "resolution":format_resolution(self.scene.screen_w, self.scene.screen_h),
                "width":self.scene.screen_w,"height":self.scene.screen_h,"block_limit":self.limit,
                "objects":self.scene.exportable_items(include_hidden=True)}

    def save_project(self):
        path = self.project_path
        if not path:
            path,_ = QFileDialog.getSaveFileName(self,"Salvar projeto","","Storm UI Studio (*.suis)")
        if not path: return
        Path(path).write_text(json.dumps(self.project_data(),indent=2,ensure_ascii=False),encoding="utf-8")
        self.project_path=path
        self.statusBar().showMessage(f"Projeto salvo: {path}",5000)

    def open_project(self):
        path,_ = QFileDialog.getOpenFileName(self,"Abrir projeto","","Storm UI Studio (*.suis);;JSON (*.json)")
        if not path: return
        try:
            data=json.loads(Path(path).read_text(encoding="utf-8"))
            warnings=self.load_project_data(data)
            self.project_path=path
            self.history=[]; self.history_index=-1; self.capture_history(force=True)
            if warnings:
                QMessageBox.warning(self,"Projeto aberto com avisos","\n".join(warnings))
        except Exception as e:
            QMessageBox.critical(self,"Erro ao abrir projeto",str(e))

    def _item_from_object(self, o, version, warnings):
        """Cria na cena o item de um objeto exportado (usado ao abrir projeto, desfazer e colar)."""
        kind=o["kind"]
        item=self.scene.add_object(kind)
        if item is None:
            warnings.append(f"Objeto de tipo desconhecido ignorado: {kind!r}.")
            return None
        item.setPos(o.get("x",0),o.get("y",0))
        item.setData(ROLE_LAYER_NAME, o.get("layer", kind.title()))
        item.setZValue(float(o.get("z", 1)))
        item.setVisible(bool(o.get("visible", True)))
        c=QColor(o.get("color","#FFFFFF"))
        item.setData(ROLE_COLOR, c.name().upper())
        if kind in ("text","value"):
            text=o.get("text","")
            if kind=="value":
                if version <= 2:
                    try:  # projetos da v0.4 guardavam o texto de exemplo "0.0" no lugar do rótulo
                        float(text); text="VALUE"
                    except ValueError:
                        pass
                item.setData(ROLE_CHANNEL,int(o.get("channel",1)))
                item.setData(ROLE_EXTRA,merged_extra("value",o.get("extra")))
            item.setPlainText(text)
            item.setData(ROLE_TEXT,text)
            item.setDefaultTextColor(c)
            item.refresh()  # "font_size" de projetos antigos é ignorado: no jogo a fonte é fixa
        elif kind in ("progress","gauge"):
            item.setRect(0,0,o.get("w",64 if kind=="progress" else 48),o.get("h",16 if kind=="progress" else 48))
            item.setData(ROLE_CHANNEL,int(o.get("channel",1)))
            item.setData(ROLE_EXTRA,merged_extra(kind,o.get("extra")))
            stroke=o.get("stroke")
            item.setData(ROLE_STROKE, QColor(stroke).name().upper() if stroke and kind=="progress" else None)
            if kind=="progress": item.setData(ROLE_STROKE_W, normalize_stroke_w(o.get("stroke_w",1),kind))
            fill=o.get("fill")
            item.setData(ROLE_FILL, QColor(fill).name().upper() if fill else None)
        elif kind in ("rect","filled_rect","circle"):
            item.setData(ROLE_KIND, "rect" if kind=="filled_rect" else kind)
            stroke=QColor(o.get("stroke") or o.get("color","#69D9F4"))
            fill_value=o.get("fill")
            if kind=="filled_rect" and not fill_value: fill_value=o.get("color","#1B3038")
            item.setData(ROLE_STROKE, stroke.name().upper())
            item.setData(ROLE_FILL, fill_value)
            item.setData(ROLE_STROKE_W, normalize_stroke_w(o.get("stroke_w",1),"rect"))
            item.setRect(0,0,o.get("w",24),o.get("h",24))
            item.setPen(QPen(stroke,1))
            item.setBrush(QBrush(QColor(fill_value)) if fill_value else QBrush(Qt.BrushStyle.NoBrush))
        elif kind=="line":
            stroke=QColor(o.get("stroke") or o.get("color","#69D9F4"))
            item.setData(ROLE_STROKE, stroke.name().upper())
            item.setData(ROLE_STROKE_W, normalize_stroke_w(o.get("stroke_w",1),"line"))
            item.setLine(0,0,o.get("x2",40),o.get("y2",0))
            item.setPen(QPen(stroke,1))
        self.scene.set_locked(item, bool(o.get("locked", False)))
        return item

    def load_project_data(self, data):
        """Reconstrói cena, resolução e camadas a partir de um dicionário .suis.
        Também é usado por desfazer/refazer. Retorna uma lista de avisos."""
        warnings=[]
        self.scene.clear()
        w,h,source=resolution_from_project(data)
        if source=="default" and ("resolution" in data or "width" in data):
            warnings.append(f"Resolução inválida no projeto; usando {format_resolution(w,h)}.")
        self.set_resolution(w,h)
        self.set_limit(data.get("block_limit", DEFAULT_LIMIT))
        for o in data.get("objects",[]):
            self._item_from_object(o, data.get("version", 2), warnings)
        self.scene.clearSelection()
        self.refresh_layers()
        self.update_status()
        return warnings

    def export_lua(self):
        path,_=QFileDialog.getSaveFileName(self,"Exportar Lua","display.lua","Lua (*.lua)")
        if not path: return
        paths, blocks = self.export_lua_to(path)
        names = "\n".join(f"• {Path(p).name}  ({b['size']} caracteres)" for p, b in zip(paths, blocks))
        extra = ""
        if len(blocks) > 1:
            extra = ("\n\nO projeto não coube em um bloco e foi dividido em blocos encadeados por vídeo. "
                     "Veja o Guia de montagem para as ligações.")
        if any(b["oversize"] for b in blocks):
            extra += f"\n\nATENÇÃO: há um objeto que sozinho passa do limite de {self.limit} caracteres."
        QMessageBox.information(self,"Exportação concluída",
            f"{len(blocks)} arquivo(s) exportado(s):\n{names}{extra}")

    def export_lua_to(self, path):
        """Grava os blocos Lua. 1 bloco -> `path`; vários -> `<nome>_bloco1.lua`, `_bloco2.lua`..."""
        blocks = compile_blocks(self.scene.exportable_items(), self.limit)
        p = Path(path)
        if len(blocks) == 1:
            paths = [p]
        else:
            paths = [p.with_name(f"{p.stem}_bloco{i + 1}{p.suffix or '.lua'}") for i in range(len(blocks))]
        for fp, b in zip(paths, blocks):
            fp.write_text(b["code"], encoding="utf-8")
        return [str(x) for x in paths], blocks

    def show_wiring(self):
        objects=self.scene.exportable_items()
        blocks=compile_blocks(objects, self.limit)
        QMessageBox.information(self,"Guia de montagem",wiring_guide(objects, blocks, self.limit))

def main():
    app=QApplication(sys.argv)
    app.setStyle("Fusion")
    w=MainWindow()
    w.persist_settings = True
    w.load_view_settings()
    w.load_layout()
    w.show()
    QTimer.singleShot(0, w.view.fit_screen)  # só agora a view tem o tamanho real
    sys.exit(app.exec())

if __name__=="__main__":
    main()
