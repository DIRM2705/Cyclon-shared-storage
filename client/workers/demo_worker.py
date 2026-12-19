"""Workers simulados para modo demo (sin red)."""
from __future__ import annotations
import time
import random
from pathlib import Path
from typing import Any

from client.workers.base_worker import BaseWorker
from client.core.client_wrapper import client_wrapper
from client.core.state_manager import state_manager, TransferInfo
from client.core.signals import state_signals, client_signals


class DemoConnectWorker(BaseWorker):
    """Simula conexión en modo demo."""
    
    def __init__(self):
        super().__init__("Modo demo: simulando conexión...")
    
    def do_work(self) -> Any:
        self.emit_log("INFO", "Modo demo activado (sin red)")
        self.emit_progress(0, 3, "Inicializando demo...")
        time.sleep(0.3)
        
        self.emit_progress(1, 3, "Generando claves demo...")
        time.sleep(0.2)
        
        self.emit_progress(2, 3, "Conectando a servidores demo...")
        time.sleep(0.3)
        
        self.emit_progress(3, 3, "¡Listo!")
        time.sleep(0.2)
        
        state_manager.set_connected(True, "Modo demo activo")
        client_signals.connected.emit(True, "Modo demo activo")
        
        # Cargar archivos demo existentes
        self.emit_log("INFO", "Cargando archivos demo...")
        # Los archivos demo ya están en client_wrapper._demo_store
        # state_manager se actualiza automáticamente
        
        return {"success": True, "demo": True}
    
    def cancel(self) -> None:
        super().cancel()


class DemoRefreshWorker(BaseWorker):
    """Simula refresco en modo demo."""
    
    def __init__(self):
        super().__init__("Modo demo: refrescando...")
    
    def do_work(self) -> Any:
        self.emit_log("INFO", "Actualizando lista demo...")
        self.emit_progress(0, 2, "Leyendo almacenamiento demo...")
        time.sleep(0.3)
        
        self.emit_progress(1, 2, "Procesando...")
        time.sleep(0.2)
        
        self.emit_progress(2, 2, "Completado")
        
        # Forzar actualización del state_manager (ya tiene los archivos demo)
        state_manager._load_state()  # Recargar por si acaso
        state_signals.files_changed.emit()
        
        self.emit_log("INFO", f"Lista demo actualizada: {state_manager.file_count} archivo(s)")
        return {"success": True, "demo": True}
    
    def cancel(self) -> None:
        super().cancel()


class DemoUploadWorker(BaseWorker):
    """Simula subida en modo demo."""
    
    def __init__(self, file_path: Path, dest: str = "upload"):
        super().__init__(f"Demo: subiendo {file_path.name}...")
        self._file_path = file_path
        self._dest = dest
        self._transfer_id: str | None = None
    
    def do_work(self) -> Any:
        file_size = self._file_path.stat().st_size
        total_blocks = max(1, (file_size + 1024*1024 - 1) // (1024*1024))
        
        self._transfer_id = f"demo_up_{self._worker_id}_{self._file_path.name}"
        transfer = TransferInfo(
            transfer_id=self._transfer_id,
            filename=self._file_path.name,
            type="upload",
            total_blocks=total_blocks,
            status="Iniciando simulación...",
        )
        state_manager.add_transfer(transfer)
        
        self.emit_log("INFO", f"Simulando subida: {self._file_path.name} ({self._format_size(file_size)})")
        
        # Simular progreso por bloques
        for block in range(total_blocks + 1):
            if self.is_cancelled():
                state_manager.finish_transfer(self._transfer_id, False, "Cancelado por usuario")
                return {"success": False, "cancelled": True}
            
            progress = int((block / total_blocks) * 100) if total_blocks > 0 else 100
            self.emit_progress(block, total_blocks, f"Subiendo bloque {block}/{total_blocks}...")
            state_manager.update_transfer_progress(self._transfer_id, block, f"Bloque {block}/{total_blocks}")
            
            # Latencia variable por bloque
            time.sleep(random.uniform(0.15, 0.4))
        
        # Guardar en demo store
        data = self._file_path.read_bytes()
        client_wrapper._demo_store[self._file_path.name] = data
        
        # Calcular nodos demo
        nodes = client_wrapper._calculate_demo_nodes(file_size)
        
        state_manager.add_or_update_file(
            name=self._file_path.name,
            size=file_size,
            nodes=nodes,
            blocks=total_blocks,
            busy=False,
            time_str=time.strftime("%d/%m %H:%M")
        )
        
        state_manager.finish_transfer(self._transfer_id, True, "Simulación completada")
        client_signals.file_uploaded.emit(self._file_path.name, nodes, "Completado (demo)")
        
        self.emit_log("INFO", f"Subida demo completada: {self._file_path.name}")
        self.emit_progress(total_blocks, total_blocks, "Completado (demo)")
        
        return {"success": True, "filename": self._file_path.name, "demo": True}
    
    def cancel(self) -> None:
        super().cancel()
        if self._transfer_id:
            state_manager.cancel_transfer(self._transfer_id)
    
    def _format_size(self, size: int) -> str:
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} TB"


class DemoDownloadWorker(BaseWorker):
    """Simula descarga en modo demo."""
    
    def __init__(self, filename: str, target_dir: str):
        super().__init__(f"Demo: descargando {filename}...")
        self._filename = filename
        self._target_dir = target_dir
        self._transfer_id: str | None = None
    
    def do_work(self) -> Any:
        data = client_wrapper._demo_store.get(self._filename)
        if data is None:
            self.emit_log("ERROR", f"Archivo no encontrado en demo: {self._filename}")
            return {"success": False, "error": "Archivo no encontrado"}
        
        file_size = len(data)
        total_blocks = max(1, (file_size + 1024*1024 - 1) // (1024*1024))
        
        self._transfer_id = f"demo_dl_{self._worker_id}_{self._filename}"
        transfer = TransferInfo(
            transfer_id=self._transfer_id,
            filename=self._filename,
            type="download",
            total_blocks=total_blocks,
            status="Iniciando simulación...",
        )
        state_manager.add_transfer(transfer)
        
        self.emit_log("INFO", f"Simulando descarga: {self._filename} ({self._format_size(file_size)})")
        
        for block in range(total_blocks + 1):
            if self.is_cancelled():
                state_manager.finish_transfer(self._transfer_id, False, "Cancelado por usuario")
                return {"success": False, "cancelled": True}
            
            self.emit_progress(block, total_blocks, f"Descargando bloque {block}/{total_blocks}...")
            state_manager.update_transfer_progress(self._transfer_id, block, f"Bloque {block}/{total_blocks}")
            
            time.sleep(random.uniform(0.1, 0.3))
        
        # Guardar archivo
        target_path = Path(self._target_dir) / self._filename
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(data)
        
        nodes = client_wrapper._calculate_demo_nodes(file_size)
        
        state_manager.add_or_update_file(
            name=self._filename,
            size=file_size,
            nodes=nodes,
            blocks=total_blocks,
            busy=False,
            time_str=time.strftime("%d/%m %H:%M")
        )
        
        state_manager.finish_transfer(self._transfer_id, True, f"Guardado en {target_path} (demo)")
        client_signals.file_downloaded.emit(self._filename, data, nodes)
        
        self.emit_log("INFO", f"Descarga demo completada: {self._filename} -> {target_path}")
        self.emit_progress(total_blocks, total_blocks, "Completado (demo)")
        
        return {"success": True, "filename": self._filename, "path": str(target_path), "demo": True}
    
    def cancel(self) -> None:
        super().cancel()
        if self._transfer_id:
            state_manager.cancel_transfer(self._transfer_id)
    
    def _format_size(self, size: int) -> str:
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} TB"


class DemoDeleteWorker(BaseWorker):
    """Simula eliminación en modo demo."""
    
    def __init__(self, filename: str):
        super().__init__(f"Demo: eliminando {filename}...")
        self._filename = filename
    
    def do_work(self) -> Any:
        self.emit_log("INFO", f"Simulando eliminación: {self._filename}")
        self.emit_progress(0, 2, "Verificando...")
        time.sleep(0.2)
        
        if self.is_cancelled():
            return {"success": False, "cancelled": True}
        
        self.emit_progress(1, 2, "Eliminando...")
        time.sleep(0.2)
        
        if self._filename in client_wrapper._demo_store:
            del client_wrapper._demo_store[self._filename]
            state_manager.remove_file(self._filename)
            client_signals.file_deleted.emit(self._filename, True, "Eliminado (demo)")
            self.emit_log("INFO", f"Eliminado demo: {self._filename}")
        else:
            self.emit_log("WARNING", f"Archivo no existe en demo: {self._filename}")
            client_signals.file_deleted.emit(self._filename, False, "No existe")
            return {"success": False, "error": "No existe"}
        
        self.emit_progress(2, 2, "Completado")
        return {"success": True, "filename": self._filename, "demo": True}
    
    def cancel(self) -> None:
        super().cancel()