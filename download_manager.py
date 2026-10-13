import os
import uuid
import time
import logging
import threading
import concurrent.futures
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any

from PySide6.QtCore import QObject, Signal

logger = logging.getLogger("offstream")


@dataclass
class DownloadTask:
    task_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    url: str = ""
    title: str = "Aguardando..."
    source: str = "YouTube"  # "YouTube" ou "Spotify"
    formato: str = "MP4"
    qualidade: str = ""
    download_directory: str = ""
    track_number: Optional[int] = None
    total_tracks: Optional[int] = None
    spotify_songs: Optional[List[Any]] = None
    thumbnail_url: str = ""
    artist: str = ""
    album: str = ""
    cancel_event: threading.Event = field(default_factory=threading.Event)
    last_emit_time: float = 0.0
    stage: str = "Na fila"


class DownloadManager(QObject):
    """
    Gerenciador unificado de downloads com pool de threads,
    sinais Qt thread-safe, cancelamento individual e controle de concorrência.
    """
    task_started = Signal(str)                                         # task_id
    task_progress = Signal(str, float, float, float, float, str)       # task_id, downloaded, total, speed, eta, stage
    task_status = Signal(str, str)                                     # task_id, status_message
    task_finished = Signal(str, str, dict)                             # task_id, filepath, metadata
    task_error = Signal(str, str)                                      # task_id, error_msg
    task_cancelled = Signal(str)                                       # task_id

    def __init__(self, concurrent_downloads: int = 1, parent=None):
        super().__init__(parent)
        self.concurrent_downloads = max(1, concurrent_downloads)
        self.pool = concurrent.futures.ThreadPoolExecutor(max_workers=self.concurrent_downloads)
        self.active_tasks: Dict[str, DownloadTask] = {}
        self.futures: Dict[str, concurrent.futures.Future] = {}
        self.lock = threading.Lock()

    def set_concurrent_downloads(self, count: int):
        new_count = max(1, count)
        with self.lock:
            if new_count != self.concurrent_downloads:
                self.concurrent_downloads = new_count
                old_pool = self.pool
                self.pool = concurrent.futures.ThreadPoolExecutor(max_workers=self.concurrent_downloads)
                old_pool.shutdown(wait=False)
                logger.info(f"[DownloadManager] Concorrência atualizada para {new_count}")

    def submit_task(self, task: DownloadTask):
        with self.lock:
            self.active_tasks[task.task_id] = task
            future = self.pool.submit(self._worker_wrapper, task)
            self.futures[task.task_id] = future
            logger.info(f"[DownloadManager] Tarefa submetida: {task.task_id} ({task.title})")

    def cancel_task(self, task_id: str):
        with self.lock:
            task = self.active_tasks.get(task_id)
            if task:
                task.cancel_event.set()
                logger.info(f"[DownloadManager] Solicitado cancelamento da tarefa: {task_id}")
                self.task_status.emit(task_id, "Cancelando...")

    def cancel_all(self):
        with self.lock:
            for task in self.active_tasks.values():
                task.cancel_event.set()
            logger.info("[DownloadManager] Cancelamento em massa solicitado")

    def has_active_tasks(self) -> bool:
        with self.lock:
            return bool(self.active_tasks)

    def active_task_count(self) -> int:
        with self.lock:
            return len(self.active_tasks)

    def shutdown(self, cancel_pending: bool = True):
        logger.info("[DownloadManager] Desligando DownloadManager...")
        if cancel_pending:
            self.cancel_all()
        with self.lock:
            self.pool.shutdown(wait=False, cancel_futures=cancel_pending)

    def _worker_wrapper(self, task: DownloadTask):
        self.task_started.emit(task.task_id)
        try:
            if task.cancel_event.is_set():
                self.task_cancelled.emit(task.task_id)
                return

            if task.source == "Spotify":
                self._run_spotify_task(task)
            else:
                self._run_youtube_task(task)

        except Exception as e:
            if task.cancel_event.is_set() or "cancelado" in str(e).lower():
                logger.info(f"[DownloadManager] Tarefa cancelada confirmada: {task.task_id}")
                self.task_cancelled.emit(task.task_id)
            else:
                err_msg = str(e)
                logger.error(f"[DownloadManager] Erro na tarefa {task.task_id}: {err_msg}")
                self.task_error.emit(task.task_id, err_msg)
        finally:
            with self.lock:
                self.active_tasks.pop(task.task_id, None)
                self.futures.pop(task.task_id, None)

    def _run_youtube_task(self, task: DownloadTask):
        from downloaders.youtube_downloader import execute_youtube_download_task
        execute_youtube_download_task(task, self)

    def _run_spotify_task(self, task: DownloadTask):
        from downloaders.spotify_downloader import execute_spotify_download_task
        execute_spotify_download_task(task, self)
