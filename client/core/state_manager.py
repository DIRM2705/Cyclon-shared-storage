"""Gestión de estado centralizada con persistencia."""
from __future__ import annotations
import json
import time
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field, asdict
from threading import RLock

from PySide6.QtCore import QObject, QSettings, Signal, QTimer

from client.core.signals import state_signals
from client.config.settings import settings


@dataclass
class FileInfo:
    """Información de un archivo en la nube."""
    nombre_archivo: str
    size: int
    bloques: int
    en_uso: bool = False
    nodes: List[Dict] = field(default_factory=list)
    approx_size: bool = True
    time: str = field(default_factory=lambda: time.strftime("%d/%m %H:%M"))
    
    def to_dict(self) -> Dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: Dict) -> 'FileInfo':
        return cls(**data)


@dataclass
class TransferInfo:
    """Información de una transferencia en curso."""
    transfer_id: str
    filename: str
    type: str  # "upload" o "download"
    total_blocks: int
    completed_blocks: int = 0
    status: str = "Iniciando..."
    speed: str = ""
    eta: str = ""
    error: str = ""
    cancel_requested: bool = False
    
    def progress_percent(self) -> int:
        if self.total_blocks == 0:
            return 0
        return int((self.completed_blocks / self.total_blocks) * 100)
    
    def to_dict(self) -> Dict:
        return asdict(self)


class StateManager(QObject):
    """
    Gestor de estado centralizado (singleton).
    Maneja archivos, transferencias, conexión y persistencia.
    """
    
    _instance: Optional['StateManager'] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if hasattr(self, '_initialized'):
            return
        super().__init__()
        self._initialized = True
        
        self._lock = RLock()
        self._files: Dict[str, FileInfo] = {}
        self._transfers: Dict[str, TransferInfo] = {}
        self._connected = False
        self._connection_detail = "Sin conectar"
        self._demo_mode = settings.get_demo_mode()
        
        # Archivos de persistencia
        self._state_file = Path.cwd() / ("nube_gui_demo.json" if self._demo_mode else "nube_gui_estado.json")
        
        # Timer para auto-guardado
        self._save_timer = QTimer()
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._save_state)
        self._pending_save = False
        
        # Cargar estado previo
        self._load_state()
        
        # Conectar señal de cambio de modo demo
        state_signals.demo_mode_changed.connect(self._on_demo_mode_changed)
    
    def _on_demo_mode_changed(self, enabled: bool) -> None:
        """Maneja cambio de modo demo."""
        with self._lock:
            self._demo_mode = enabled
            self._state_file = Path.cwd() / ("nube_gui_demo.json" if enabled else "nube_gui_estado.json")
            self._files.clear()
            self._save_state()
    
    # === PROPIEDADES ===
    
    @property
    def connected(self) -> bool:
        return self._connected
    
    @property
    def connection_detail(self) -> str:
        return self._connection_detail
    
    @property
    def demo_mode(self) -> bool:
        return self._demo_mode
    
    @property
    def files(self) -> Dict[str, FileInfo]:
        with self._lock:
            return dict(self._files)
    
    @property
    def transfers(self) -> Dict[str, TransferInfo]:
        with self._lock:
            return dict(self._transfers)
    
    @property
    def file_count(self) -> int:
        with self._lock:
            return len(self._files)
    
    @property
    def active_transfer_count(self) -> int:
        with self._lock:
            return sum(1 for t in self._transfers.values() 
                       if t.status not in ("Completado", "Error", "Cancelado"))
    
    # === CONEXIÓN ===
    
    def set_connected(self, connected: bool, detail: str = "") -> None:
        with self._lock:
            if self._connected != connected or self._connection_detail != detail:
                self._connected = connected
                self._connection_detail = detail or ("Conectado" if connected else "Desconectado")
                state_signals.connection_changed.emit(connected, self._connection_detail)
    
    # === ARCHIVOS ===
    
    def update_files(self, file_list: List[Dict]) -> None:
        """Actualiza la lista completa de archivos (desde listar_archivos)."""
        with self._lock:
            old_files = dict(self._files)
            self._files.clear()
            
            for f_data in file_list:
                name = f_data.get("nombre_archivo", "")
                if not name:
                    continue
                
                # Conservar info local si existe (tamaño real, fecha, nodes)
                old = old_files.get(name, {})
                
                file_info = FileInfo(
                    nombre_archivo=name,
                    size=old.get("size") if isinstance(old, FileInfo) else (old.get("size") if isinstance(old, dict) else None) 
                           or f_data.get("bloques", 0) * 1024 * 1024,
                    bloques=f_data.get("bloques", 0),
                    en_uso=f_data.get("en_uso", False),
                    nodes=f_data.get("nodes", []),
                    approx_size=not (old.get("size") if isinstance(old, dict) else None),
                    time=old.get("time", time.strftime("%d/%m %H:%M")) if isinstance(old, dict) 
                        else (old.time if isinstance(old, FileInfo) else time.strftime("%d/%m %H:%M"))
                )
                self._files[name] = file_info
            
            state_signals.files_changed.emit()
            self._schedule_save()
    
    def add_or_update_file(self, name: str, size: int, nodes: List[Dict], 
                           blocks: Optional[int] = None, busy: bool = False,
                           time_str: Optional[str] = None) -> None:
        """Añade o actualiza un archivo individual."""
        with self._lock:
            old = self._files.get(name)
            file_info = FileInfo(
                nombre_archivo=name,
                size=size,
                bloques=blocks or sum(n.get("max", 0) - n.get("min", 0) + 1 for n in nodes) if nodes else 0,
                en_uso=busy,
                nodes=nodes,
                approx_size=old.approx_size if old else True,
                time=time_str or (old.time if old else time.strftime("%d/%m %H:%M"))
            )
            self._files[name] = file_info
            state_signals.files_changed.emit()
            self._schedule_save()
    
    def remove_file(self, name: str) -> bool:
        """Elimina un archivo del estado local."""
        with self._lock:
            if name in self._files:
                del self._files[name]
                state_signals.files_changed.emit()
                self._schedule_save()
                return True
            return False
    
    def set_file_busy(self, name: str, busy: bool) -> None:
        """Marca un archivo como en uso/no en uso."""
        with self._lock:
            if name in self._files:
                self._files[name].en_uso = busy
                state_signals.files_changed.emit()
    
    def get_file(self, name: str) -> Optional[FileInfo]:
        with self._lock:
            return self._files.get(name)
    
    # === TRANSFERENCIAS ===
    
    def add_transfer(self, transfer: TransferInfo) -> None:
        """Añade una transferencia a la cola."""
        with self._lock:
            self._transfers[transfer.transfer_id] = transfer
            state_signals.transfer_started.emit(transfer.transfer_id, transfer.filename)
            self._schedule_save()
    
    def update_transfer_progress(self, transfer_id: str, completed: int, 
                                  status: str = "", speed: str = "", eta: str = "") -> None:
        """Actualiza progreso de una transferencia."""
        with self._lock:
            if transfer_id in self._transfers:
                t = self._transfers[transfer_id]
                t.completed_blocks = completed
                if status:
                    t.status = status
                if speed:
                    t.speed = speed
                if eta:
                    t.eta = eta
                state_signals.transfer_progress.emit(
                    transfer_id, completed, t.total_blocks, t.status
                )
    
    def finish_transfer(self, transfer_id: str, success: bool, message: str = "") -> None:
        """Marca una transferencia como finalizada."""
        with self._lock:
            if transfer_id in self._transfers:
                t = self._transfers[transfer_id]
                t.status = "Completado" if success else f"Error: {message}"
                if not success:
                    t.error = message
                state_signals.transfer_finished.emit(transfer_id, success, message)
                self._schedule_save()
    
    def remove_transfer(self, transfer_id: str) -> None:
        """Elimina una transferencia de la cola."""
        with self._lock:
            if transfer_id in self._transfers:
                del self._transfers[transfer_id]
                state_signals.transfer_removed.emit(transfer_id)
                self._schedule_save()
    
    def cancel_transfer(self, transfer_id: str) -> bool:
        """Solicita cancelación de una transferencia."""
        with self._lock:
            if transfer_id in self._transfers:
                self._transfers[transfer_id].cancel_requested = True
                return True
            return False
    
    def clear_completed_transfers(self) -> int:
        """Elimina transferencias completadas/error."""
        with self._lock:
            to_remove = [
                tid for tid, t in self._transfers.items()
                if t.status in ("Completado", "Error", "Cancelado")
            ]
            for tid in to_remove:
                del self._transfers[tid]
                state_signals.transfer_removed.emit(tid)
            if to_remove:
                self._schedule_save()
            return len(to_remove)
    
    # === PERSISTENCIA ===
    
    def _schedule_save(self) -> None:
        """Programa guardado diferido."""
        if not self._pending_save:
            self._pending_save = True
            self._save_timer.start(1000)  # Guardar 1s después del último cambio
    
    def _save_state(self) -> None:
        """Guarda estado en JSON."""
        self._pending_save = False
        try:
            with self._lock:
                data = {
                    "files": {k: v.to_dict() for k, v in self._files.items()},
                    "demo_mode": self._demo_mode,
                    "version": 1
                }
            self._state_file.write_text(json.dumps(data, indent=2))
        except Exception as e:
            print(f"Error guardando estado: {e}")
    
    def _load_state(self) -> None:
        """Carga estado desde JSON."""
        try:
            if self._state_file.exists():
                data = json.loads(self._state_file.read_text())
                with self._lock:
                    self._demo_mode = data.get("demo_mode", False)
                    for name, f_data in data.get("files", {}).items():
                        self._files[name] = FileInfo.from_dict(f_data)
                state_signals.files_changed.emit()
        except Exception as e:
            print(f"Error cargando estado: {e}")
    
    def force_save(self) -> None:
        """Fuerza guardado inmediato."""
        self._save_timer.stop()
        self._save_state()
    
    def shutdown(self) -> None:
        """Limpieza al cerrar."""
        self._save_timer.stop()
        self.force_save()


# Instancia global
state_manager = StateManager()