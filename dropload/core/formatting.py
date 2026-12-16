"""Formato legible de tamaños, velocidades y tiempos."""

from __future__ import annotations

_UNITS = ("B", "KB", "MB", "GB", "TB")


def human_size(size: float | int | None) -> str:
    """Convierte bytes a un texto corto, por ejemplo ``1.5 GB``."""
    if not size or size <= 0:
        return "—"
    value = float(size)
    unit = _UNITS[0]
    for unit in _UNITS:
        if value < 1024 or unit == _UNITS[-1]:
            break
        value /= 1024
    if unit == "B":
        return f"{int(value)} B"
    return f"{value:.1f} {unit}".replace(".0 ", " ")


def human_speed(speed: float | None) -> str:
    """Velocidad de descarga en bytes por segundo."""
    if not speed or speed <= 0:
        return "—"
    return f"{human_size(speed)}/s"


def human_duration(seconds: float | None) -> str:
    """Duración en formato ``h:mm:ss`` o ``m:ss``."""
    if seconds is None or seconds < 0:
        return "—"
    total = int(round(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def human_eta(seconds: float | None) -> str:
    """Tiempo restante estimado, con texto cuando no hay datos."""
    if seconds is None or seconds <= 0:
        return "—"
    return human_duration(seconds)


def human_count(value: int | None, singular: str = "archivo", plural: str = "archivos") -> str:
    number = int(value or 0)
    word = singular if number == 1 else plural
    return f"{number:,} {word}".replace(",", ".")
