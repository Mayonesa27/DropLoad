"""Recursos gráficos generados en tiempo de ejecución."""

from __future__ import annotations

import sys
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QIcon, QLinearGradient, QPainter, QPen, QPixmap

from ..core.settings import config_directory
from .icons import arrow_down_path

_ICON_SIZE = 16


def checkmark_icon() -> Path | None:
    """Crea (una sola vez) la marca de las casillas y devuelve su ruta."""
    directory = config_directory() / "ui"
    target = directory / "check.png"
    if target.is_file() and target.stat().st_size > 0:
        return target

    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError:
        return None

    pixmap = QPixmap(_ICON_SIZE, _ICON_SIZE)
    if pixmap.isNull():
        return None
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(QColor("#ffffff"))
    pen.setWidthF(2.2)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.drawPolyline(
        [QPointF(3.4, 8.4), QPointF(6.3, 11.6), QPointF(12.6, 4.3)]
    )
    painter.end()

    if pixmap.save(str(target), "PNG"):
        return target
    return None


def _asset(name: str) -> Path | None:
    """Ruta de un recurso incluido, tanto en código fuente como en el .exe."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    path = base / "assets" / name
    return path if path.is_file() else None


def app_pixmap(size: int = 64) -> QPixmap:
    """Logotipo de la marca, o el dibujo generado si no hay recurso."""
    source = _asset("logo1.png")
    if source is not None:
        original = QPixmap(str(source))
        if not original.isNull():
            scaled = original.scaled(
                size,
                size,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            canvas = QPixmap(size, size)
            canvas.fill(Qt.GlobalColor.transparent)
            painter = QPainter(canvas)
            painter.drawPixmap(
                (size - scaled.width()) // 2,
                (size - scaled.height()) // 2,
                scaled,
            )
            painter.end()
            return canvas
    return _generated_pixmap(size)


def _generated_pixmap(size: int = 64) -> QPixmap:
    """Logotipo de reserva: cuadro redondeado con degradado cobalto y flecha."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    gradient = QLinearGradient(0, 0, size, size)
    gradient.setColorAt(0.0, QColor("#8fb2ff"))
    gradient.setColorAt(1.0, QColor("#2f55d4"))
    painter.setBrush(QBrush(gradient))
    painter.setPen(Qt.PenStyle.NoPen)
    radius = size * 0.27
    painter.drawRoundedRect(QRectF(0.6, 0.6, size - 1.2, size - 1.2), radius, radius)

    painter.scale(size / 30.0, size / 30.0)
    painter.translate(3.0, 3.0)
    pen = QPen(QColor("#f5f8ff"))
    pen.setWidthF(1.6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(arrow_down_path())
    painter.end()
    return pixmap


def app_icon() -> QIcon:
    """Icono de ventana, usando el .ico de la marca si está disponible."""
    for name in ("logo2.ico", "logo1.ico"):
        path = _asset(name)
        if path is not None:
            loaded = QIcon(str(path))
            if not loaded.isNull():
                return loaded
    result = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        result.addPixmap(_generated_pixmap(size))
    return result
