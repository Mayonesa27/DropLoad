"""Descarga con yt-dlp: vista previa, opciones y ejecución cancelable."""

from __future__ import annotations

import shutil
import threading
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from .. import APP_NAME
from . import ffmpeg
from .models import DownloadTask, MediaPreview
from .settings import AppSettings

ProgressCallback = Callable[[float, int, int, float, float | None, str], None]
LogCallback = Callable[[str], None]


class DownloadCancelled(Exception):
    """El usuario canceló la descarga."""


class DownloadFailed(Exception):
    """Fallo con un mensaje ya preparado para el usuario."""


def validate_url(url: str) -> bool:
    """Comprueba que sea una URL http(s) con dominio."""
    text = (url or "").strip()
    if not text:
        return False
    parsed = urlparse(text if "://" in text else f"https://{text}")
    return parsed.scheme in {"http", "https"} and "." in (parsed.netloc or "")


def normalise_url(url: str) -> str:
    text = (url or "").strip()
    return text if "://" in text else f"https://{text}"


def build_format(mode: str, quality: str) -> str:
    """Selector de formato de yt-dlp para el modo y la calidad elegidos."""
    if mode == "audio":
        return "bestaudio/best"
    if quality and quality != "best":
        try:
            height = int(quality)
        except ValueError:
            height = 0
        if height > 0:
            return (
                f"bv*[height<={height}]+ba/b[height<={height}]/"
                f"bv*+ba/b"
            )
    return "bv*+ba/b"


def friendly_error(message: str) -> str:
    """Traduce los errores más habituales de yt-dlp a algo entendible."""
    text = message or ""
    lowered = text.lower()
    if "sign in to confirm" in lowered or "confirm you" in lowered:
        return (
            "El sitio pide verificar la sesión. Exporta tus cookies con la extensión "
            "«Get cookies.txt» y selecciona el archivo en Ajustes → Cookies."
        )
    if "cookies" in lowered and ("expired" in lowered or "invalid" in lowered):
        return "Las cookies no son válidas o han caducado. Expórtalas de nuevo."
    if "private video" in lowered:
        return "El vídeo es privado."
    if "video unavailable" in lowered or "not available" in lowered:
        return "El vídeo no está disponible en este momento."
    if "http error 403" in lowered:
        return "El servidor rechazó la descarga (403). Prueba con cookies actualizadas."
    if "http error 429" in lowered:
        return "Demasiadas peticiones seguidas (429). Espera unos minutos."
    if "unsupported url" in lowered:
        return "Esa dirección no es compatible con el descargador."
    if "timed out" in lowered or "timeout" in lowered:
        return "La conexión ha tardado demasiado. Comprueba tu red e inténtalo otra vez."
    if "no space left" in lowered:
        return "No hay espacio libre en el disco de destino."
    if "ffmpeg" in lowered and ("not found" in lowered or "not installed" in lowered):
        return (
            "No se encuentra FFmpeg. Reinicia DropLoad para que vuelva a copiarlo a su "
            "carpeta de datos o indica su ruta con la variable DROPLOAD_FFMPEG."
        )
    return text.strip() or "Error desconocido al descargar."


class _Logger:
    """Logger de yt-dlp que envía los mensajes a la interfaz."""

    def __init__(self, sink: LogCallback | None) -> None:
        self._sink = sink

    def debug(self, message: str) -> None:
        text = str(message or "").strip()
        if not text or text.startswith("[debug]"):
            return
        self._send(text)

    def info(self, message: str) -> None:
        self._send(str(message or "").strip())

    def warning(self, message: str) -> None:
        self._send(f"Aviso: {str(message or '').strip()}")

    def error(self, message: str) -> None:
        self._send(f"Error: {str(message or '').strip()}")

    def _send(self, text: str) -> None:
        if text and self._sink is not None:
            self._sink(text)


def cookie_options(settings: AppSettings) -> dict:
    """Opciones de cookies solo si el usuario las activó y el archivo existe."""
    if not settings.use_cookies:
        return {}
    path = Path(settings.cookies_file).expanduser()
    if not path.is_file():
        raise DownloadFailed(
            "El archivo de cookies configurado no existe. Revisa Ajustes → Cookies."
        )
    return {"cookiefile": str(path)}


def _base_options(settings: AppSettings, log: LogCallback | None) -> dict:
    options = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "nocolor": True,
        "socket_timeout": 30,
        "retries": 3,
        "fragment_retries": 3,
        "concurrent_fragment_downloads": 4,
        "logger": _Logger(log),
        "nocheckcertificate": False,
        "windowsfilenames": True,
        "overwrites": False,
        "continuedl": True,
        "trim_file_name": 120,
    }
    directory = ffmpeg.ffmpeg_directory()
    if directory is not None:
        options["ffmpeg_location"] = str(directory)
    options.update(cookie_options(settings))
    return options


def probe(url: str, settings: AppSettings) -> MediaPreview:
    """Lee los datos del vídeo o de la lista sin descargarlo."""
    from yt_dlp import YoutubeDL

    options = _base_options(settings, None)
    options.update(
        {
            "skip_download": True,
            "noplaylist": not settings.playlist,
            "extract_flat": "in_playlist",
        }
    )
    if settings.playlist and settings.playlist_items:
        options["playlist_items"] = settings.playlist_items
    target = normalise_url(url)
    try:
        with YoutubeDL(options) as ydl:
            info = ydl.extract_info(target, download=False)
    except Exception as exc:  # noqa: BLE001 - se convierte en mensaje amable
        raise DownloadFailed(friendly_error(str(exc))) from exc
    if not info:
        raise DownloadFailed("No se pudo leer la información del enlace.")

    if info.get("_type") == "playlist":
        entries = list(info.get("entries") or [])
        count = int(info.get("playlist_count") or len(entries) or 0)
        duration = 0.0
        filesize = 0
        for entry in entries:
            if entry and entry.get("duration"):
                duration += float(entry["duration"])
            if entry and (entry.get("filesize") or entry.get("filesize_approx")):
                filesize += int(entry.get("filesize") or entry.get("filesize_approx") or 0)
        return MediaPreview(
            url=target,
            title=str(info.get("title") or "Lista de reproducción"),
            uploader=str(info.get("uploader") or info.get("channel") or ""),
            duration=duration,
            thumbnail=str(info.get("thumbnail") or ""),
            is_playlist=True,
            entries=count,
            webpage_url=str(info.get("webpage_url") or target),
            filesize=filesize,
        )

    formats = info.get("formats") or []
    heights = tuple(
        sorted(
            {
                int(fmt["height"])
                for fmt in formats
                if fmt.get("height") and str(fmt.get("vcodec", "none")) != "none"
            },
            reverse=True,
        )
    )
    return MediaPreview(
        url=target,
        title=str(info.get("title") or ""),
        uploader=str(info.get("uploader") or info.get("channel") or ""),
        duration=float(info.get("duration") or 0.0),
        thumbnail=str(info.get("thumbnail") or ""),
        is_playlist=False,
        entries=1,
        heights=heights,
        webpage_url=str(info.get("webpage_url") or target),
        filesize=int(info.get("filesize") or info.get("filesize_approx") or 0),
    )


def _postprocessors(settings: AppSettings, mode: str) -> list[dict]:
    processors: list[dict] = []
    if mode == "audio":
        processors.append(
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": settings.audio_format,
                "preferredquality": settings.audio_bitrate,
            }
        )
    if settings.embed_metadata:
        processors.append({"key": "FFmpegMetadata"})
    if settings.embed_thumbnail and mode == "audio":
        processors.append({"key": "EmbedThumbnail"})
    return processors


def _output_template(task: DownloadTask) -> str:
    if task.playlist:
        return (
            "%(playlist_title,playlist_id)s/"
            "%(playlist_index)02d - %(title).120B [%(id)s].%(ext)s"
        )
    return "%(title).120B [%(id)s].%(ext)s"


def download(
    task: DownloadTask,
    settings: AppSettings,
    *,
    on_progress: ProgressCallback | None = None,
    on_log: LogCallback | None = None,
    should_cancel: Callable[[], bool] | None = None,
) -> str:
    """Descarga una tarea y devuelve la ruta del archivo o de la carpeta."""
    from yt_dlp import YoutubeDL

    directory = Path(settings.download_dir).expanduser()
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise DownloadFailed(f"No se pudo crear la carpeta de destino: {exc}") from exc

    if task.total and task.total > 0:
        try:
            free = shutil.disk_usage(directory).free
        except OSError:
            free = 0
        if free and free < task.total * 1.05 + 10 * 1024 * 1024:
            raise DownloadFailed(
                "No hay espacio suficiente en la carpeta de destino. "
                f"Libre: {free / (1024 * 1024):.1f} MB; "
                f"necesario: {task.total / (1024 * 1024):.1f} MB."
            )

    def hook(data: dict) -> None:
        if should_cancel is not None and should_cancel():
            raise DownloadCancelled()
        status = data.get("status")
        if status == "downloading":
            downloaded = int(data.get("downloaded_bytes") or 0)
            total = int(
                data.get("total_bytes") or data.get("total_bytes_estimate") or 0
            )
            percent = (downloaded / total * 100) if total else 0.0
            speed = float(data.get("speed") or 0.0)
            eta = data.get("eta")
            if on_progress is not None:
                on_progress(
                    percent,
                    downloaded,
                    total,
                    speed,
                    float(eta) if eta is not None else None,
                    str(data.get("filename") or ""),
                )
        elif status == "finished":
            total = int(
                data.get("total_bytes") or data.get("total_bytes_estimate") or 0
            )
            if on_progress is not None:
                on_progress(100.0, total, total, 0.0, 0.0, str(data.get("filename") or ""))

    mode = "audio" if task.mode == "audio" else "video"
    options = _base_options(settings, on_log)
    options.update(
        {
            "paths": {"home": str(directory)},
            "outtmpl": {"default": _output_template(task)},
            "format": build_format(mode, task.quality),
            "progress_hooks": [hook],
            "noplaylist": not task.playlist,
            "prefer_ffmpeg": True,
            "postprocessors": _postprocessors(settings, mode),
            "writethumbnail": bool(
                settings.write_thumbnail or (settings.embed_thumbnail and mode == "audio")
            ),
        }
    )
    if task.playlist and task.playlist_items:
        options["playlist_items"] = task.playlist_items
    if mode == "video":
        options["merge_output_format"] = "mp4"
    else:
        options["final_ext"] = settings.audio_format
    if settings.write_subtitles:
        options.update(
            {
                "writesubtitles": True,
                "writeautomaticsub": True,
                "subtitleslangs": [
                    code.strip()
                    for code in str(settings.subtitle_langs or "es,en").split(",")
                    if code.strip()
                ],
                "subtitlesformat": "srt/best",
            }
        )

    if on_log is not None:
        on_log(f"Iniciando descarga: {task.label}")

    try:
        with YoutubeDL(options) as ydl:
            info = ydl.extract_info(normalise_url(task.url), download=True)
    except DownloadCancelled:
        raise
    except Exception as exc:  # noqa: BLE001
        if should_cancel is not None and should_cancel():
            raise DownloadCancelled() from exc
        raise DownloadFailed(friendly_error(str(exc))) from exc

    return _result_path(info, directory)


def _result_path(info: dict | None, directory: Path) -> str:
    if not info:
        return str(directory)
    if info.get("_type") == "playlist":
        return str(directory)
    for item in info.get("requested_downloads") or []:
        path = item.get("filepath") or item.get("filename")
        if path:
            return str(path)
    for key in ("filepath", "_filename"):
        if info.get(key):
            return str(info[key])
    return str(directory)


def cancel_event() -> threading.Event:
    """Azúcar para quien prefiera un evento en lugar de una función."""
    return threading.Event()
