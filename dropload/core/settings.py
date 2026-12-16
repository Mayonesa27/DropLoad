"""Ajustes persistentes de la aplicación."""

from __future__ import annotations

import json
import os
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

THEMES = ("dark", "light", "system")
MODES = ("video", "audio")
AUDIO_FORMATS = ("mp3", "m4a", "opus", "flac")
QUALITIES = ("best", "2160", "1440", "1080", "720", "480", "360")
BITRATES = ("320", "256", "192", "128", "96")


def config_directory() -> Path:
    """Carpeta de configuración del usuario."""
    base = os.environ.get("APPDATA") or os.environ.get("XDG_CONFIG_HOME")
    if base:
        return Path(base) / "DropLoad"
    return Path.home() / ".dropload"


def default_download_directory() -> Path:
    """Carpeta de descargas del usuario, si existe."""
    profile = os.environ.get("USERPROFILE")
    candidate = Path(profile) / "Downloads" if profile else Path.home() / "Downloads"
    return candidate


@dataclass
class AppSettings:
    """Preferencias editables."""

    download_dir: str = field(default_factory=lambda: str(default_download_directory()))
    mode: str = "video"
    quality: str = "best"
    audio_format: str = "mp3"
    audio_bitrate: str = "192"
    concurrent: int = 2
    playlist: bool = False
    use_cookies: bool = False
    cookies_file: str = ""
    embed_metadata: bool = True
    embed_thumbnail: bool = True
    write_subtitles: bool = False
    subtitle_langs: str = "es,en"
    write_thumbnail: bool = False
    playlist_items: str = ""
    watch_clipboard: bool = False
    remember_site_options: bool = True
    check_updates_on_start: bool = True
    theme: str = "dark"
    font_scale: float = 1.0
    history_limit: int = 100

    def normalised(self) -> "AppSettings":
        """Copia con todos los valores dentro de rangos válidos."""
        mode = self.mode if self.mode in MODES else "video"
        quality = str(self.quality) if str(self.quality) in QUALITIES else "best"
        audio_format = self.audio_format if self.audio_format in AUDIO_FORMATS else "mp3"
        bitrate = str(self.audio_bitrate) if str(self.audio_bitrate) in BITRATES else "192"
        theme = self.theme if self.theme in THEMES else "dark"
        folder = str(self.download_dir or "").strip() or str(default_download_directory())
        return AppSettings(
            download_dir=folder,
            mode=mode,
            quality=quality,
            audio_format=audio_format,
            audio_bitrate=bitrate,
            concurrent=int(min(max(int(self.concurrent or 2), 1), 4)),
            playlist=bool(self.playlist),
            use_cookies=bool(self.use_cookies),
            cookies_file=str(self.cookies_file or "").strip(),
            embed_metadata=bool(self.embed_metadata),
            embed_thumbnail=bool(self.embed_thumbnail),
            write_subtitles=bool(self.write_subtitles),
            subtitle_langs=_clean_subtitle_langs(self.subtitle_langs),
            write_thumbnail=bool(self.write_thumbnail),
            playlist_items=_clean_playlist_items(self.playlist_items),
            watch_clipboard=bool(self.watch_clipboard),
            remember_site_options=bool(self.remember_site_options),
            check_updates_on_start=bool(self.check_updates_on_start),
            theme=theme,
            font_scale=min(max(float(self.font_scale or 1.0), 0.85), 1.4),
            history_limit=int(min(max(int(self.history_limit or 100), 10), 1000)),
        )

    def to_dict(self) -> dict:
        return asdict(self)


def _clean_playlist_items(value: object) -> str:
    """Normaliza un rango tipo ``1-5,8``; vacío significa toda la lista."""
    text = re.sub(r"\s+", "", str(value or ""))
    if not text:
        return ""
    if re.fullmatch(r"\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*", text):
        return text
    return ""


def _clean_subtitle_langs(value: object) -> str:
    tokens = [token.strip() for token in str(value or "").split(",")]
    valid = [token for token in tokens if re.fullmatch(r"[A-Za-z]{2,8}", token)]
    return ",".join(valid[:8]) or "es,en"


class SettingsStore:
    """Carga y guarda los ajustes en JSON."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (config_directory() / "settings.json")

    def load(self) -> AppSettings:
        if not self.path.exists():
            return AppSettings().normalised()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            self._quarantine()
            return AppSettings().normalised()
        if not isinstance(raw, dict):
            return AppSettings().normalised()
        known = set(AppSettings.__dataclass_fields__)
        data = {key: value for key, value in raw.items() if key in known}
        try:
            return AppSettings(**data).normalised()
        except (TypeError, ValueError):
            return AppSettings().normalised()

    def save(self, settings: AppSettings) -> bool:
        settings = settings.normalised()
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(
                json.dumps(settings.to_dict(), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            temporary.replace(self.path)
            return True
        except OSError:
            return False

    def _quarantine(self) -> None:
        try:
            self.path.replace(self.path.with_suffix(".invalid"))
        except OSError:
            pass
