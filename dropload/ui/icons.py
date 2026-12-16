"""Iconos vectoriales dibujados con QPainter.

Trazos sobre una rejilla de 24x24 convertidos a QIcon del color pedido, con
caché. Sin imágenes ni fuentes de símbolos: el mismo icono vale para los dos
temas y para los estados activo/inactivo.
"""

from __future__ import annotations

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

_CACHE: dict[tuple[str, str, int], QIcon] = {}


def arrow_down_path() -> QPainterPath:
    """Flecha hacia una bandeja: símbolo de la aplicación."""
    path = QPainterPath()
    path.moveTo(12.0, 3.2)
    path.lineTo(12.0, 14.4)
    path.moveTo(7.4, 10.0)
    path.lineTo(12.0, 14.8)
    path.lineTo(16.6, 10.0)
    path.moveTo(4.2, 16.6)
    path.lineTo(4.2, 18.6)
    path.cubicTo(4.2, 19.7, 5.1, 20.6, 6.2, 20.6)
    path.lineTo(17.8, 20.6)
    path.cubicTo(18.9, 20.6, 19.8, 19.7, 19.8, 18.6)
    path.lineTo(19.8, 16.6)
    return path


def icon(name: str, color: str, size: int = 18) -> QIcon:
    """Devuelve el icono *name* del color indicado (con caché)."""
    key = (name, color, size)
    cached = _CACHE.get(key)
    if cached is not None:
        return cached

    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(QColor(color))
    pen.setWidthF(1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.scale(size / 24.0, size / 24.0)

    if name == "download":
        painter.drawPath(arrow_down_path())
    elif name == "queue":
        for y in (6.4, 12.0, 17.6):
            painter.drawLine(QPointF(3.4, y), QPointF(20.6, y))
        painter.drawLine(QPointF(3.4, 6.4), QPointF(3.4, 6.4))
    elif name == "list":
        for index, y in enumerate((6.2, 12.0, 17.8)):
            painter.setBrush(QColor(color))
            painter.drawEllipse(QPointF(4.6, y), 1.05, 1.05)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawLine(QPointF(8.4, y), QPointF(20.4, y))
    elif name == "clock":
        painter.drawEllipse(QRectF(3.8, 3.8, 16.4, 16.4))
        painter.drawLine(QPointF(12.0, 7.4), QPointF(12.0, 12.4))
        painter.drawLine(QPointF(12.0, 12.4), QPointF(15.7, 14.4))
    elif name == "sliders":
        for y, knob in ((6.6, 9.2), (12.0, 15.4), (17.4, 10.6)):
            painter.drawLine(QPointF(3.0, y), QPointF(21.0, y))
            painter.drawEllipse(QPointF(knob, y), 2.1, 2.1)
    elif name == "info":
        painter.drawEllipse(QRectF(3.8, 3.8, 16.4, 16.4))
        painter.setBrush(QColor(color))
        painter.drawEllipse(QPointF(12.0, 8.3), 1.0, 1.0)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawLine(QPointF(12.0, 11.3), QPointF(12.0, 16.2))
    elif name == "folder":
        path = QPainterPath()
        path.moveTo(3.2, 8.0)
        path.cubicTo(3.2, 6.9, 4.1, 6.0, 5.2, 6.0)
        path.lineTo(9.2, 6.0)
        path.lineTo(11.2, 8.0)
        path.lineTo(18.8, 8.0)
        path.cubicTo(19.9, 8.0, 20.8, 8.9, 20.8, 10.0)
        path.lineTo(20.8, 18.0)
        path.cubicTo(20.8, 19.1, 19.9, 20.0, 18.8, 20.0)
        path.lineTo(5.2, 20.0)
        path.cubicTo(4.1, 20.0, 3.2, 19.1, 3.2, 18.0)
        path.closeSubpath()
        painter.drawPath(path)
    elif name == "paste":
        painter.drawRoundedRect(QRectF(7.0, 4.6, 10.0, 15.2), 2.0, 2.0)
        painter.drawLine(QPointF(9.6, 4.6), QPointF(9.6, 3.2))
        painter.drawLine(QPointF(9.6, 3.2), QPointF(14.4, 3.2))
        painter.drawLine(QPointF(14.4, 3.2), QPointF(14.4, 4.6))
        painter.drawLine(QPointF(9.6, 11.0), QPointF(14.4, 11.0))
        painter.drawLine(QPointF(9.6, 14.6), QPointF(14.4, 14.6))
    elif name == "play":
        path = QPainterPath()
        path.moveTo(8.4, 5.4)
        path.lineTo(19.0, 12.0)
        path.lineTo(8.4, 18.6)
        path.closeSubpath()
        painter.drawPath(path)
    elif name == "trash":
        painter.drawLine(QPointF(3.6, 6.6), QPointF(20.4, 6.6))
        painter.drawLine(QPointF(9.4, 3.6), QPointF(14.6, 3.6))
        painter.drawLine(QPointF(9.4, 3.6), QPointF(9.4, 6.6))
        painter.drawLine(QPointF(14.6, 3.6), QPointF(14.6, 6.6))
        path = QPainterPath()
        path.moveTo(6.4, 6.6)
        path.lineTo(7.4, 20.0)
        path.lineTo(16.6, 20.0)
        path.lineTo(17.6, 6.6)
        painter.drawPath(path)
    elif name == "check":
        path = QPainterPath()
        path.moveTo(5.0, 12.6)
        path.lineTo(9.8, 17.4)
        path.lineTo(19.0, 6.8)
        painter.drawPath(path)
    elif name == "close":
        painter.drawLine(QPointF(6.4, 6.4), QPointF(17.6, 17.6))
        painter.drawLine(QPointF(17.6, 6.4), QPointF(6.4, 17.6))
    elif name == "sun":
        painter.drawEllipse(QRectF(8.4, 8.4, 7.2, 7.2))
        for x1, y1, x2, y2 in (
            (12.0, 2.4, 12.0, 4.8),
            (12.0, 19.2, 12.0, 21.6),
            (2.4, 12.0, 4.8, 12.0),
            (19.2, 12.0, 21.6, 12.0),
            (5.2, 5.2, 6.9, 6.9),
            (17.1, 17.1, 18.8, 18.8),
            (18.8, 5.2, 17.1, 6.9),
            (6.9, 17.1, 5.2, 18.8),
        ):
            painter.drawLine(QPointF(x1, y1), QPointF(x2, y2))
    elif name == "moon":
        path = QPainterPath()
        path.moveTo(16.4, 4.0)
        path.cubicTo(11.0, 5.2, 8.0, 8.6, 8.0, 12.0)
        path.cubicTo(8.0, 16.4, 11.4, 19.8, 16.0, 20.2)
        path.cubicTo(11.6, 17.6, 10.0, 14.8, 10.0, 12.0)
        path.cubicTo(10.0, 8.6, 12.4, 5.8, 16.4, 4.0)
        painter.drawPath(path)
    elif name == "alert":
        path = QPainterPath()
        path.moveTo(12.0, 3.4)
        path.lineTo(21.2, 19.4)
        path.lineTo(2.8, 19.4)
        path.closeSubpath()
        painter.drawPath(path)
        painter.drawLine(QPointF(12.0, 9.4), QPointF(12.0, 13.8))
        painter.setBrush(QColor(color))
        painter.drawEllipse(QPointF(12.0, 16.6), 0.9, 0.9)
        painter.setBrush(Qt.BrushStyle.NoBrush)
    elif name == "external":
        painter.drawLine(QPointF(13.6, 4.4), QPointF(20.0, 4.4))
        painter.drawLine(QPointF(20.0, 4.4), QPointF(20.0, 10.8))
        painter.drawLine(QPointF(20.0, 4.4), QPointF(11.4, 13.0))
        painter.drawLine(QPointF(9.6, 5.4), QPointF(5.4, 5.4))
        painter.drawLine(QPointF(5.4, 5.4), QPointF(5.4, 19.0))
        painter.drawLine(QPointF(5.4, 19.0), QPointF(19.0, 19.0))
        painter.drawLine(QPointF(19.0, 19.0), QPointF(19.0, 14.8))
    else:
        painter.drawEllipse(QRectF(5.0, 5.0, 14.0, 14.0))

    painter.end()
    result = QIcon(pixmap)
    _CACHE[key] = result
    return result
