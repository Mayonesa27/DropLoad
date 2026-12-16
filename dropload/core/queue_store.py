"""Persistencia de la cola de descargas.

Solo se guardan las tareas que aún pueden reanudarse. Las completadas ya viven en
el historial y no necesitan ocupar la cola al volver a abrir la aplicación.
"""

from __future__ import annotations

import json
from pathlib import Path

from .models import (
    STATUS_CANCELLED,
    STATUS_DONE,
    STATUS_ERROR,
    STATUS_PENDING,
    STATUS_RUNNING,
    DownloadTask,
)
from .settings import config_directory

SAVEABLE = {STATUS_PENDING, STATUS_RUNNING, STATUS_ERROR, STATUS_CANCELLED}


class QueueStore:
    """Guarda y recupera las tareas pendientes en ``queue.json``."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or (config_directory() / "queue.json")

    def load(self) -> list[dict]:
        if not self.path.is_file():
            return []
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return []
        if not isinstance(raw, list):
            return []
        records: list[dict] = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            url = str(item.get("url") or "").strip()
            if not url:
                continue
            status = str(item.get("status") or STATUS_PENDING)
            if status not in SAVEABLE:
                continue
            records.append(
                {
                    "id": str(item.get("id") or ""),
                    "url": url,
                    "title": str(item.get("title") or url),
                    "mode": "audio" if item.get("mode") == "audio" else "video",
                    "quality": str(item.get("quality") or "best"),
                    "playlist": bool(item.get("playlist")),
                    "playlist_items": str(item.get("playlist_items") or ""),
                    "status": status,
                    "progress": float(item.get("progress") or 0.0),
                    "downloaded": int(item.get("downloaded") or 0),
                    "total": int(item.get("total") or 0),
                    "error": str(item.get("error") or ""),
                    "filepath": str(item.get("filepath") or ""),
                }
            )
        return records

    def save(self, tasks: list[DownloadTask]) -> bool:
        records: list[dict] = []
        for task in tasks:
            if task.status == STATUS_DONE or task.status not in SAVEABLE:
                continue
            records.append(
                {
                    "id": task.id,
                    "url": task.url,
                    "title": task.title,
                    "mode": task.mode,
                    "quality": task.quality,
                    "playlist": task.playlist,
                    "playlist_items": task.playlist_items,
                    "status": task.status,
                    "progress": task.progress,
                    "downloaded": task.downloaded,
                    "total": task.total,
                    "error": task.error,
                    "filepath": task.filepath,
                }
            )
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_suffix(".tmp")
            temporary.write_text(
                json.dumps(records, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            temporary.replace(self.path)
        except OSError:
            return False
        return True

    def clear(self) -> None:
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            pass
