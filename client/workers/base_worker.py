"""Worker base para operaciones asíncronas usando QRunnable."""
from __future__ import annotations
import uuid
import traceback
from typing import Any, Optional
from PySide6.QtCore import QRunnable, QObject, Signal, Slot, QThreadPool


class WorkerSignals(QObject):
    """Señales emitidas por workers."""
    started = Signal(str)           # worker_id
    progress = Signal(str, int, int, str)  # worker_id, current, total, status
    finished = Signal(str, bool, str, object)  # worker_id, success, message, result
    error = Signal(str, str)        # worker_id, error_message
    log = Signal(str, str)          # level, message


class BaseWorker(QRunnable):
    """
    Worker base que ejecuta una operación en un thread pool.
    Hereda de QRunnable para usar QThreadPool.globalInstance().
    """
    
    def __init__(self, description: str = ""):
        super().__init__()
        self.setAutoDelete(True)
        self._worker_id = str(uuid.uuid4())[:8]
        self._description = description
        self.signals = WorkerSignals()
        self._cancelled = False
    
    @property
    def worker_id(self) -> str:
        return self._worker_id
    
    @property
    def description(self) -> str:
        return self._description
    
    def cancel(self) -> None:
        """Solicita cancelación."""
        self._cancelled = True
    
    def is_cancelled(self) -> bool:
        return self._cancelled
    
    def run(self) -> None:
        """Método principal ejecutado en thread pool."""
        self.signals.started.emit(self._worker_id)
        try:
            result = self.do_work()
            if not self._cancelled:
                self.signals.finished.emit(self._worker_id, True, "Completado", result)
            else:
                self.signals.finished.emit(self._worker_id, False, "Cancelado", None)
        except Exception as e:
            if not self._cancelled:
                error_msg = f"{type(e).__name__}: {e}"
                self.signals.error.emit(self._worker_id, error_msg)
                self.signals.finished.emit(self._worker_id, False, error_msg, None)
                # Log traceback para debugging
                traceback.print_exc()
    
    def do_work(self) -> Any:
        """Implementar en subclases."""
        raise NotImplementedError
    
    def emit_progress(self, current: int, total: int, status: str = "") -> None:
        """Emite progreso."""
        self.signals.progress.emit(self._worker_id, current, total, status)
    
    def emit_log(self, level: str, message: str) -> None:
        """Emite mensaje de log."""
        self.signals.log.emit(level, message)


class WorkerManager:
    """Gestor simple para trackear workers activos."""
    
    def __init__(self):
        self._workers: dict[str, BaseWorker] = {}
    
    def start_worker(self, worker: BaseWorker) -> str:
        """Inicia un worker y lo registra."""
        self._workers[worker.worker_id] = worker
        QThreadPool.globalInstance().start(worker)
        return worker.worker_id
    
    def cancel_worker(self, worker_id: str) -> bool:
        """Cancela un worker por ID."""
        if worker_id in self._workers:
            self._workers[worker_id].cancel()
            return True
        return False
    
    def cancel_all(self) -> None:
        """Cancela todos los workers."""
        for worker in self._workers.values():
            worker.cancel()
    
    def remove_worker(self, worker_id: str) -> None:
        """Elimina worker del registro (llamar al terminar)."""
        self._workers.pop(worker_id, None)
    
    def get_active_count(self) -> int:
        return len(self._workers)
    
    def is_worker_active(self, worker_id: str) -> bool:
        return worker_id in self._workers


# Instancia global
worker_manager = WorkerManager()