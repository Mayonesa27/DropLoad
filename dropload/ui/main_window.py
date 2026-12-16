"""Ventana principal de DropLoad."""

from __future__ import annotations

import os
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen

from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, __version__
from ..core import downloader, ffmpeg
from ..core.formatting import human_count, human_duration, human_size
from ..core.profiles import SiteProfileStore
from ..core.queue_store import QueueStore
from ..core.history import HistoryStore
from ..core.models import (
    STATUS_CANCELLED,
    STATUS_DONE,
    STATUS_ERROR,
    STATUS_PENDING,
    STATUS_RUNNING,
    DownloadTask,
    MediaPreview,
)
from ..core.settings import AppSettings, SettingsStore
from . import assets
from .icons import icon
from .pages import (
    QUALITIES,
    AboutPage,
    BatchUrlDialog,
    DownloadPage,
    HistoryPage,
    QueuePage,
    SettingsPage,
)
from .theme import DARK, Palette, resolve_theme, stylesheet
from .update_dialog import UpdateDialog
from .widgets import NavButton

SIDEBAR_WIDTH = 236


def _fetch_thumbnail(url: str, limit: int = 4_000_000) -> bytes | None:
    """Descarga la miniatura; cualquier fallo se ignora."""
    try:
        request = Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0)"})
        with urlopen(request, timeout=10) as response:  # noqa: S310 - URL de la vista previa
            data = response.read(limit + 1)
        return data if len(data) <= limit else None
    except Exception:  # noqa: BLE001 - la miniatura es opcional
        return None


class ProbeWorker(QThread):
    """Analiza un enlace sin descargarlo."""

    probed = pyqtSignal(object, object)
    failed = pyqtSignal(str)

    def __init__(self, url: str, settings: AppSettings) -> None:
        super().__init__()
        self._url = url
        self._settings = settings

    def run(self) -> None:
        try:
            preview = downloader.probe(self._url, self._settings)
        except downloader.DownloadFailed as exc:
            self.failed.emit(str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(downloader.friendly_error(str(exc)))
            return
        thumbnail = _fetch_thumbnail(preview.thumbnail) if preview.thumbnail else None
        self.probed.emit(preview, thumbnail)


class DownloadWorker(QThread):
    """Descarga una tarea en su propio hilo."""

    progressed = pyqtSignal(str, float, int, int, float, object)
    finished_ok = pyqtSignal(str, str)
    failed_task = pyqtSignal(str, str)
    cancelled_task = pyqtSignal(str)
    logged = pyqtSignal(str)

    def __init__(self, task: DownloadTask, settings: AppSettings) -> None:
        super().__init__()
        self._task = task
        self._settings = settings
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    def run(self) -> None:
        task = self._task
        try:
            path = downloader.download(
                task,
                self._settings,
                on_progress=lambda percent, downloaded, total, speed, eta, name: self.progressed.emit(
                    task.id, percent, downloaded, total, speed, eta
                ),
                on_log=self.logged.emit,
                should_cancel=self._cancel.is_set,
            )
        except downloader.DownloadCancelled:
            self.cancelled_task.emit(task.id)
            return
        except downloader.DownloadFailed as exc:
            self.failed_task.emit(task.id, str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            self.failed_task.emit(task.id, downloader.friendly_error(str(exc)))
            return
        self.finished_ok.emit(task.id, path)


class MainWindow(QMainWindow):
    """Ventana principal."""

    def __init__(self, auto_check_updates: bool = True) -> None:
        super().__init__()
        self.store = SettingsStore()
        self.settings: AppSettings = self.store.load()
        self.history = HistoryStore(limit=self.settings.history_limit)
        self.queue_store = QueueStore()
        self.profiles = SiteProfileStore()
        self.tasks: dict[str, DownloadTask] = {}
        self.workers: dict[str, DownloadWorker] = {}
        self.preview: MediaPreview | None = None
        self._probe_worker: ProbeWorker | None = None
        self._counter = 0
        self._last_clipboard = ""
        self._auto_check_updates = auto_check_updates
        self.update_dialog: UpdateDialog | None = None
        self.palette: Palette = DARK

        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.resize(1200, 840)
        self.setMinimumSize(1040, 720)
        self.setAcceptDrops(True)
        self.setWindowIcon(assets.app_icon())

        ffmpeg.ensure_on_path()
        self._build_ui()
        self._restore_queue()
        self._bind_signals()
        self._sync_from_settings()
        self.apply_theme()
        self._refresh_badges()
        self._update_actions()
        self._last_clipboard = QApplication.clipboard().text()
        self._log(f"{APP_NAME} {__version__} iniciado.")
        if auto_check_updates:
            QTimer.singleShot(900, self._maybe_check_updates)

    # ------------------------------------------------------------------ #
    # Construcción de la interfaz
    # ------------------------------------------------------------------ #

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        shell = QHBoxLayout(central)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        shell.addWidget(self._build_sidebar())

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(26, 20, 26, 16)
        content_layout.setSpacing(14)

        self.stack = QStackedWidget()
        self.download_page = DownloadPage()
        self.queue_page = QueuePage()
        self.history_page = HistoryPage(self.history)
        self.settings_page = SettingsPage()
        self.about_page = AboutPage()
        for page in (
            self.download_page,
            self.queue_page,
            self.history_page,
            self.settings_page,
            self.about_page,
        ):
            self.stack.addWidget(page)
        content_layout.addWidget(self.stack, 1)
        shell.addWidget(content, 1)

        # Alias cortos: el resto de la ventana y las pruebas los usan.
        page = self.download_page
        self.url_input = page.url_input
        self.paste_button = page.paste_button
        self.batch_button = page.batch_button
        self.playlist_items = page.playlist_items
        self.probe_button = page.probe_button
        self.preview_card = page.preview_card
        self.mode_combo = page.mode_combo
        self.quality_combo = page.quality_combo
        self.audio_combo = page.audio_combo
        self.bitrate_combo = page.bitrate_combo
        self.folder_field = page.folder_field
        self.open_folder_button = page.open_folder_button
        self.playlist_check = page.playlist_check
        self.playlist_items = page.playlist_items
        self.add_button = page.add_button

        queue = self.queue_page
        self.queue_card = queue.queue_card
        self.running_card = queue.running_card
        self.done_card = queue.done_card
        self.size_card = queue.size_card
        self.table = queue.table
        self.start_button = queue.start_button
        self.start_all_button = queue.start_all_button
        self.cancel_button = queue.cancel_button
        self.remove_button = queue.remove_button
        self.clear_button = queue.clear_button
        self.log_view = queue.log_view
        self.log_panel = queue.log_panel
        self.log_toggle = queue.log_toggle

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(SIDEBAR_WIDTH)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 20, 16, 16)
        layout.setSpacing(6)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        logo = QLabel()
        logo.setFixedSize(36, 36)
        logo.setPixmap(assets.app_pixmap(36))
        brand_row.addWidget(logo)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(0)
        name = QLabel(APP_NAME)
        name.setObjectName("Brand")
        version = QLabel(f"versión {__version__}")
        version.setObjectName("BrandSub")
        brand_text.addWidget(name)
        brand_text.addWidget(version)
        brand_row.addLayout(brand_text)
        brand_row.addStretch(1)
        layout.addLayout(brand_row)
        layout.addSpacing(16)

        self._section(layout, "Descargas")
        self.download_nav = NavButton("download", "Descargar")
        self.queue_nav = NavButton("queue", "Cola")
        self.download_nav.setChecked(True)
        layout.addWidget(self.download_nav)
        layout.addWidget(self.queue_nav)

        layout.addSpacing(12)
        self._section(layout, "Sistema")
        self.history_nav = NavButton("clock", "Historial")
        self.settings_nav = NavButton("sliders", "Ajustes")
        self.about_nav = NavButton("info", "Acerca de")
        layout.addWidget(self.history_nav)
        layout.addWidget(self.settings_nav)
        layout.addWidget(self.about_nav)

        self._nav_group = QButtonGroup(self)
        self._nav_group.setExclusive(True)
        sidebar_navs = (
            self.download_nav,
            self.queue_nav,
            self.history_nav,
            self.settings_nav,
            self.about_nav,
        )
        # El orden debe coincidir con el de la pila de páginas.
        for button in sidebar_navs:
            self._nav_group.addButton(button)

        layout.addStretch(1)

        divider = QFrame()
        divider.setObjectName("Divider")
        layout.addWidget(divider)
        layout.addSpacing(8)
        self._section(layout, "Entorno")

        self.ffmpeg_badge = QLabel("FFmpeg")
        self.ffmpeg_badge.setObjectName("Badge")
        self.ytdlp_badge = QLabel("yt-dlp")
        self.ytdlp_badge.setObjectName("Badge")
        layout.addWidget(self.ffmpeg_badge)
        layout.addWidget(self.ytdlp_badge)

        layout.addSpacing(10)
        theme_row = QHBoxLayout()
        theme_row.setSpacing(8)
        self.theme_button = NavButton("sun", "", checkable=False)
        self.theme_button.setFixedWidth(38)
        self.theme_button.setToolTip("Cambiar entre tema oscuro y claro")
        self.theme_hint = QLabel("Tema oscuro")
        self.theme_hint.setObjectName("Muted")
        theme_row.addWidget(self.theme_button)
        theme_row.addWidget(self.theme_hint)
        theme_row.addStretch(1)
        layout.addLayout(theme_row)

        self._nav_buttons = (*sidebar_navs, self.theme_button)
        return sidebar

    @staticmethod
    def _section(layout: QVBoxLayout, text: str) -> None:
        label = QLabel(text.upper())
        label.setObjectName("Section")
        label.setContentsMargins(6, 2, 0, 2)
        layout.addWidget(label)

    def _bind_signals(self) -> None:
        self.download_nav.clicked.connect(lambda: self._show_page(0))
        self.queue_nav.clicked.connect(lambda: self._show_page(1))
        self.history_nav.clicked.connect(lambda: self._show_page(2))
        self.settings_nav.clicked.connect(lambda: self._show_page(3))
        self.about_nav.clicked.connect(lambda: self._show_page(4))
        self.theme_button.clicked.connect(self._toggle_theme)

        self.url_input.returnPressed.connect(self._probe)
        self.url_input.textChanged.connect(self._update_actions)
        self.paste_button.clicked.connect(self._paste)
        self.batch_button.clicked.connect(self._open_batch)
        self.probe_button.clicked.connect(self._probe)
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        self.folder_field.clicked.connect(self._choose_directory)
        self.open_folder_button.clicked.connect(self._open_destination)
        self.add_button.clicked.connect(self._add_current)
        self.playlist_check.toggled.connect(self.playlist_items.setEnabled)

        self.table.itemSelectionChanged.connect(self._update_actions)
        self.table.cellDoubleClicked.connect(self._open_task_folder)
        self.start_button.clicked.connect(self._start_selected)
        self.start_all_button.clicked.connect(self._start_all)
        self.cancel_button.clicked.connect(self._cancel_selected)
        self.remove_button.clicked.connect(self._remove_selected)
        self.clear_button.clicked.connect(self._clear_finished)
        self.log_toggle.setChecked(True)

        self.settings_page.saved.connect(self._apply_settings)
        self.about_page.updates_requested.connect(self._show_update_dialog)
        QApplication.clipboard().dataChanged.connect(self._on_clipboard_changed)

    # ------------------------------------------------------------------ #
    # Actualizaciones, cola persistente y ayudas de entrada
    # ------------------------------------------------------------------ #

    def _maybe_check_updates(self) -> None:
        if self._auto_check_updates and self.settings.check_updates_on_start:
            self._show_update_dialog()

    def _show_update_dialog(self) -> None:
        if self.update_dialog is not None and self.update_dialog.isVisible():
            self.update_dialog.raise_()
            self.update_dialog.activateWindow()
            return
        dialog = UpdateDialog(self)
        dialog.finished.connect(self._clear_update_dialog)
        self.update_dialog = dialog
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _clear_update_dialog(self, _result: int) -> None:
        self.update_dialog = None

    def _restore_queue(self) -> None:
        restored = 0
        for record in self.queue_store.load():
            url = str(record.get("url") or "")
            if not downloader.validate_url(url):
                continue
            status = str(record.get("status") or STATUS_PENDING)
            if status == STATUS_RUNNING:
                status = STATUS_PENDING
            task = DownloadTask(
                id=str(record.get("id") or f"task-{uuid.uuid4().hex[:10]}"),
                url=url,
                title=str(record.get("title") or url),
                mode="audio" if record.get("mode") == "audio" else "video",
                quality=str(record.get("quality") or "best"),
                status=status,
                playlist=bool(record.get("playlist")),
                playlist_items=str(record.get("playlist_items") or ""),
                total=int(record.get("total") or 0),
                filepath=str(record.get("filepath") or ""),
                error=str(record.get("error") or ""),
            )
            if task.id in self.tasks:
                task.id = f"task-{uuid.uuid4().hex[:10]}"
            if status == STATUS_PENDING:
                task.progress = 0.0
                task.downloaded = 0
            self.tasks[task.id] = task
            self.table.add_task(task)
            restored += 1
        if restored:
            self._refresh_stats()
            self._log(f"Se restauraron {restored} descargas de la cola.")

    def _save_queue(self) -> None:
        self.queue_store.save(list(self.tasks.values()))

    def _open_batch(self) -> None:
        dialog = BatchUrlDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self._add_batch(dialog.urls())

    def _playlist_range(self) -> str | None:
        text = self.playlist_items.text().strip()
        if not self.playlist_check.isChecked() or not text:
            return ""
        cleaned = AppSettings(playlist_items=text).normalised().playlist_items
        if not cleaned:
            QMessageBox.warning(
                self,
                "Rango no válido",
                "Escribe elementos como 1-5,8, o deja el campo vacío para toda la lista.",
            )
            return None
        return cleaned

    def _add_batch(self, raw_urls: list[str]) -> None:
        playlist_range = self._playlist_range()
        if playlist_range is None:
            return
        mode = "audio" if self.mode_combo.currentIndex() == 1 else "video"
        quality = QUALITIES[self.quality_combo.currentIndex()][1]
        playlist = self.playlist_check.isChecked()
        added = 0
        skipped = 0
        for raw in raw_urls:
            url = downloader.normalise_url(raw)
            if not downloader.validate_url(url):
                skipped += 1
                continue
            if any(
                task.url == url
                and task.mode == mode
                and task.playlist == playlist
                and task.status in {STATUS_PENDING, STATUS_RUNNING}
                for task in self.tasks.values()
            ):
                skipped += 1
                continue
            task = self._create_task(
                url,
                url,
                mode,
                quality,
                playlist,
                playlist_items=playlist_range,
            )
            self._remember_site_profile(url)
            added += 1
        if added:
            self.settings.playlist_items = playlist_range
            self.store.save(self.settings)
            self._show_page(1)
            self._schedule()
            self._log(f"Añadidas {added} URLs a la cola.")
            self._msg(f"Añadidas {added} URLs a la cola.")
        else:
            QMessageBox.information(
                self,
                "Sin URLs nuevas",
                "No había enlaces válidos que no estuvieran ya en la cola.",
            )
        if skipped:
            self._log(f"Se omitieron {skipped} enlaces vacíos, no válidos o duplicados.")

    def _apply_site_profile(self, url: str) -> None:
        if not self.settings.remember_site_options:
            return
        profile = self.profiles.get(url)
        if not profile:
            return
        mode = "audio" if profile.get("mode") == "audio" else "video"
        self.mode_combo.setCurrentIndex(1 if mode == "audio" else 0)
        quality = str(profile.get("quality") or "best")
        for index, (_label, key) in enumerate(QUALITIES):
            if key == quality:
                self.quality_combo.setCurrentIndex(index)
                break
        audio_format = str(profile.get("audio_format") or "mp3")
        if self.audio_combo.findText(audio_format) >= 0:
            self.audio_combo.setCurrentText(audio_format)
        bitrate = str(profile.get("audio_bitrate") or "192")
        if self.bitrate_combo.findText(bitrate) >= 0:
            self.bitrate_combo.setCurrentText(bitrate)
        self.playlist_check.setChecked(bool(profile.get("playlist")))
        self.playlist_items.setText(str(profile.get("playlist_items") or ""))
        self._on_mode_changed()
        self._log(f"Perfil del sitio aplicado: {url}")

    def _remember_site_profile(self, url: str) -> None:
        if not self.settings.remember_site_options:
            return
        self.profiles.save(
            url,
            {
                "mode": "audio" if self.mode_combo.currentIndex() == 1 else "video",
                "quality": QUALITIES[self.quality_combo.currentIndex()][1],
                "audio_format": self.audio_combo.currentText(),
                "audio_bitrate": self.bitrate_combo.currentText(),
                "playlist": self.playlist_check.isChecked(),
                "playlist_items": self.playlist_items.text().strip(),
            },
        )

    def _on_clipboard_changed(self) -> None:
        if not self.settings.watch_clipboard:
            return
        text = QApplication.clipboard().text().strip()
        if not text or text == self._last_clipboard:
            return
        self._last_clipboard = text
        if not downloader.validate_url(text):
            return
        if text != self.url_input.text().strip():
            self.url_input.setText(text)
            self._show_page(0)
            self._msg("Enlace copiado detectado. Pulsa «Analizar».")

    def _show_page(self, index: int) -> None:
        if self.stack.currentIndex() == index:
            return
        self.stack.setCurrentIndex(index)
        buttons = (
            self.download_nav,
            self.queue_nav,
            self.history_nav,
            self.settings_nav,
            self.about_nav,
        )
        for position, button in enumerate(buttons):
            button.setChecked(position == index)
        if index == 2:
            self.history_page.refresh()
        elif index == 3:
            self.settings_page.load(self.settings)

    # ------------------------------------------------------------------ #
    # Tema y distintivos
    # ------------------------------------------------------------------ #

    def apply_theme(self) -> None:
        self.palette = resolve_theme(self.settings.theme)
        check = assets.checkmark_icon()
        check_path = str(check).replace("\\", "/") if check is not None else ""
        application = QApplication.instance()
        if application is not None:
            application.setStyleSheet(
                stylesheet(self.palette, check_path, self.settings.font_scale)
            )
            application.setWindowIcon(assets.app_icon())

        for button in self._nav_buttons:
            button.set_palette(self.palette)
        self._update_theme_button()

        self.download_page.set_palette(self.palette)
        self.queue_page.set_palette(self.palette)
        self.settings_page.set_palette(self.palette)
        self.download_page.refresh_folder(self.settings.download_dir)
        for task in self.tasks.values():
            self.table.update_task(task)

    def _update_theme_button(self) -> None:
        dark = self.palette.name == "dark"
        self.theme_button.setIcon(
            icon("sun" if dark else "moon", self.palette.text_secondary, 18)
        )
        self.theme_hint.setText("Tema oscuro" if dark else "Tema claro")

    def _toggle_theme(self) -> None:
        self.settings.theme = "light" if self.palette.name == "dark" else "dark"
        self.store.save(self.settings)
        self.settings_page.load(self.settings)
        self.apply_theme()
        self._msg(f"Tema {'oscuro' if self.settings.theme == 'dark' else 'claro'} activado.")

    def _apply_settings(self, settings: object) -> None:
        if not isinstance(settings, AppSettings):
            return
        self.settings = settings.normalised()
        self.settings.playlist_items = self.playlist_items.text().strip()
        saved = self.store.save(self.settings)
        self.history.limit = self.settings.history_limit
        self._sync_from_settings()
        self.apply_theme()
        self._refresh_stats()
        self._log("Ajustes guardados.")
        self.settings_page.mark_saved()
        if not saved:
            self.settings_page.status_label.setText(
                "No se pudo escribir settings.json; los cambios duran hasta cerrar."
            )

    def _refresh_badges(self) -> None:
        version = ffmpeg.ffmpeg_version()
        if version.lower().startswith("ffmpeg version"):
            self.ffmpeg_badge.setText("FFmpeg listo")
            self.ffmpeg_badge.setObjectName("BadgeOk")
        else:
            self.ffmpeg_badge.setText("FFmpeg no encontrado")
            self.ffmpeg_badge.setObjectName("BadgeWarn")
        self.ffmpeg_badge.setToolTip(version)
        try:
            import yt_dlp

            ytdlp = yt_dlp.version.__version__
        except Exception:  # noqa: BLE001
            ytdlp = "no instalado"
        self.ytdlp_badge.setText(f"yt-dlp {ytdlp}")
        self.ytdlp_badge.setObjectName("Badge")
        self.ytdlp_badge.setToolTip("Motor de descargas")
        for badge in (self.ffmpeg_badge, self.ytdlp_badge):
            badge.style().unpolish(badge)
            badge.style().polish(badge)

    # ------------------------------------------------------------------ #
    # Acciones
    # ------------------------------------------------------------------ #

    def _paste(self) -> None:
        text = QApplication.clipboard().text().strip()
        if text:
            self.url_input.setText(text)
            self._msg("Enlace pegado. Pulsa «Analizar».")

    def _probe(self) -> None:
        if self._probe_worker is not None:
            return
        url = downloader.normalise_url(self.url_input.text())
        if not downloader.validate_url(url):
            QMessageBox.warning(
                self, "Enlace no válido", "Pega un enlace http o https completo."
            )
            return
        self.probe_button.setEnabled(False)
        self.probe_button.setText("Analizando…")
        self._msg("Leyendo el enlace…")
        worker = ProbeWorker(url, self.settings)
        worker.probed.connect(self._on_probed)
        worker.failed.connect(self._on_probe_failed)
        worker.finished.connect(self._on_probe_finished)
        self._probe_worker = worker
        worker.start()

    def _on_probed(self, preview: MediaPreview, thumbnail: object) -> None:
        self.preview = preview
        self.preview_card.show_preview(
            preview, thumbnail if isinstance(thumbnail, bytes) else None
        )
        self._apply_site_profile(preview.url)
        if preview.is_playlist:
            self.playlist_check.setChecked(True)
        self._msg(f"Analizado: {preview.display_title}")
        self._log(f"Analizado: {preview.display_title}")

    def _on_probe_failed(self, message: str) -> None:
        self.preview = None
        self.preview_card.clear()
        self._msg("No se pudo analizar el enlace.")
        self._log(f"Error al analizar: {message}")
        QMessageBox.warning(self, "No se pudo analizar", message)

    def _on_probe_finished(self) -> None:
        if self._probe_worker is not None:
            self._probe_worker.deleteLater()
            self._probe_worker = None
        self.probe_button.setEnabled(True)
        self.probe_button.setText("Analizar")

    def _on_mode_changed(self) -> None:
        audio = self.mode_combo.currentIndex() == 1
        self.quality_combo.setEnabled(not audio)
        self.audio_combo.setEnabled(audio)
        self.bitrate_combo.setEnabled(audio)

    def _choose_directory(self) -> None:
        selected = QFileDialog.getExistingDirectory(
            self, "Carpeta de descargas", self.settings.download_dir
        )
        if not selected:
            return
        self.settings.download_dir = selected
        self.store.save(self.settings)
        self.download_page.refresh_folder(selected)
        self.settings_page.load(self.settings)
        self._msg(f"Carpeta de descargas: {selected}")

    def _open_destination(self) -> None:
        path = self.settings.download_dir
        try:
            Path(path).mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        if os.path.isdir(path):
            try:
                os.startfile(path)  # type: ignore[attr-defined]
            except OSError:
                pass

    def _add_current(self) -> None:
        url = downloader.normalise_url(self.url_input.text())
        if not downloader.validate_url(url):
            QMessageBox.warning(
                self, "Enlace no válido", "Pega un enlace http o https completo."
            )
            return
        mode = "audio" if self.mode_combo.currentIndex() == 1 else "video"
        quality = QUALITIES[self.quality_combo.currentIndex()][1]
        playlist = self.playlist_check.isChecked()
        playlist_range = self._playlist_range()
        if playlist_range is None:
            return
        title = ""
        total = 0
        if self.preview is not None and self.preview.url == url:
            title = self.preview.display_title
            playlist = playlist or self.preview.is_playlist
            total = self.preview.filesize
        for task in self.tasks.values():
            if (
                task.url == url
                and task.mode == mode
                and task.playlist == playlist
                and task.status in {STATUS_PENDING, STATUS_RUNNING}
            ):
                QMessageBox.information(
                    self,
                    "Ya está en la cola",
                    "Ese enlace ya está esperando o descargándose.",
                )
                return
        task = self._create_task(
            url,
            title,
            mode,
            quality,
            playlist,
            playlist_items=playlist_range,
            total=total,
        )
        self.settings.playlist_items = playlist_range
        self.store.save(self.settings)
        self._remember_site_profile(url)
        self.url_input.clear()
        self.preview = None
        self.preview_card.clear()
        self._log(f"Añadido a la cola: {task.label}")
        self._msg(f"Añadido: {task.label}")
        self._show_page(1)
        self._schedule()

    def _create_task(
        self,
        url: str,
        title: str,
        mode: str,
        quality: str,
        playlist: bool,
        *,
        playlist_items: str = "",
        total: int = 0,
    ) -> DownloadTask:
        self._counter += 1
        task = DownloadTask(
            id=f"task-{uuid.uuid4().hex[:10]}",
            url=url,
            title=title or url,
            mode=mode,
            quality=quality if mode == "video" else "best",
            playlist=playlist,
            playlist_items=playlist_items if playlist else "",
            total=max(0, int(total or 0)),
            status=STATUS_PENDING,
        )
        self.tasks[task.id] = task
        self.table.add_task(task)
        self._refresh_stats()
        self._update_actions()
        self._save_queue()
        return task

    # ------------------------------------------------------------------ #
    # Cola y trabajadores
    # ------------------------------------------------------------------ #

    def _schedule(self) -> None:
        for task in list(self.tasks.values()):
            if len(self.workers) >= self.settings.concurrent:
                break
            if task.status == STATUS_PENDING and task.id not in self.workers:
                self._start_task(task)
        self._refresh_stats()
        self._update_actions()

    def _start_task(self, task: DownloadTask) -> None:
        task.status = STATUS_RUNNING
        task.started_at = time.time()
        task.error = ""
        task.cancelled = False
        self.table.update_task(task)
        self._save_queue()

        worker = DownloadWorker(task, self.settings)
        worker.progressed.connect(self._on_progress)
        worker.finished_ok.connect(self._on_finished)
        worker.failed_task.connect(self._on_failed)
        worker.cancelled_task.connect(self._on_cancelled)
        worker.logged.connect(self._log)
        worker.finished.connect(lambda task_id=task.id: self._on_worker_finished(task_id))
        self.workers[task.id] = worker
        worker.start()
        self._msg(f"Descargando: {task.label}")

    def _on_progress(
        self,
        task_id: str,
        percent: float,
        downloaded: int,
        total: int,
        speed: float,
        eta: object,
    ) -> None:
        task = self.tasks.get(task_id)
        if task is None:
            return
        task.progress = max(0.0, min(100.0, float(percent)))
        task.downloaded = int(downloaded or 0)
        task.total = int(total or task.total)
        task.speed = float(speed or 0.0)
        task.eta = float(eta) if eta is not None else None
        self.table.update_task(task)
        remaining = human_duration(task.total - task.downloaded) if task.total else "—"
        self._msg(
            f"{task.label} · {task.progress:.0f} % · {human_size(task.total)} · "
            f"quedan {remaining}"
        )
        self._refresh_stats()

    def _on_finished(self, task_id: str, path: str) -> None:
        task = self.tasks.get(task_id)
        if task is None:
            return
        task.status = STATUS_DONE
        task.progress = 100.0
        task.speed = 0.0
        task.eta = 0.0
        task.filepath = path
        task.finished_at = time.time()
        size = 0
        try:
            target = Path(path)
            if target.is_file():
                size = target.stat().st_size
                task.total = size
            elif target.is_dir():
                size = sum(f.stat().st_size for f in target.rglob("*") if f.is_file())
                task.total = size
        except OSError:
            pass
        self.table.update_task(task)
        self.history.add(
            title=task.label,
            url=task.url,
            path=path,
            size=size,
            mode=task.mode,
            duration=max(0.0, task.finished_at - task.started_at),
        )
        self.history_page.refresh()
        self._save_queue()
        self._log(f"Completado: {task.label} ({human_size(size)}) → {path}")
        self._msg(f"Completado: {task.label}")
        self._refresh_stats()

    def _on_failed(self, task_id: str, message: str) -> None:
        task = self.tasks.get(task_id)
        if task is None:
            return
        task.status = STATUS_CANCELLED if task.cancelled else STATUS_ERROR
        task.error = message
        task.speed = 0.0
        task.eta = None
        task.finished_at = time.time()
        self.table.update_task(task)
        self._save_queue()
        self._log(f"Error en «{task.label}»: {message}")
        self._msg(f"Error: {message}")
        self._refresh_stats()

    def _on_cancelled(self, task_id: str) -> None:
        task = self.tasks.get(task_id)
        if task is None:
            return
        task.status = STATUS_CANCELLED
        task.speed = 0.0
        task.eta = None
        task.finished_at = time.time()
        self.table.update_task(task)
        self._save_queue()
        self._msg(f"Cancelado: {task.label}")
        self._log(f"Cancelado: {task.label}")

    def _on_worker_finished(self, task_id: str) -> None:
        worker = self.workers.pop(task_id, None)
        if worker is not None:
            worker.deleteLater()
        self._schedule()

    def _selected_task(self) -> DownloadTask | None:
        task_id = self.table.selected_task_id()
        return self.tasks.get(task_id) if task_id else None

    def _start_selected(self) -> None:
        task = self._selected_task()
        if task is None:
            return
        if task.status in {STATUS_ERROR, STATUS_CANCELLED}:
            task.reset()
            self.table.update_task(task)
        if task.status == STATUS_PENDING:
            self._schedule()

    def _start_all(self) -> None:
        for task in self.tasks.values():
            if task.status in {STATUS_ERROR, STATUS_CANCELLED}:
                task.reset()
                self.table.update_task(task)
        self._schedule()

    def _cancel_selected(self) -> None:
        task = self._selected_task()
        if task is None:
            return
        if task.status == STATUS_PENDING:
            task.status = STATUS_CANCELLED
            self.table.update_task(task)
            self._save_queue()
            self._log(f"Cancelado antes de empezar: {task.label}")
            self._refresh_stats()
            self._update_actions()
            return
        worker = self.workers.get(task.id)
        if worker is not None:
            task.cancelled = True
            worker.cancel()
            self._msg(f"Cancelando: {task.label}…")

    def _remove_selected(self) -> None:
        task = self._selected_task()
        if task is None:
            return
        if task.status == STATUS_RUNNING:
            QMessageBox.information(
                self,
                "Descarga en curso",
                "Cancela la descarga antes de quitarla de la cola.",
            )
            return
        self.tasks.pop(task.id, None)
        self.table.remove_task(task.id)
        self._save_queue()
        self._refresh_stats()
        self._update_actions()

    def _clear_finished(self) -> None:
        for task in list(self.tasks.values()):
            if task.status in {STATUS_DONE, STATUS_CANCELLED, STATUS_ERROR}:
                self.tasks.pop(task.id, None)
                self.table.remove_task(task.id)
        self._save_queue()
        self._refresh_stats()
        self._update_actions()

    def _open_task_folder(self, row: int, _column: int) -> None:
        item = self.table.item(row, 0)
        if item is None:
            return
        task = self.tasks.get(str(item.data(Qt.ItemDataRole.UserRole)))
        path = task.filepath if task else ""
        folder = (
            str(Path(path).parent)
            if path and Path(path).is_file()
            else self.settings.download_dir
        )
        if os.path.isdir(folder):
            try:
                os.startfile(folder)  # type: ignore[attr-defined]
            except OSError:
                pass

    def _refresh_stats(self) -> None:
        pending = sum(1 for t in self.tasks.values() if t.status == STATUS_PENDING)
        running = sum(1 for t in self.tasks.values() if t.status == STATUS_RUNNING)
        done = [t for t in self.tasks.values() if t.status == STATUS_DONE]
        total = sum(t.total for t in done)
        self.queue_card.set_value(str(pending), "Descargas esperando")
        self.queue_card.set_hint("Pendientes de empezar")
        self.running_card.set_value(str(running))
        self.running_card.set_hint(f"Máximo {self.settings.concurrent} a la vez")
        self.done_card.set_value(str(len(done)))
        self.done_card.set_hint(human_count(len(done), "descarga", "descargas"))
        self.size_card.set_value(human_size(total), "Suma de las completadas")
        self.size_card.set_hint("Total de archivos terminados")
        self.queue_nav.set_count(pending + running)

    def _update_actions(self) -> None:
        task = self._selected_task()
        busy = any(t.status == STATUS_RUNNING for t in self.tasks.values())
        self.start_button.setEnabled(
            task is not None
            and task.status in {STATUS_PENDING, STATUS_ERROR, STATUS_CANCELLED}
        )
        self.start_all_button.setEnabled(
            any(
                t.status in {STATUS_PENDING, STATUS_ERROR, STATUS_CANCELLED}
                for t in self.tasks.values()
            )
        )
        self.cancel_button.setEnabled(
            task is not None and task.status in {STATUS_RUNNING, STATUS_PENDING}
        )
        self.remove_button.setEnabled(task is not None and task.status != STATUS_RUNNING)
        self.clear_button.setEnabled(
            any(
                t.status in {STATUS_DONE, STATUS_CANCELLED, STATUS_ERROR}
                for t in self.tasks.values()
            )
        )
        self.add_button.setEnabled(bool(self.url_input.text().strip()))
        if busy:
            self._msg("Descargando…")

    # ------------------------------------------------------------------ #
    # Preferencias
    # ------------------------------------------------------------------ #

    def _sync_from_settings(self) -> None:
        settings = self.settings
        self.mode_combo.setCurrentIndex(1 if settings.mode == "audio" else 0)
        for index, (_label, key) in enumerate(QUALITIES):
            if key == settings.quality:
                self.quality_combo.setCurrentIndex(index)
                break
        self.audio_combo.setCurrentText(settings.audio_format)
        self.bitrate_combo.setCurrentText(settings.audio_bitrate)
        self.playlist_check.setChecked(settings.playlist)
        self.download_page.set_playlist_items(settings.playlist_items)
        self.download_page.refresh_folder(settings.download_dir)
        self.settings_page.load(settings)
        self.playlist_items.setEnabled(settings.playlist)
        self._on_mode_changed()

    # ------------------------------------------------------------------ #
    # Utilidades
    # ------------------------------------------------------------------ #

    def _msg(self, text: str) -> None:
        for label in (self.download_page.status_label, self.queue_page.status_label):
            label.setText(text)

    def _log(self, message: str) -> None:
        text = str(message or "").strip()
        if not text:
            return
        self.log_view.appendPlainText(f"[{datetime.now():%H:%M:%S}] {text}")

    def dragEnterEvent(self, event) -> None:  # noqa: N802 - API de Qt
        if event.mimeData().hasUrls() or event.mimeData().hasText():
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:  # noqa: N802 - API de Qt
        mime = event.mimeData()
        if mime.hasUrls():
            for url in mime.urls():
                if url.isValid():
                    self.url_input.setText(url.toString())
                    break
        elif mime.hasText():
            self.url_input.setText(mime.text().strip())
        event.acceptProposedAction()
        self._msg("Enlace recibido. Pulsa «Analizar».")
        self._show_page(0)

    def closeEvent(self, event) -> None:  # noqa: N802 - API de Qt
        for task_id, worker in list(self.workers.items()):
            task = self.tasks.get(task_id)
            if task is not None:
                task.cancelled = True
            worker.cancel()
            worker.wait(3000)
        if self._probe_worker is not None:
            self._probe_worker.wait(1000)
        self._save_queue()
        super().closeEvent(event)
