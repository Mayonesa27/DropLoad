"""Estructuras de datos compartidas por el motor."""

from __future__ import annotations

from dataclasses import dataclass, field

STATUS_PENDING = "pending"
STATUS_RUNNING = "running"
STATUS_DONE = "done"
STATUS_ERROR = "error"
STATUS_CANCELLED = "cancelled"

STATUS_LABELS = {
    STATUS_PENDING: "En espera",
    STATUS_RUNNING: "Descargando",
    STATUS_DONE: "Completado",
    STATUS_ERROR: "Error",
    STATUS_CANCELLED: "Cancelado",
}


@dataclass(frozen=True)
class MediaPreview:
    """Información de un vídeo o lista antes de descargarlo."""

    url: str
    title: str
    uploader: str = ""
    duration: float = 0.0
    thumbnail: str = ""
    is_playlist: bool = False
    entries: int = 1
    heights: tuple[int, ...] = ()
    webpage_url: str = ""
    filesize: int = 0

    @property
    def display_title(self) -> str:
        return self.title or "Sin título"


@dataclass
class DownloadTask:
    """Una descarga dentro de la cola."""

    id: str
    url: str
    title: str = ""
    mode: str = "video"
    quality: str = "best"
    status: str = STATUS_PENDING
    progress: float = 0.0
    downloaded: int = 0
    total: int = 0
    speed: float = 0.0
    eta: float | None = None
    filepath: str = ""
    error: str = ""
    playlist: bool = False
    playlist_items: str = ""
    cancelled: bool = False
    started_at: float = 0.0
    finished_at: float = 0.0

    @property
    def is_playlist(self) -> bool:
        return self.playlist

    @property
    def label(self) -> str:
        return self.title or self.url

    @property
    def status_label(self) -> str:
        return STATUS_LABELS.get(self.status, self.status)

    def reset(self) -> None:
        """Deja la tarea lista para reintentarse."""
        self.status = STATUS_PENDING
        self.progress = 0.0
        self.downloaded = 0
        self.total = 0
        self.speed = 0.0
        self.eta = None
        self.error = ""
        self.cancelled = False
        self.finished_at = 0.0

    def can_start(self) -> bool:
        return self.status in {STATUS_PENDING, STATUS_ERROR, STATUS_CANCELLED}

    def can_cancel(self) -> bool:
        return self.status in {STATUS_RUNNING, STATUS_PENDING}


@dataclass
class QueueStats:
    """Resumen de la cola para las tarjetas de la ventana."""

    total: int = 0
    pending: int = 0
    running: int = 0
    done: int = 0
    failed: int = 0
    bytes_total: int = 0
    tasks: list[DownloadTask] = field(default_factory=list)
