"""Rasteriza as chamadas screen.* registradas pelo harness (para comparar com o editor)."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QBrush, QPolygonF


def raster(calls, width, height, scale=1, antialias=True):
    img = QImage(width * scale, height * scale, QImage.Format.Format_RGB32)
    img.fill(QColor(0, 0, 0))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, antialias)
    p.scale(scale, scale)
    color = QColor(255, 255, 255)

    def pen():
        q = QPen(color, 1)
        q.setCosmetic(False)
        return q

    for c in calls:
        n, a = c[0], c[1:]
        if n == "setColor":
            color = QColor(int(a[0]), int(a[1]), int(a[2]))
        elif n == "drawClear":
            p.fillRect(QRectF(0, 0, width, height), color)
        elif n == "drawRectF":
            p.fillRect(QRectF(a[0], a[1], a[2], a[3]), color)
        elif n == "drawRect":
            p.setPen(pen()); p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(a[0], a[1], a[2], a[3]))
        elif n == "drawLine":
            p.setPen(pen()); p.drawLine(QPointF(a[0], a[1]), QPointF(a[2], a[3]))
        elif n in ("drawCircle", "drawCircleF"):
            p.setPen(pen() if n == "drawCircle" else Qt.PenStyle.NoPen)
            p.setBrush(Qt.BrushStyle.NoBrush if n == "drawCircle" else QBrush(color))
            p.drawEllipse(QPointF(a[0], a[1]), a[2], a[2])
        elif n == "drawTriangleF":
            p.setPen(Qt.PenStyle.NoPen); p.setBrush(QBrush(color))
            p.drawPolygon(QPolygonF([QPointF(a[0], a[1]), QPointF(a[2], a[3]), QPointF(a[4], a[5])]))
    p.end()
    return img
