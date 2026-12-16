"""Ventana de comprobación de actualizaciones de yt-dlp."""

from __future__ import annotations

from PyQt6.QtCore import QThread, QTimer, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)

from .. import APP_NAME, __version__
from ..core.updates import PROJECT_URL, UpdateInfo, check_ytdlp


class UpdateCheckWorker(QThread):
    """Consulta PyPI sin bloquear la interfaz."""

    checked = pyqtSignal(object)

    def run(self) -> None:
        self.checked.emit(check_ytdlp())


class UpdateDialog(QDialog):
    """La típica ventana de «buscando actualizaciones»."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Buscar actualizaciones")
        self.setMinimumWidth(470)
        self.setModal(False)
        self._worker: UpdateCheckWorker | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)

        self.status = QLabel("Buscando actualizaciones de yt-dlp…")
        self.status.setObjectName("PageTitle")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)

        self.detail = QLabel(
            f"{APP_NAME} {__version__} está comprobando la última versión publicada "
            "del motor de descargas. Esto no modifica nada por sí solo."
        )
        self.detail.setObjectName("Muted")
        self.detail.setWordWrap(True)
        layout.addWidget(self.detail)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(8)
        layout.addWidget(self.progress)

        self.result = QLabel("")
        self.result.setObjectName("Subtle")
        self.result.setWordWrap(True)
        self.result.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.result.hide()
        layout.addWidget(self.result)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self.link_button = QPushButton("Abrir página de yt-dlp")
        self.link_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.link_button.clicked.connect(self._open_project)
        self.link_button.hide()
        buttons.addWidget(self.link_button)
        buttons.addStretch(1)

        self.close_button = QPushButton("Omitir")
        self.close_button.setObjectName("Ghost")
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.clicked.connect(self._close_or_skip)
        buttons.addWidget(self.close_button)
        layout.addLayout(buttons)

        QTimer.singleShot(120, self.start_check)

    def start_check(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self.progress.show()
        self.result.hide()
        self.link_button.hide()
        self.close_button.setText("Omitir")
        self.status.setText("Buscando actualizaciones de yt-dlp…")
        self._worker = UpdateCheckWorker(self)
        self._worker.checked.connect(self._on_checked)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.start()

    def _on_checked(self, info: object) -> None:
        if not isinstance(info, UpdateInfo):
            return
        self.progress.hide()
        self.result.show()
        if info.error:
            self.status.setText("No se pudo comprobar la actualización")
            self.result.setText(
                f"{info.error}\n\nPuedes seguir usando {APP_NAME} sin problema. "
                "Comprueba tu conexión y vuelve a intentarlo desde «Acerca de»."
            )
        elif info.update_available:
            self.status.setText("Hay una versión nueva de yt-dlp")
            self.result.setText(
                f"Instalada: {info.current}\n"
                f"Disponible: {info.latest}\n\n"
                "Las webs de vídeo cambian a menudo; si alguna descarga falla, "
                "actualiza yt-dlp o descarga una versión nueva de DropLoad."
            )
            self.link_button.show()
        else:
            self.status.setText("yt-dlp está actualizado")
            self.result.setText(
                f"Versión instalada: {info.current}\n"
                f"Última publicada: {info.latest}\n\n"
                "No hay nada que actualizar ahora mismo."
            )
        self.close_button.setText("Cerrar")
        self.adjustSize()

    def _on_worker_finished(self) -> None:
        if self._worker is not None:
            self._worker.deleteLater()
            self._worker = None

    def _open_project(self) -> None:
        QDesktopServices.openUrl(QUrl(PROJECT_URL))

    def _close_or_skip(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            self.reject()
        else:
            self.accept()

    def closeEvent(self, event) -> None:  # noqa: N802 - API de Qt
        if self._worker is not None and self._worker.isRunning():
            self._worker.wait(9000)
        super().closeEvent(event)
