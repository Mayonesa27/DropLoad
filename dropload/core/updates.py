"""Comprobación de la versión disponible de yt-dlp.

No se actualiza nada automáticamente desde el ejecutable: se consulta PyPI y se
avisa al usuario. En una instalación con Python, el README explica cómo actualizar
yt-dlp con pip. Así una compilación portable nunca se queda a medias intentando
modificarse a sí misma.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import dataclass
from urllib.request import Request, urlopen

PYPI_URL = "https://pypi.org/pypi/yt-dlp/json"
PROJECT_URL = "https://pypi.org/project/yt-dlp/"


@dataclass(frozen=True)
class UpdateInfo:
    """Resultado de la consulta de versión."""

    current: str
    latest: str
    error: str = ""

    @property
    def update_available(self) -> bool:
        return bool(
            self.latest
            and self.current
            and _version_key(self.latest) > _version_key(self.current)
        )


def _version_key(value: str) -> tuple[int, ...]:
    numbers = re.findall(r"\d+", value or "")
    return tuple(int(number) for number in numbers[:4]) or (0,)


def installed_ytdlp() -> str:
    """Versión de yt-dlp cargada por la aplicación."""
    try:
        import yt_dlp

        return str(yt_dlp.version.__version__)
    except Exception:  # noqa: BLE001
        return "no instalado"


def check_ytdlp(timeout: float = 8.0) -> UpdateInfo:
    """Consulta la última versión publicada en PyPI, sin lanzar excepciones."""
    current = installed_ytdlp()
    if current == "no instalado":
        return UpdateInfo(current=current, latest="", error="yt-dlp no está instalado.")
    try:
        request = Request(
            PYPI_URL,
            headers={
                "User-Agent": "DropLoad/3.0 (+https://pypi.org/project/yt-dlp/)",
                "Accept": "application/json",
            },
        )
        with urlopen(request, timeout=timeout) as response:  # noqa: S310 - URL fija
            payload = json.loads(response.read().decode("utf-8"))
        latest = str((payload.get("info") or {}).get("version") or "").strip()
        if not latest:
            return UpdateInfo(current=current, latest="", error="PyPI no devolvió la versión.")
        return UpdateInfo(current=current, latest=latest)
    except Exception as exc:  # noqa: BLE001 - sin red o PyPI caído
        return UpdateInfo(
            current=current,
            latest="",
            error=f"No se pudo consultar PyPI: {exc}",
        )


def is_frozen() -> bool:
    """True cuando se ejecuta el .exe portable de PyInstaller."""
    return bool(getattr(sys, "frozen", False))
