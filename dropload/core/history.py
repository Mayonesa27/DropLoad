"""Historial de descargas completadas."""

from __future__ import annotations

import csv
import json
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from .settings import config_directory


@dataclass
class HistoryEntry:
    """Una descarga terminada."""

    when: str
    title: str
    url: str
    path: str
    size: int
    mode: str
    duration: float


class HistoryStore:
    """Lista de descargas guardada en JSON, con exportación a CSV."""

    def __init__(self, path: Path | None = None, limit: int = 100) -> None:
        self.path = path or (config_directory() / "history.json")
        self.limit = max(1, int(limit))

    def entries(self) -> list[HistoryEntry]:
        if not self.path.exists():
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        if not isinstance(raw, list):
            return []
        result: list[HistoryEntry] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            try:
                result.append(
                    HistoryEntry(
                        when=str(item.get("when", "")),
                        title=str(item.get("title", "")),
                        url=str(item.get("url", "")),
                        path=str(item.get("path", "")),
                        size=int(item.get("size", 0) or 0),
                        mode=str(item.get("mode", "video")),
                        duration=float(item.get("duration", 0.0) or 0.0),
                    )
                )
            except (TypeError, ValueError):
                continue
        return result

    def add(
        self,
        *,
        title: str,
        url: str,
        path: str,
        size: int,
        mode: str,
        duration: float = 0.0,
    ) -> HistoryEntry:
        entry = HistoryEntry(
            when=datetime.now().strftime("%d/%m/%Y %H:%M"),
            title=title,
            url=url,
            path=path,
            size=int(size or 0),
            mode=mode,
            duration=float(duration or 0.0),
        )
        items = [entry, *self.entries()][: self.limit]
        self._write(items)
        return entry

    def clear(self) -> None:
        self._write([])

    def export_csv(self, destination: Path) -> int:
        items = self.entries()
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            with destination.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle, delimiter=";")
                writer.writerow(
                    ["Fecha", "Título", "Modo", "Duración", "Tamaño", "Ruta", "URL"]
                )
                for entry in items:
                    writer.writerow(
                        [
                            entry.when,
                            entry.title,
                            "Audio" if entry.mode == "audio" else "Vídeo",
                            f"{entry.duration:.0f}",
                            str(entry.size),
                            entry.path,
                            entry.url,
                        ]
                    )
        except OSError:
            return 0
        return len(items)

    def _write(self, items: list[HistoryEntry]) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(
                json.dumps([asdict(item) for item in items], ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            temporary.replace(self.path)
        except OSError:
            pass


def now_stamp() -> float:
    return time.time()
