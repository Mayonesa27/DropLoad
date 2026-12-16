"""Perfiles ligeros de formato y calidad por sitio."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlparse

from .settings import config_directory


def site_key(url: str) -> str:
    """Dominio normalizado de una URL, sin ``www.``."""
    try:
        host = (urlparse(url).netloc or "").lower().split(":")[0]
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


class SiteProfileStore:
    """Preferencias por dominio guardadas en ``site_profiles.json``."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (config_directory() / "site_profiles.json")

    def _read(self) -> dict:
        if not self.path.is_file():
            return {}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        return raw if isinstance(raw, dict) else {}

    def get(self, url: str) -> dict:
        key = site_key(url)
        data = self._read().get(key) if key else None
        return data if isinstance(data, dict) else {}

    def save(self, url: str, values: dict) -> None:
        key = site_key(url)
        if not key:
            return
        data = self._read()
        data[key] = {
            "mode": "audio" if values.get("mode") == "audio" else "video",
            "quality": str(values.get("quality") or "best"),
            "audio_format": str(values.get("audio_format") or "mp3"),
            "audio_bitrate": str(values.get("audio_bitrate") or "192"),
            "playlist": bool(values.get("playlist")),
            "playlist_items": str(values.get("playlist_items") or ""),
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(
                json.dumps(data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            temporary.replace(self.path)
        except OSError:
            pass

    def clear(self) -> None:
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            pass
