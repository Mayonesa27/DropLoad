"""DropLoad 3.0: punto de entrada.

Sin argumentos abre la interfaz gráfica. Con ``--url`` descarga desde la consola:

    python dropload.py
    python dropload.py --url "https://..." --audio
    python dropload.py --url "https://..." --quality 1080 --dir "D:\\Vídeos"
    python dropload.py --url "https://..." --list-formats
"""

from __future__ import annotations

import sys
from pathlib import Path

from dropload import APP_NAME, __version__
from dropload.cli import build_parser, run_cli


def run_gui() -> int:
    from PyQt6.QtGui import QIcon
    from PyQt6.QtWidgets import QApplication

    from dropload.ui.main_window import MainWindow

    application = QApplication(sys.argv)
    application.setApplicationName(APP_NAME)
    application.setApplicationVersion(__version__)
    for candidate in (
        Path(sys.argv[0]).resolve().parent / "logo1.ico",
        Path(__file__).resolve().parent.parent / "DropLoad" / "logo1.ico",
        Path(__file__).resolve().parent / "logo1.ico",
    ):
        if candidate.is_file():
            application.setWindowIcon(QIcon(str(candidate)))
            break
    window = MainWindow(auto_check_updates=True)
    window.show()
    return application.exec()


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.url:
        return run_cli(args)
    if args.audio or args.quality != "best" or args.dir:
        parser.error("Para descargar desde la consola indica al menos un --url.")
    return run_gui()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130) from None
