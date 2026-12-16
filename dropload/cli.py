"""Interfaz de consola de DropLoad."""

from __future__ import annotations

import argparse
import sys

from . import APP_NAME, __version__
from .core import downloader, ffmpeg
from .core.formatting import human_duration, human_size, human_speed
from .core.models import DownloadTask
from .core.settings import AUDIO_FORMATS, QUALITIES, SettingsStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="dropload",
        description=f"{APP_NAME} {__version__}: descarga vídeo y audio.",
    )
    parser.add_argument(
        "--url",
        action="append",
        default=[],
        metavar="ENLACE",
        help="Enlace a descargar; se puede repetir.",
    )
    parser.add_argument("--audio", action="store_true", help="Descargar solo audio.")
    parser.add_argument(
        "--quality",
        default="best",
        choices=list(QUALITIES),
        help="Altura máxima del vídeo (best, 2160, 1080, 720…).",
    )
    parser.add_argument(
        "--audio-format",
        default="mp3",
        choices=list(AUDIO_FORMATS),
        help="Formato de audio cuando se usa --audio.",
    )
    parser.add_argument("--bitrate", default="192", help="Bitrate de audio en kbps.")
    parser.add_argument("--dir", metavar="CARPETA", help="Carpeta de destino.")
    parser.add_argument("--cookies", metavar="ARCHIVO", help="Archivo de cookies.")
    parser.add_argument(
        "--playlist",
        action="store_true",
        help="Descargar la lista completa cuando el enlace sea una lista.",
    )
    parser.add_argument(
        "--playlist-items",
        metavar="RANGO",
        default="",
        help="Elementos de la lista, por ejemplo 1-5,8.",
    )
    parser.add_argument(
        "--list-formats",
        action="store_true",
        help="Solo mostrar la información y las calidades del enlace.",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="No preguntar nada (la consola nunca pide confirmación).",
    )
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    return parser


def _progress_printer():
    last = {"step": -1}

    def callback(
        percent: float,
        downloaded: int,
        total: int,
        speed: float,
        eta,
        _name: str,
    ) -> None:
        step = int(percent // 10)
        if step == last["step"]:
            return
        last["step"] = step
        remaining = human_duration(eta) if eta else "—"
        print(
            f"  {percent:5.1f} %  {human_size(downloaded)} de {human_size(total)}  "
            f"{human_speed(speed)}  queda {remaining}",
            flush=True,
        )

    return callback


def run_cli(args: argparse.Namespace) -> int:
    """Descarga los enlaces indicados y devuelve el código de salida."""
    store = SettingsStore()
    settings = store.load()
    if args.dir:
        settings.download_dir = args.dir
    if args.cookies:
        settings.cookies_file = args.cookies
        settings.use_cookies = True
    if args.playlist:
        settings.playlist = True
    if args.playlist_items:
        settings.playlist_items = args.playlist_items
    if args.audio:
        settings.mode = "audio"
    settings.audio_format = args.audio_format
    settings.audio_bitrate = args.bitrate
    settings.quality = args.quality
    ffmpeg.ensure_on_path()

    if ffmpeg.locate_ffmpeg() is None:
        print(
            "Aviso: no se ha encontrado FFmpeg; las conversiones y uniones fallarán.",
            file=sys.stderr,
        )

    exit_code = 0
    for raw in args.url:
        url = downloader.normalise_url(raw)
        if not downloader.validate_url(url):
            print(f"Enlace no válido: {raw}", file=sys.stderr)
            exit_code = 2
            continue
        if args.list_formats:
            try:
                preview = downloader.probe(url, settings)
            except downloader.DownloadFailed as exc:
                print(f"Error: {exc}", file=sys.stderr)
                exit_code = 1
                continue
            print(f"Título: {preview.display_title}")
            if preview.uploader:
                print(f"Autor: {preview.uploader}")
            if preview.duration:
                print(f"Duración: {human_duration(preview.duration)}")
            if preview.is_playlist:
                print(f"Lista con {preview.entries} elementos")
            if preview.heights:
                print("Calidades: " + ", ".join(f"{height}p" for height in preview.heights))
            continue

        task = DownloadTask(
            id=f"cli-{abs(hash(url)) % 10**8}",
            url=url,
            title=url,
            mode="audio" if args.audio else "video",
            quality="best" if args.audio else args.quality,
            playlist=args.playlist,
            playlist_items=settings.playlist_items,
        )
        print(f"Descargando {url}")
        try:
            path = downloader.download(
                task,
                settings,
                on_progress=_progress_printer(),
                on_log=lambda message: None,
                should_cancel=lambda: False,
            )
        except downloader.DownloadCancelled:
            print("  Cancelado.")
            exit_code = 1
            continue
        except downloader.DownloadFailed as exc:
            print(f"  Error: {exc}", file=sys.stderr)
            exit_code = 1
            continue
        print(f"  Guardado en: {path}")
    return exit_code
