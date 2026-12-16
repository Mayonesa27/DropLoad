"""Páginas de la ventana de DropLoad."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, __version__
from ..core import ffmpeg
from ..core.formatting import human_duration, human_size
from ..core.history import HistoryStore
from ..core.settings import (
    AUDIO_FORMATS,
    AppSettings,
    config_directory,
)
from .theme import DARK, Palette
from .widgets import (
    FolderField,
    IconButton,
    MetricCard,
    PreviewCard,
    QueueTable,
    folder_name,
)

MODES = (("Vídeo (MP4)", "video"), ("Solo audio", "audio"))
QUALITIES = (
    ("Mejor disponible", "best"),
    ("4K (2160p)", "2160"),
    ("2K (1440p)", "1440"),
    ("1080p", "1080"),
    ("720p", "720"),
    ("480p", "480"),
    ("360p", "360"),
)
BITRATES = ("320", "256", "192", "128", "96")
THEMES = (("Oscuro", "dark"), ("Claro", "light"), ("Sistema", "system"))
FONTS = (("Compacto", 0.9), ("Normal", 1.0), ("Grande", 1.15), ("Muy grande", 1.3))


def _index_for(items: tuple[tuple[str, object], ...], value: object) -> int:
    for index, (_label, key) in enumerate(items):
        if key == value:
            return index
    return 0


def _page_header(title: str, subtitle: str, right: QWidget | None = None) -> QHBoxLayout:
    row = QHBoxLayout()
    row.setSpacing(12)
    texts = QVBoxLayout()
    texts.setSpacing(3)
    heading = QLabel(title)
    heading.setObjectName("PageTitle")
    caption = QLabel(subtitle)
    caption.setObjectName("PageSubtitle")
    texts.addWidget(heading)
    texts.addWidget(caption)
    row.addLayout(texts)
    row.addStretch(1)
    if right is not None:
        row.addWidget(right, 0, Qt.AlignmentFlag.AlignBottom)
    return row


def _caption(text: str) -> QLabel:
    label = QLabel(text.upper())
    label.setObjectName("Section")
    return label


def _card(title: str) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("Card")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(16, 14, 16, 14)
    layout.setSpacing(11)
    layout.addWidget(_caption(title))
    return frame, layout


def _field(label: str, widget: QWidget) -> QVBoxLayout:
    column = QVBoxLayout()
    column.setSpacing(5)
    column.addWidget(_caption(label))
    column.addWidget(widget)
    return column


class BatchUrlDialog(QDialog):
    """Entrada de varias URLs separadas por líneas."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Añadir varias URLs")
        self.resize(560, 360)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 16)
        layout.setSpacing(10)

        title = QLabel("Una URL por línea")
        title.setObjectName("PageTitle")
        layout.addWidget(title)
        hint = QLabel(
            "Se añadirán a la cola con el formato y la calidad elegidos en la página "
            "de descarga. Las líneas que no sean enlaces válidos se ignoran."
        )
        hint.setObjectName("Muted")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText(
            "https://www.youtube.com/watch?v=…\nhttps://vimeo.com/…"
        )
        layout.addWidget(self.edit, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        buttons.addStretch(1)
        cancel = QPushButton("Cancelar")
        cancel.setObjectName("Ghost")
        cancel.clicked.connect(self.reject)
        accept = QPushButton("Añadir a la cola")
        accept.setObjectName("Primary")
        accept.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(accept)
        layout.addLayout(buttons)

    def urls(self) -> list[str]:
        return [line.strip() for line in self.edit.toPlainText().splitlines() if line.strip()]


class DownloadPage(QWidget):
    """Enlace, vista previa y opciones de la siguiente descarga."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        layout.addLayout(
            _page_header(
                "Nueva descarga",
                "Analiza el enlace, elige el formato y añádelo a la cola.",
            )
        )

        link_card, link_layout = _card("Enlace del vídeo o de la lista")
        search_bar = QFrame()
        search_bar.setObjectName("SearchBar")
        search_bar.setFixedHeight(48)
        search_bar.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        search_layout = QHBoxLayout(search_bar)
        search_layout.setContentsMargins(6, 0, 6, 0)
        search_layout.setSpacing(6)

        self.url_input = QLineEdit()
        self.url_input.setObjectName("SearchInput")
        self.url_input.setPlaceholderText("https://www.youtube.com/watch?v=…")
        self.url_input.setClearButtonEnabled(True)

        self.paste_button = QPushButton("Pegar")
        self.paste_button.setObjectName("Ghost")
        self.paste_button.setFixedHeight(34)
        self.paste_button.setCursor(Qt.CursorShape.PointingHandCursor)

        self.batch_button = QPushButton("Varias URLs")
        self.batch_button.setObjectName("Ghost")
        self.batch_button.setFixedHeight(34)
        self.batch_button.setCursor(Qt.CursorShape.PointingHandCursor)

        self.probe_button = QPushButton("Analizar")
        self.probe_button.setObjectName("Primary")
        self.probe_button.setFixedHeight(36)
        self.probe_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.probe_button.setMinimumWidth(104)

        search_layout.addWidget(self.url_input, 1)
        search_layout.addWidget(self.paste_button)
        search_layout.addWidget(self.batch_button)
        search_layout.addWidget(self.probe_button)
        link_layout.addWidget(search_bar)

        hint = QLabel(
            "También puedes arrastrar un enlace a la ventana. Pulsa Intro para analizarlo."
        )
        hint.setObjectName("Muted")
        link_layout.addWidget(hint)
        layout.addWidget(link_card)

        self.preview_card = PreviewCard()
        layout.addWidget(self.preview_card)

        options_card, options = _card("Opciones de descarga")
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(5)

        self.mode_combo = QComboBox()
        for label, _key in MODES:
            self.mode_combo.addItem(label)
        self.quality_combo = QComboBox()
        for label, _key in QUALITIES:
            self.quality_combo.addItem(label)
        self.audio_combo = QComboBox()
        self.audio_combo.addItems(list(AUDIO_FORMATS))
        self.bitrate_combo = QComboBox()
        self.bitrate_combo.addItems(list(BITRATES))

        for column, (text, widget) in enumerate(
            (
                ("Formato", self.mode_combo),
                ("Calidad de vídeo", self.quality_combo),
                ("Audio", self.audio_combo),
                ("Bitrate (kbps)", self.bitrate_combo),
            )
        ):
            grid.addWidget(_caption(text), 0, column)
            grid.addWidget(widget, 1, column)
            grid.setColumnStretch(column, 1)

        self.playlist_items = QLineEdit()
        self.playlist_items.setPlaceholderText("Vacío = toda la lista; ejemplo: 1-5,8")
        self.playlist_items.setClearButtonEnabled(True)
        grid.addWidget(_caption("Elementos de la lista"), 2, 0)
        grid.addWidget(self.playlist_items, 3, 0, 1, 4)
        options.addLayout(grid)

        divider = QFrame()
        divider.setObjectName("Divider")
        options.addWidget(divider)

        destination = QHBoxLayout()
        destination.setSpacing(8)
        self.folder_field = FolderField()
        self.folder_field.setToolTip("Cambiar la carpeta de descarga")
        destination.addWidget(self.folder_field, 1)

        self.open_folder_button = IconButton("external", "Abrir la carpeta de descargas")
        destination.addWidget(self.open_folder_button)

        self.playlist_check = QCheckBox("Descargar la lista completa")
        destination.addWidget(self.playlist_check)

        self.add_button = QPushButton("Añadir a la cola")
        self.add_button.setObjectName("Primary")
        self.add_button.setMinimumHeight(40)
        self.add_button.setCursor(Qt.CursorShape.PointingHandCursor)
        destination.addWidget(self.add_button)
        options.addLayout(destination)

        layout.addWidget(options_card)

        self.status_label = QLabel("Listo para analizar un enlace.")
        self.status_label.setObjectName("Muted")
        layout.addWidget(self.status_label)
        layout.addStretch(1)
        self.refresh_folder("")

    def set_palette(self, palette: Palette) -> None:
        self.folder_field.set_palette(palette)
        self.open_folder_button.set_palette(palette)

    def refresh_folder(self, path: str) -> None:
        self.folder_field.set_path(path)

    def set_mode(self, mode: str) -> None:
        self.mode_combo.setCurrentIndex(1 if mode == "audio" else 0)

    def set_playlist_items(self, value: str) -> None:
        self.playlist_items.setText(value)


class QueuePage(QWidget):
    """Cola de descargas con métricas, tabla y registro."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        self.log_toggle = QPushButton("Registro")
        self.log_toggle.setObjectName("Ghost")
        self.log_toggle.setCheckable(True)
        self.log_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        layout.addLayout(
            _page_header(
                "Cola de descargas",
                "Controla lo que se está bajando, lo que espera y lo terminado.",
                self.log_toggle,
            )
        )

        metrics = QHBoxLayout()
        metrics.setSpacing(10)
        self.queue_card = MetricCard("En cola", "0", "queue")
        self.running_card = MetricCard("Descargando", "0", "download")
        self.done_card = MetricCard("Completadas", "0", "check")
        self.size_card = MetricCard("Descargado", "—", "folder")
        for card in (
            self.queue_card,
            self.running_card,
            self.done_card,
            self.size_card,
        ):
            metrics.addWidget(card, 1)
        layout.addLayout(metrics)

        table_card = QFrame()
        table_card.setObjectName("Card")
        table_layout = QVBoxLayout(table_card)
        table_layout.setContentsMargins(8, 6, 8, 8)
        table_layout.setSpacing(0)
        self.table = QueueTable()
        table_layout.addWidget(self.table)
        layout.addWidget(table_card, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(6)
        self.start_button = QPushButton("Iniciar")
        self.start_button.setObjectName("Primary")
        self.start_all_button = QPushButton("Iniciar todo")
        self.cancel_button = QPushButton("Cancelar")
        self.cancel_button.setObjectName("Danger")
        self.remove_button = QPushButton("Quitar")
        self.clear_button = QPushButton("Limpiar terminadas")
        for button in (
            self.start_button,
            self.start_all_button,
            self.cancel_button,
            self.remove_button,
            self.clear_button,
        ):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            buttons.addWidget(button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self.log_panel = QFrame()
        self.log_panel.setObjectName("LogPanel")
        log_layout = QVBoxLayout(self.log_panel)
        log_layout.setContentsMargins(12, 9, 12, 9)
        log_layout.setSpacing(5)
        log_layout.addWidget(_caption("Actividad"))
        self.log_view = QPlainTextEdit()
        self.log_view.setObjectName("Log")
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumHeight(72)
        self.log_view.setPlaceholderText("Aquí se anota cada paso de la descarga.")
        log_layout.addWidget(self.log_view)
        layout.addWidget(self.log_panel)

        self.status_label = QLabel(f"DropLoad {__version__} · listo.")
        self.status_label.setObjectName("Muted")
        layout.addWidget(self.status_label)

        self.log_toggle.toggled.connect(self.log_panel.setVisible)

    def set_palette(self, palette: Palette) -> None:
        self.table.set_palette(palette)
        for card in (
            self.queue_card,
            self.running_card,
            self.done_card,
            self.size_card,
        ):
            card.set_palette(palette)


class HistoryPage(QWidget):
    """Historial de descargas completadas, sin ventana emergente."""

    def __init__(self, store: HistoryStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._store = store
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        layout.addLayout(
            _page_header(
                "Historial",
                "Descargas completadas en este equipo. Puedes exportarlas a CSV.",
            )
        )

        card, card_layout = _card("Descargas recientes")
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Fecha", "Título", "Modo", "Duración", "Tamaño", "Carpeta"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(34)
        self.table.setShowGrid(False)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(False)
        self.table.setWordWrap(False)
        self.table.setTextElideMode(Qt.TextElideMode.ElideRight)
        header = self.table.horizontalHeader()
        header.setHighlightSections(False)
        header.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        for column in range(5):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        card_layout.addWidget(self.table, 1)

        self.empty_label = QLabel(
            "Todavía no se ha descargado nada. Cuando termine una descarga aparecerá aquí."
        )
        self.empty_label.setObjectName("Muted")
        card_layout.addWidget(self.empty_label)
        layout.addWidget(card, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(6)
        self.export_button = QPushButton("Exportar a CSV…")
        self.export_button.clicked.connect(self._export)
        self.open_button = QPushButton("Abrir carpeta")
        self.open_button.clicked.connect(self._open_folder)
        self.clear_button = QPushButton("Borrar historial")
        self.clear_button.setObjectName("Danger")
        self.clear_button.clicked.connect(self._clear)
        for button in (self.export_button, self.open_button, self.clear_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            buttons.addWidget(button)
        buttons.addStretch(1)
        layout.addLayout(buttons)

        self.status_label = QLabel("")
        self.status_label.setObjectName("Muted")
        layout.addWidget(self.status_label)
        self.refresh()

    # ------------------------------------------------------------------ #

    def refresh(self) -> None:
        entries = self._store.entries()
        self.empty_label.setVisible(not entries)
        self.table.setVisible(bool(entries))
        self.table.setRowCount(len(entries))
        for row, entry in enumerate(entries):
            values = [
                entry.when,
                entry.title,
                "Audio" if entry.mode == "audio" else "Vídeo",
                human_duration(entry.duration),
                human_size(entry.size),
                str(Path(entry.path).parent) if entry.path else "",
            ]
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                self.table.setItem(row, column, item)
        self.status_label.setText(
            f"{len(entries)} descargas guardadas." if entries else "El historial está vacío."
        )

    def _selected_path(self) -> str:
        row = self.table.currentRow()
        if row < 0:
            return ""
        item = self.table.item(row, 5)
        return item.text() if item else ""

    def _export(self) -> None:
        default = Path.home() / f"dropload_historial_{datetime.now():%Y%m%d}.csv"
        destination, _filter = QFileDialog.getSaveFileName(
            self, "Exportar historial", str(default), "CSV (*.csv)"
        )
        if not destination:
            return
        exported = self._store.export_csv(Path(destination))
        if exported:
            self.status_label.setText(f"Se exportaron {exported} registros.")
            QMessageBox.information(
                self, "Historial exportado", f"Se exportaron {exported} registros."
            )
        else:
            QMessageBox.warning(self, "Sin datos", "No hay registros para exportar.")

    def _clear(self) -> None:
        if not self._store.entries():
            return
        answer = QMessageBox.question(
            self, "Borrar historial", "¿Eliminar todo el historial de descargas?"
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._store.clear()
            self.refresh()

    def _open_folder(self) -> None:
        path = self._selected_path()
        if not path:
            path = str(config_directory())
        if path and os.path.isdir(path):
            try:
                os.startfile(path)  # type: ignore[attr-defined]
            except OSError:
                pass


class SettingsPage(QWidget):
    """Preferencias dentro de la ventana, con guardado explícito."""

    saved = pyqtSignal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._loading = False
        self._playlist_items = ""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        layout.addLayout(
            _page_header(
                "Ajustes",
                "Apariencia, valores por defecto de descarga y archivos del historial.",
            )
        )

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        body.setObjectName("ScrollBody")
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 2, 0)
        body_layout.setSpacing(12)

        # Apariencia y comportamiento
        appearance_card, appearance = _card("Apariencia y comportamiento")
        appearance_grid = QGridLayout()
        appearance_grid.setHorizontalSpacing(14)
        appearance_grid.setVerticalSpacing(9)

        self.theme_combo = QComboBox()
        for label, _key in THEMES:
            self.theme_combo.addItem(label)
        self.font_combo = QComboBox()
        for label, _key in FONTS:
            self.font_combo.addItem(label)
        self.concurrent = QSpinBox()
        self.concurrent.setRange(1, 4)
        self.history_limit = QSpinBox()
        self.history_limit.setRange(10, 1000)
        self.history_limit.setSingleStep(10)

        appearance_grid.addLayout(_field("Tema", self.theme_combo), 0, 0)
        appearance_grid.addLayout(_field("Tamaño de letra", self.font_combo), 0, 1)
        appearance_grid.addLayout(
            _field("Descargas a la vez", self.concurrent), 1, 0
        )
        appearance_grid.addLayout(
            _field("Entradas de historial", self.history_limit), 1, 1
        )
        for column in range(2):
            appearance_grid.setColumnStretch(column, 1)
        appearance.addLayout(appearance_grid)
        body_layout.addWidget(appearance_card)

        # Valores por defecto
        defaults_card, defaults = _card("Valores por defecto de descarga")
        defaults_grid = QGridLayout()
        defaults_grid.setHorizontalSpacing(14)
        defaults_grid.setVerticalSpacing(9)

        self.mode_combo = QComboBox()
        for label, _key in MODES:
            self.mode_combo.addItem(label)
        self.quality_combo = QComboBox()
        for label, _key in QUALITIES:
            self.quality_combo.addItem(label)
        self.audio_combo = QComboBox()
        self.audio_combo.addItems(list(AUDIO_FORMATS))
        self.bitrate_combo = QComboBox()
        self.bitrate_combo.addItems(list(BITRATES))

        defaults_grid.addLayout(_field("Formato", self.mode_combo), 0, 0)
        defaults_grid.addLayout(_field("Calidad de vídeo", self.quality_combo), 0, 1)
        defaults_grid.addLayout(_field("Formato de audio", self.audio_combo), 1, 0)
        defaults_grid.addLayout(
            _field("Bitrate de audio (kbps)", self.bitrate_combo), 1, 1
        )
        for column in range(2):
            defaults_grid.setColumnStretch(column, 1)

        self.folder_field = FolderField()
        self.folder_field.setToolTip("Cambiar la carpeta de descarga")
        defaults_grid.addLayout(
            _field("Carpeta de descargas", self.folder_field), 2, 0, 1, 2
        )
        defaults.addLayout(defaults_grid)
        body_layout.addWidget(defaults_card)

        # Opciones
        options_card, options = _card("Opciones de archivo")
        self.playlist = QCheckBox("Descargar listas completas")
        self.embed_metadata = QCheckBox("Guardar título y autor")
        self.embed_thumbnail = QCheckBox("Incrustar miniatura en audios")
        self.write_thumbnail = QCheckBox("Guardar miniatura como archivo")
        self.subtitles = QCheckBox("Descargar subtítulos si existen")
        self.subtitle_langs = QLineEdit()
        self.subtitle_langs.setPlaceholderText("es,en")
        self.watch_clipboard = QCheckBox("Vigilar el portapapeles al copiar enlaces")
        self.remember_site_options = QCheckBox("Recordar formato y calidad por sitio")
        self.check_updates = QCheckBox("Buscar actualizaciones de yt-dlp al iniciar")
        options_grid = QGridLayout()
        options_grid.setHorizontalSpacing(14)
        options_grid.setVerticalSpacing(7)
        options_grid.addWidget(self.playlist, 0, 0)
        options_grid.addWidget(self.embed_metadata, 0, 1)
        options_grid.addWidget(self.embed_thumbnail, 1, 0)
        options_grid.addWidget(self.write_thumbnail, 1, 1)
        options_grid.addWidget(self.subtitles, 2, 0)
        options_grid.addLayout(
            _field("Idiomas de subtítulos", self.subtitle_langs), 2, 1
        )
        options_grid.addWidget(self.watch_clipboard, 3, 0)
        options_grid.addWidget(self.remember_site_options, 3, 1)
        options_grid.addWidget(self.check_updates, 4, 0, 1, 2)
        options_grid.setColumnStretch(0, 1)
        options_grid.setColumnStretch(1, 1)
        options.addLayout(options_grid)
        self.subtitles.toggled.connect(self.subtitle_langs.setEnabled)

        cookies_hint = QLabel(
            "Para vídeos que piden verificar la sesión: cookies.txt exportado del navegador."
        )
        cookies_hint.setObjectName("Muted")
        cookies_hint.setWordWrap(True)
        options.addWidget(cookies_hint)
        cookies_row = QHBoxLayout()
        cookies_row.setSpacing(8)
        self.use_cookies = QCheckBox("Usar cookies")
        self.cookies_path = QLineEdit()
        self.cookies_path.setPlaceholderText("cookies.txt")
        browse = QPushButton("Examinar…")
        browse.clicked.connect(self._browse_cookies)
        cookies_row.addWidget(self.use_cookies)
        cookies_row.addWidget(self.cookies_path, 1)
        cookies_row.addWidget(browse)
        options.addLayout(cookies_row)
        body_layout.addWidget(options_card)
        body_layout.addStretch(1)

        scroll.setWidget(body)
        layout.addWidget(scroll, 1)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        self.status_label = QLabel("Los cambios se aplican al guardar.")
        self.status_label.setObjectName("Muted")
        footer.addWidget(self.status_label)
        footer.addStretch(1)
        self.reset_button = QPushButton("Restaurar valores")
        self.reset_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.save_button = QPushButton("Guardar cambios")
        self.save_button.setObjectName("Primary")
        self.save_button.setMinimumHeight(38)
        self.save_button.setCursor(Qt.CursorShape.PointingHandCursor)
        footer.addWidget(self.reset_button)
        footer.addWidget(self.save_button)
        layout.addLayout(footer)

        self.folder_field.clicked.connect(self._browse_folder)
        self.reset_button.clicked.connect(self._restore_defaults)
        self.save_button.clicked.connect(self._emit_saved)
        self.use_cookies.toggled.connect(self.cookies_path.setEnabled)
        self.load(AppSettings().normalised())

    # ------------------------------------------------------------------ #

    def set_palette(self, palette: Palette) -> None:
        self.folder_field.set_palette(palette)

    def load(self, settings: AppSettings) -> None:
        self._loading = True
        self._playlist_items = settings.playlist_items
        self.theme_combo.setCurrentIndex(_index_for(THEMES, settings.theme))
        self.font_combo.setCurrentIndex(_index_for(FONTS, round(settings.font_scale, 2)))
        self.concurrent.setValue(int(settings.concurrent))
        self.history_limit.setValue(int(settings.history_limit))
        self.mode_combo.setCurrentIndex(_index_for(MODES, settings.mode))
        self.quality_combo.setCurrentIndex(_index_for(QUALITIES, settings.quality))
        self.audio_combo.setCurrentText(settings.audio_format)
        self.bitrate_combo.setCurrentText(settings.audio_bitrate)
        self.folder_field.set_path(settings.download_dir)
        self.playlist.setChecked(settings.playlist)
        self.embed_metadata.setChecked(settings.embed_metadata)
        self.embed_thumbnail.setChecked(settings.embed_thumbnail)
        self.write_thumbnail.setChecked(settings.write_thumbnail)
        self.subtitles.setChecked(settings.write_subtitles)
        self.subtitle_langs.setText(settings.subtitle_langs)
        self.subtitle_langs.setEnabled(settings.write_subtitles)
        self.watch_clipboard.setChecked(settings.watch_clipboard)
        self.remember_site_options.setChecked(settings.remember_site_options)
        self.check_updates.setChecked(settings.check_updates_on_start)
        self.use_cookies.setChecked(settings.use_cookies)
        self.cookies_path.setText(settings.cookies_file)
        self.cookies_path.setEnabled(settings.use_cookies)
        self._loading = False

    def mark_saved(self) -> None:
        self.status_label.setText("Ajustes guardados.")

    def settings(self) -> AppSettings:
        return AppSettings(
            download_dir=self.folder_field.path(),
            mode=MODES[self.mode_combo.currentIndex()][1],
            quality=QUALITIES[self.quality_combo.currentIndex()][1],
            audio_format=self.audio_combo.currentText(),
            audio_bitrate=self.bitrate_combo.currentText(),
            concurrent=self.concurrent.value(),
            playlist=self.playlist.isChecked(),
            use_cookies=self.use_cookies.isChecked(),
            cookies_file=self.cookies_path.text().strip(),
            embed_metadata=self.embed_metadata.isChecked(),
            embed_thumbnail=self.embed_thumbnail.isChecked(),
            write_subtitles=self.subtitles.isChecked(),
            subtitle_langs=self.subtitle_langs.text().strip(),
            write_thumbnail=self.write_thumbnail.isChecked(),
            watch_clipboard=self.watch_clipboard.isChecked(),
            remember_site_options=self.remember_site_options.isChecked(),
            check_updates_on_start=self.check_updates.isChecked(),
            playlist_items=self._playlist_items,
            theme=THEMES[self.theme_combo.currentIndex()][1],
            font_scale=float(FONTS[self.font_combo.currentIndex()][1]),
            history_limit=self.history_limit.value(),
        ).normalised()

    def _emit_saved(self) -> None:
        if self._loading:
            return
        self.saved.emit(self.settings())

    def _restore_defaults(self) -> None:
        self.load(AppSettings().normalised())
        self.status_label.setText("Valores por defecto cargados. Pulsa «Guardar cambios».")

    def _browse_cookies(self) -> None:
        start = (
            str(Path(self.cookies_path.text()).parent)
            if self.cookies_path.text()
            else ""
        )
        selected, _filter = QFileDialog.getOpenFileName(
            self,
            "Seleccionar cookies",
            start,
            "Cookies (*.txt);;Todos los archivos (*)",
        )
        if selected:
            self.cookies_path.setText(selected)
            self.use_cookies.setChecked(True)

    def _browse_folder(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self, "Carpeta de descargas", self.folder_field.path()
        )
        if selected:
            self.folder_field.set_path(selected)


class AboutPage(QWidget):
    """Información del programa y del entorno instalado."""

    updates_requested = pyqtSignal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        layout.addLayout(
            _page_header(
                APP_NAME,
                f"Versión {__version__} · descargador de vídeo y audio para Windows.",
            )
        )

        description_card, description = _card("Qué hace")
        text = QLabel(
            "Analiza el enlace antes de descargar, permite elegir formato y calidad, "
            "mantiene una cola con varias descargas a la vez y guarda un historial. "
            "No incluye publicidad ni envía datos a ningún servidor propio: todo se "
            "guarda en este equipo."
        )
        text.setWordWrap(True)
        text.setObjectName("Subtle")
        description.addWidget(text)
        layout.addWidget(description_card)

        environment_card, environment = _card("Entorno")
        try:
            import yt_dlp

            yt_version = yt_dlp.version.__version__
        except Exception:  # noqa: BLE001
            yt_version = "no instalado"
        self.environment_label = QLabel(
            f"yt-dlp: {yt_version}\n"
            f"FFmpeg: {ffmpeg.ffmpeg_version()}\n"
            f"Carpeta de FFmpeg: {ffmpeg.ffmpeg_directory() or 'no encontrada'}\n"
            f"Datos: {config_directory()}"
        )
        self.environment_label.setObjectName("Subtle")
        self.environment_label.setWordWrap(True)
        self.environment_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        environment.addWidget(self.environment_label)
        layout.addWidget(environment_card)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.data_button = QPushButton("Abrir carpeta de datos")
        self.data_button.clicked.connect(self._open_data)
        self.updates_button = QPushButton("Buscar actualizaciones")
        self.updates_button.clicked.connect(lambda: self.updates_requested.emit())
        actions.addWidget(self.data_button)
        actions.addWidget(self.updates_button)
        actions.addStretch(1)
        layout.addLayout(actions)

        note = QLabel(
            "Descarga contenido solo cuando tengas derecho a hacerlo y respeta las "
            "condiciones de cada sitio."
        )
        note.setObjectName("Muted")
        note.setWordWrap(True)
        layout.addWidget(note)
        layout.addStretch(1)

    def _open_data(self) -> None:
        path = config_directory()
        try:
            path.mkdir(parents=True, exist_ok=True)
        except OSError:
            return
        if os.path.isdir(path):
            try:
                os.startfile(path)  # type: ignore[attr-defined]
            except OSError:
                pass


def folder_label(path: str) -> str:
    """Compatibilidad con llamadas antiguas."""
    return folder_name(path)
