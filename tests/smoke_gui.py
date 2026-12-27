"""Prueba de humo de la interfaz, sin mostrar ventanas ni usar la red."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from PyQt6.QtWidgets import QApplication  # noqa: E402

from dropload.ui.main_window import MainWindow  # noqa: E402


def main() -> int:
    application = QApplication([])
    window = MainWindow()
    window.show()

    window.url_input.setText("https://example.com/video")
    task = window._create_task(
        "https://example.com/video", "Vídeo de prueba", "video", "1080", False
    )
    task.status = "running"
    task.progress = 42.0
    task.total = 10 * 1024 * 1024
    task.speed = 1024 * 1024
    task.eta = 8.0
    window.table.update_task(task)
    window._refresh_stats()

    checks = {
        "páginas": window.stack.count(),
        "filas en la cola": window.table.rowCount(),
        "columnas": window.table.columnCount(),
        "tarjeta descargando": window.running_card.value.text(),
        "tamaño descargado": window.size_card.value.text(),
        "botón analizar": window.probe_button.text(),
        "ffmpeg": window.ffmpeg_badge.text(),
        "yt-dlp": window.ytdlp_badge.text(),
        "carpeta": window.folder_field.path(),
        "nombre de carpeta": window.folder_field.name.text(),
        "contador de cola": window.queue_nav.text(),
    }
    for label, value in checks.items():
        print(f"{label}: {value}")

    window.history_nav.click()
    print("página historial:", window.stack.currentIndex())
    window.settings_nav.click()
    print("página ajustes:", window.stack.currentIndex())
    print("ajustes leídos:", window.settings_page.settings().mode)
    print("cookies habilitadas:", window.settings_page.cookies_path.isEnabled())
    window.about_nav.click()
    print("página acerca de:", window.stack.currentIndex())
    window.download_nav.click()
    print("página descarga:", window.stack.currentIndex())

    window.mode_combo.setCurrentIndex(1)
    print("audio habilitado:", window.audio_combo.isEnabled())
    print("calidad deshabilitada:", not window.quality_combo.isEnabled())

    window._log("prueba de humo")
    print("registro:", window.log_view.toPlainText().splitlines()[-1])
    application.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
