"""Widgets propios de la interfaz de DropLoad."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QFontMetrics, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.formatting import human_eta, human_size, human_speed
from ..core.models import (
    STATUS_CANCELLED,
    STATUS_DONE,
    STATUS_ERROR,
    STATUS_RUNNING,
    DownloadTask,
    MediaPreview,
)
from .icons import icon
from .theme import DARK, Palette

ID_ROLE = Qt.ItemDataRole.UserRole


class NavButton(QPushButton):
    """Botón de la barra lateral con icono que sigue el tema."""

    def __init__(
        self,
        icon_name: str,
        text: str,
        parent: QWidget | None = None,
        *,
        checkable: bool = True,
    ) -> None:
        super().__init__(text, parent)
        self.setObjectName("NavButton")
        self.setCheckable(checkable)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setIconSize(QSize(17, 17))
        self.setMinimumHeight(36)
        self._icon_name = icon_name
        self._base_text = text
        self._count = 0
        self._palette = DARK
        self.toggled.connect(lambda _checked: self.refresh())

    def set_count(self, count: int) -> None:
        self._count = max(0, int(count))
        self.setText(
            f"{self._base_text}  ·  {self._count}" if self._count else self._base_text
        )

    def set_palette(self, palette: Palette) -> None:
        self._palette = palette
        self.refresh()

    def refresh(self) -> None:
        color = self._palette.text if self.isChecked() else self._palette.text_secondary
        self.setIcon(icon(self._icon_name, color, 18))


class IconButton(QPushButton):
    """Botón cuadrado con un icono y sin texto."""

    def __init__(
        self,
        icon_name: str,
        tooltip: str = "",
        parent: QWidget | None = None,
        *,
        size: int = 32,
        icon_size: int = 17,
    ) -> None:
        super().__init__("", parent)
        self.setObjectName("IconButton")
        self.setFixedSize(size, size)
        self.setIconSize(QSize(icon_size, icon_size))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        if tooltip:
            self.setToolTip(tooltip)
        self._icon_name = icon_name
        self._palette = DARK
        self._icon_size = icon_size

    def set_palette(self, palette: Palette, *, active: bool = False) -> None:
        self._palette = palette
        color = palette.accent if active else palette.text_secondary
        self.setIcon(icon(self._icon_name, color, self._icon_size))


class MetricCard(QFrame):
    """Tarjeta compacta con icono, valor y explicación."""

    def __init__(
        self,
        title: str,
        value: str = "—",
        icon_name: str = "download",
        parent: QWidget | None = None,
        *,
        accent: str | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("Card")
        self._icon_name = icon_name
        self._palette = DARK
        self._accent_override = accent

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.icon_label = QLabel()
        self.icon_label.setFixedSize(24, 24)
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top.addWidget(self.icon_label)
        self.title = QLabel(title.upper())
        self.title.setObjectName("MetricTitle")
        top.addWidget(self.title)
        top.addStretch(1)
        layout.addLayout(top)

        self.value = QLabel(value)
        self.value.setObjectName("MetricValue")
        layout.addWidget(self.value)

        self.sub = QLabel("")
        self.sub.setObjectName("MetricSub")
        layout.addWidget(self.sub)
        self.set_palette(DARK)

    def set_value(self, text: str, tooltip: str = "") -> None:
        self.value.setText(text)
        self.setToolTip(tooltip)
        self.value.setToolTip(tooltip)

    def set_hint(self, text: str) -> None:
        self.sub.setText(text)

    def set_palette(self, palette: Palette) -> None:
        self._palette = palette
        accent = self._accent_override or palette.accent
        self.icon_label.setStyleSheet(
            f"background-color: {palette.accent_soft}; border: 1px solid {palette.border_soft};"
            "border-radius: 7px;"
        )
        self.icon_label.setPixmap(icon(self._icon_name, accent, 15).pixmap(15, 15))
        self.value.setStyleSheet(
            f"font-size: 21px; font-weight: 700; color: {palette.text};"
            "background: transparent; border: none;"
        )


class FolderField(QFrame):
    """Carpeta de destino visible: nombre, ruta completa y acción de cambio."""

    clicked = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("FolderField")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(46)
        self._path = ""

        layout = QHBoxLayout(self)
        layout.setContentsMargins(11, 7, 11, 7)
        layout.setSpacing(9)

        self._icon = QLabel()
        self._icon.setFixedSize(17, 17)
        layout.addWidget(self._icon)

        texts = QVBoxLayout()
        texts.setSpacing(0)
        self.name = QLabel("Elegir carpeta")
        self.name.setStyleSheet(
            "font-size: 12px; font-weight: 600; background: transparent; border: none;"
        )
        self.path_label = QLabel("")
        self.path_label.setObjectName("Muted")
        self.path_label.setStyleSheet(
            "font-size: 10px; background: transparent; border: none;"
        )
        texts.addWidget(self.name)
        texts.addWidget(self.path_label)
        layout.addLayout(texts, 1)

        self.action = QLabel("Cambiar")
        self.action.setObjectName("Muted")
        layout.addWidget(self.action)

        self._palette = DARK
        self.set_palette(DARK)

    def set_path(self, path: str) -> None:
        self._path = path
        self.setToolTip(path)
        name = folder_name(path) or "Elegir carpeta"
        metrics = QFontMetrics(self.name.font())
        self.name.setText(metrics.elidedText(name, Qt.TextElideMode.ElideRight, 260))
        self.path_label.setText(
            QFontMetrics(self.path_label.font()).elidedText(
                path, Qt.TextElideMode.ElideMiddle, 330
            )
        )
        self.path_label.setVisible(bool(path))

    def path(self) -> str:
        return self._path

    def set_palette(self, palette: Palette) -> None:
        self._palette = palette
        self._icon.setPixmap(icon("folder", palette.accent, 16).pixmap(16, 16))

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - API de Qt
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class PreviewCard(QFrame):
    """Ficha con la miniatura y los datos del enlace analizado."""

    _THUMB_W = 196
    _THUMB_H = 110

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Preview")
        self.setMinimumHeight(140)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(18)

        self.thumbnail = QLabel("Sin vista previa")
        self.thumbnail.setObjectName("Thumb")
        self.thumbnail.setFixedSize(self._THUMB_W, self._THUMB_H)
        self.thumbnail.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumbnail.setWordWrap(True)
        layout.addWidget(
            self.thumbnail,
            0,
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft,
        )

        body = QWidget()
        body.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        texts = QVBoxLayout(body)
        texts.setSpacing(6)
        texts.setContentsMargins(0, 2, 0, 2)

        self.kicker = QLabel("VISTA PREVIA")
        self.kicker.setObjectName("Section")
        texts.addWidget(self.kicker)

        self.title = QLabel("Pega un enlace y pulsa «Analizar»")
        self.title.setWordWrap(True)
        self.title.setMinimumWidth(320)
        self.title.setStyleSheet(
            "font-size: 16px; font-weight: 700; background: transparent; border: none;"
        )
        texts.addWidget(self.title)

        self.meta = QLabel("Aquí verás el título, el autor, la duración y las calidades.")
        self.meta.setObjectName("Subtle")
        self.meta.setWordWrap(True)
        self.meta.setMinimumWidth(320)
        texts.addWidget(self.meta)

        self.extra = QLabel("")
        self.extra.setObjectName("Muted")
        self.extra.setWordWrap(True)
        self.meta.setMinimumWidth(320)
        texts.addWidget(self.extra)

        self._badges_row = QHBoxLayout()
        self._badges_row.setSpacing(5)
        self._badges_row.setContentsMargins(0, 2, 0, 0)
        self._badge_widgets: list[QLabel] = []
        texts.addStretch(1)
        texts.addLayout(self._badges_row)
        layout.addWidget(body, 1)

    def _clear_badges(self) -> None:
        for widget in self._badge_widgets:
            self._badges_row.removeWidget(widget)
            widget.deleteLater()
        self._badge_widgets.clear()
        while self._badges_row.count():
            item = self._badges_row.takeAt(0)
            if item is not None and item.widget() is not None:
                item.widget().deleteLater()

    def _add_badge(self, text: str) -> None:
        badge = QLabel(text)
        badge.setObjectName("Pill")
        self._badges_row.addWidget(badge)
        self._badge_widgets.append(badge)

    def show_preview(self, preview: MediaPreview, thumbnail: bytes | None = None) -> None:
        self.kicker.setText(
            "LISTA DE REPRODUCCIÓN" if preview.is_playlist else "VISTA PREVIA"
        )
        self.title.setText(preview.display_title)

        parts: list[str] = []
        if preview.uploader:
            parts.append(preview.uploader)
        if preview.is_playlist:
            parts.append(f"{preview.entries} elementos")
        if preview.duration:
            from ..core.formatting import human_duration

            parts.append(human_duration(preview.duration))
        self.meta.setText("  ·  ".join(parts) or "Sin datos adicionales.")

        extra: list[str] = []
        if preview.is_playlist:
            extra.append("Se descargará la lista completa, entrada por entrada.")
        elif preview.heights:
            extra.append("Calidades detectadas en el origen.")
        self.extra.setText("  ".join(extra))

        self._clear_badges()
        for height in preview.heights[:7]:
            self._add_badge(f"{height}p")
        self._badges_row.addStretch(1)

        if thumbnail:
            pixmap = QPixmap()
            if pixmap.loadFromData(thumbnail):
                self.thumbnail.setPixmap(
                    pixmap.scaled(
                        self.thumbnail.size(),
                        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
                self.thumbnail.setText("")
                return
        self.thumbnail.setPixmap(QPixmap())
        self.thumbnail.setText("Sin miniatura")

    def clear(self) -> None:
        self.kicker.setText("VISTA PREVIA")
        self.title.setText("Pega un enlace y pulsa «Analizar»")
        self.meta.setText("Aquí verás el título, el autor, la duración y las calidades.")
        self.extra.setText("")
        self._clear_badges()
        self.thumbnail.setPixmap(QPixmap())
        self.thumbnail.setText("Sin vista previa")


class StatusPill(QLabel):
    """Etiqueta de estado con color semántico."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status = ""
        self.set_palette(DARK)

    def set_palette(self, palette: Palette) -> None:
        self._palette = palette
        self.set_status(self.text(), self._status)

    def set_status(self, text: str, status: str = "", tooltip: str = "") -> None:
        self._status = status
        palette = getattr(self, "_palette", DARK)
        colors = {
            STATUS_DONE: (palette.success, palette.success_bg),
            STATUS_ERROR: (palette.danger, palette.danger_bg),
            STATUS_RUNNING: (palette.accent, palette.accent_soft),
            STATUS_CANCELLED: (palette.muted, palette.surface_alt),
        }
        foreground, background = colors.get(
            status, (palette.text_secondary, palette.surface_alt)
        )
        self.setText(text)
        self.setStyleSheet(
            f"background-color: {background}; color: {foreground}; border: none;"
            "border-radius: 7px; padding: 3px 8px; font-size: 10px; font-weight: 700;"
        )
        self.setToolTip(tooltip)


class QueueTable(QTableWidget):
    """Cola de descargas con estado, progreso y cifras por fila."""

    HEADERS = ("Título", "Estado", "Progreso", "Tamaño", "Velocidad", "Restante")

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(0, len(self.HEADERS), parent)
        self._palette = DARK
        self.setHorizontalHeaderLabels(list(self.HEADERS))
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(42)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setAlternatingRowColors(False)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        header = self.horizontalHeader()
        header.setHighlightSections(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in range(1, len(self.HEADERS)):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
        self.setColumnWidth(1, 104)
        self.setColumnWidth(2, 158)
        self.setColumnWidth(3, 92)
        self.setColumnWidth(4, 96)
        self.setColumnWidth(5, 82)
        for column in range(len(self.HEADERS)):
            item = self.horizontalHeaderItem(column)
            if item is not None:
                alignment = (
                    Qt.AlignmentFlag.AlignRight
                    if column >= 3
                    else Qt.AlignmentFlag.AlignLeft
                )
                item.setTextAlignment(
                    alignment | Qt.AlignmentFlag.AlignVCenter
                )
        self._rows: dict[str, int] = {}
        self._bars: dict[str, QProgressBar] = {}
        self._status_labels: dict[str, StatusPill] = {}

    def set_palette(self, palette: Palette) -> None:
        self._palette = palette
        for pill in self._status_labels.values():
            pill.set_palette(palette)

    def add_task(self, task: DownloadTask) -> None:
        row = self.rowCount()
        self.insertRow(row)
        self._rows[task.id] = row

        title = QTableWidgetItem(task.label)
        title.setData(ID_ROLE, task.id)
        title.setToolTip(task.url)
        self.setItem(row, 0, title)

        pill = StatusPill(task.status_label)
        pill.set_palette(self._palette)
        pill.set_status(task.status_label, task.status, task.error)
        holder = QWidget()
        holder_layout = QHBoxLayout(holder)
        holder_layout.setContentsMargins(4, 0, 4, 0)
        holder_layout.addWidget(pill)
        holder_layout.addStretch(1)
        self.setCellWidget(row, 1, holder)
        self._status_labels[task.id] = pill

        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(int(task.progress))
        bar.setTextVisible(False)
        bar.setFixedHeight(6)
        wrapper = QWidget()
        wrapper_layout = QHBoxLayout(wrapper)
        wrapper_layout.setContentsMargins(8, 0, 10, 0)
        wrapper_layout.addWidget(bar)
        self.setCellWidget(row, 2, wrapper)
        self._bars[task.id] = bar

        self.setItem(row, 3, self._numeric(human_size(task.total)))
        self.setItem(row, 4, self._numeric(human_speed(task.speed)))
        self.setItem(row, 5, self._numeric(human_eta(task.eta)))

    def update_task(self, task: DownloadTask) -> None:
        row = self._rows.get(task.id)
        if row is None or row >= self.rowCount():
            return
        title_item = self.item(row, 0)
        if title_item is not None and task.title and title_item.text() != task.title:
            title_item.setText(task.title)

        pill = self._status_labels.get(task.id)
        if pill is not None:
            pill.set_status(task.status_label, task.status, task.error)

        bar = self._bars.get(task.id)
        if bar is not None:
            bar.setValue(int(task.progress))
            bar.setVisible(task.status != STATUS_CANCELLED)

        self._set_text(row, 3, human_size(task.total))
        self._set_text(row, 4, human_speed(task.speed))
        self._set_text(row, 5, human_eta(task.eta))

    def set_row_colors(self, task: DownloadTask) -> None:
        self.update_task(task)

    def remove_task(self, task_id: str) -> None:
        row = self._rows.get(task_id)
        if row is None or row >= self.rowCount():
            return
        self.removeRow(row)
        self._rebuild_rows()

    def clear_all(self) -> None:
        self.setRowCount(0)
        self._rows.clear()
        self._bars.clear()
        self._status_labels.clear()

    def selected_task_id(self) -> str | None:
        row = self.currentRow()
        if row < 0:
            return None
        item = self.item(row, 0)
        return str(item.data(ID_ROLE)) if item is not None else None

    def task_ids(self) -> list[str]:
        return [
            str(self.item(row, 0).data(ID_ROLE))
            for row in range(self.rowCount())
            if self.item(row, 0) is not None
        ]

    def _rebuild_rows(self) -> None:
        self._rows = {}
        self._bars = {}
        self._status_labels = {}
        for row in range(self.rowCount()):
            item = self.item(row, 0)
            if item is None:
                continue
            task_id = str(item.data(ID_ROLE))
            self._rows[task_id] = row
            bar_wrapper = self.cellWidget(row, 2)
            if bar_wrapper is not None:
                bar = bar_wrapper.findChild(QProgressBar)
                if bar is not None:
                    self._bars[task_id] = bar
            pill = self.cellWidget(row, 1)
            if pill is not None:
                found = pill.findChild(StatusPill)
                if found is not None:
                    self._status_labels[task_id] = found

    @staticmethod
    def _numeric(text: str) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        return item

    def _set_text(self, row: int, column: int, text: str) -> None:
        item = self.item(row, column)
        if item is None:
            self.setItem(row, column, self._numeric(text))
        elif item.text() != text:
            item.setText(text)


def open_button(text: str, callback, *, object_name: str = "") -> QPushButton:
    """Botón estándar con conexión directa."""
    button = QPushButton(text)
    if object_name:
        button.setObjectName(object_name)
    button.clicked.connect(callback)
    return button


def folder_name(path: str) -> str:
    """Nombre legible de una carpeta."""
    try:
        return Path(path).name or path
    except (OSError, ValueError):
        return path
