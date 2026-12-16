"""Localización de FFmpeg.

DropLoad trae FFmpeg dentro del ejecutable. La primera vez que arranca lo copia a la
carpeta de datos del usuario (``%APPDATA%\\DropLoad\\ffmpeg_bin``) y a partir de ahí
trabaja desde esa copia: no hace falta ninguna carpeta junto al ``.exe``.

Si ya hay un ``ffmpeg.exe`` en la carpeta de datos, se usa ese y no se copia nada.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from .settings import config_directory

EXECUTABLE = "ffmpeg.exe" if os.name == "nt" else "ffmpeg"
PROBE = "ffprobe.exe" if os.name == "nt" else "ffprobe"
COPIED_FILES = (EXECUTABLE, PROBE, "version.txt")

_install_attempted = False


def data_directory() -> Path:
    """Carpeta donde DropLoad guarda su propio FFmpeg."""
    return config_directory() / "ffmpeg_bin"


def _bundled_directory() -> Path | None:
    """Carpeta ``ffmpeg_bin`` empaquetada dentro del ejecutable."""
    root = getattr(sys, "_MEIPASS", None)
    if not root:
        return None
    candidate = Path(root) / "ffmpeg_bin"
    return candidate if (candidate / EXECUTABLE).is_file() else None


def _legacy_directories() -> list[Path]:
    """Carpetas antiguas: junto al ejecutable, al proyecto o en el directorio actual."""
    bases: list[Path] = []
    if getattr(sys, "frozen", False):
        bases.append(Path(sys.executable).resolve().parent)
    bases.append(Path(sys.argv[0]).resolve().parent)
    bases.append(Path(__file__).resolve().parents[2])
    bases.append(Path.cwd())

    directories: list[Path] = []
    for base in bases:
        directories.extend((base / "ffmpeg_bin", base, base.parent / "ffmpeg_bin"))
    return directories


def install_ffmpeg() -> Path | None:
    """Copia FFmpeg a la carpeta de datos si falta. Devuelve esa carpeta."""
    target = data_directory()
    if (target / EXECUTABLE).is_file():
        return target

    source = _bundled_directory()
    if source is None:
        source = next(
            (item for item in _legacy_directories() if (item / EXECUTABLE).is_file()),
            None,
        )
    if source is None:
        return None

    try:
        target.mkdir(parents=True, exist_ok=True)
        for name in COPIED_FILES:
            origin = source / name
            if not origin.is_file():
                continue
            destination = target / name
            partial = destination.with_name(destination.name + ".part")
            shutil.copyfile(origin, partial)
            partial.replace(destination)
    except OSError:
        return None
    return target if (target / EXECUTABLE).is_file() else None


def _candidate_directories() -> list[Path]:
    """Carpetas donde puede estar FFmpeg, de la más a la menos preferida."""
    directories: list[Path] = [data_directory()]
    bundled = _bundled_directory()
    if bundled is not None:
        directories.append(bundled)
    directories.extend(_legacy_directories())

    seen: set[str] = set()
    unique: list[Path] = []
    for directory in directories:
        key = os.path.normcase(str(directory))
        if key in seen:
            continue
        seen.add(key)
        unique.append(directory)
    return unique


def locate_ffmpeg() -> Path | None:
    """Ruta del ejecutable de FFmpeg, o ``None`` si no se encuentra."""
    global _install_attempted
    if not _install_attempted:
        _install_attempted = True
        install_ffmpeg()

    override = os.environ.get("DROPLOAD_FFMPEG")
    if override:
        path = Path(override)
        if path.is_file():
            return path
        candidate = path / EXECUTABLE
        if candidate.is_file():
            return candidate

    for directory in _candidate_directories():
        candidate = directory / EXECUTABLE
        if candidate.is_file():
            return candidate

    found = shutil.which("ffmpeg")
    return Path(found) if found else None


def ffmpeg_directory() -> Path | None:
    """Carpeta que contiene FFmpeg, para pasársela a yt-dlp."""
    executable = locate_ffmpeg()
    return executable.parent if executable else None


def ensure_on_path() -> Path | None:
    """Añade la carpeta de FFmpeg al PATH del proceso."""
    directory = ffmpeg_directory()
    if directory is None:
        return None
    current = os.environ.get("PATH", "")
    if os.path.normcase(str(directory)) not in os.path.normcase(current):
        os.environ["PATH"] = f"{directory}{os.pathsep}{current}"
    return directory


def ffmpeg_version() -> str:
    """Primera línea de ``ffmpeg -version``, o un aviso si no está."""
    executable = locate_ffmpeg()
    if executable is None:
        return "FFmpeg no encontrado"
    try:
        result = subprocess.run(
            [str(executable), "-version"],
            capture_output=True,
            text=True,
            timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return f"FFmpeg no se pudo ejecutar: {exc}"
    first = (result.stdout or result.stderr or "").splitlines()
    return first[0].strip() if first else "FFmpeg sin respuesta"


def download_directory() -> Path:
    """Carpeta de datos de DropLoad (registros, ajustes)."""
    return config_directory()
