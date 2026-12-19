"""Worker para subida de archivos."""
from __future__ import annotations
from pathlib import Path
from typing import Any
from concurrent.futures import Future
import time

from client.workers.base_worker import BaseWorker
from client.core.client_wrapper import client_wrapper
from client.core.state_manager import state_manager, TransferInfo
from client.core.signals import state_signals, client_signals


class UploadWorker(BaseWorker):
    """Worker para subir un archivo."""
    
    def __init__(self, file_path: Path, dest: str = "upload"):
        super().__init__(f"Subiendo {file_path.name}...")
        self._file_path = file_path
        self._dest = dest
        self._future: Future | None = None
        self._transfer_id: str | None = None
        self._start_time: float = 0
    
    def do_work(self) -> Any:
        self._start_time = time.time()
        
        # Crear transferencia
        file_size = self._file_path.stat().st_size
        total_blocks = max(1, (file_size + 1024*1024 - 1) // (1024*1024))
        
        self._transfer_id = f"up_{self._worker_id}_{self._file_path.name}"
        transfer = TransferInfo(
            transfer_id=self._transfer_id,
            filename=self._file_path.name,
            type="upload",
            total_blocks=total_blocks,
            status="Conectando...",
            speed="",
            eta=""
        )
        state_manager.add_transfer(transfer)
        state_signals.transfer_started.emit(self._transfer_id, self._file_path.name)
        
        self.emit_log("INFO", f"Iniciando subida: {self._file_path.name} ({self._format_size(file_size)})")
        self.emit_progress(0, total_blocks, "Iniciando...")
        
        # Ejecutar subida
        self._future = client_wrapper.upload_async(self._file_path, self._dest)
        success, lines, nodes = self._future.result()
        
        # Procesar logs y progreso
        for line in lines:
            if line.startswith("[ERROR]") or line.startswith("[EXCEPTION]"):
                self.emit_log("ERROR", line)
            else:
                self.emit_log("INFO", line)
                # Intentar extraer progreso de logs
                if "bloque" in line.lower() or "block" in line.lower():
                    # Los logs del cliente muestran bloques subidos
                    pass
        
        elapsed = time.time() - self._start_time
        
        if success:
            # Calcular velocidad
            speed_str = self._format_speed(file_size, elapsed)
            
            # Actualizar estado del archivo
            state_manager.add_or_update_file(
                name=self._file_path.name,
                size=file_size,
                nodes=nodes or [],
                blocks=total_blocks,
                busy=False,
                time_str=time.strftime("%d/%m %H:%M")
            )
            
            state_manager.finish_transfer(
                self._transfer_id, True, 
                f"Subido en {elapsed:.1f}s ({speed_str})"
            )
            
            client_signals.file_uploaded.emit(self._file_path.name, nodes or [], "Completado")
            self.emit_log("INFO", f"Subida completada: {self._file_path.name}")
            self.emit_progress(total_blocks, total_blocks, "Completado")
            
            return {"success": True, "filename": self._file_path.name, "nodes": nodes}
        else:
            error_msg = lines[-1] if lines else "Error desconocido"
            state_manager.finish_transfer(self._transfer_id, False, error_msg)
            client_signals.file_uploaded.emit(self._file_path.name, [], error_msg)
            self.emit_log("ERROR", f"Subida fallida: {error_msg}")
            self.emit_progress(0, total_blocks, f"Error: {error_msg}")
            
            return {"success": False, "filename": self._file_path.name, "error": error_msg}
    
    def cancel(self) -> None:
        super().cancel()
        if self._future and not self._future.done():
            self._future.cancel()
        if self._transfer_id:
            state_manager.cancel_transfer(self._transfer_id)
    
    def _format_size(self, size: int) -> str:
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} TB"
    
    def _format_speed(self, size: int, elapsed: float) -> str:
        if elapsed <= 0:
            return "N/A"
        speed = size / elapsed
        for unit in ['B/s', 'KB/s', 'MB/s', 'GB/s']:
            if speed < 1024.0:
                return f"{speed:.1f} {unit}"
            speed /= 1024.0
        return f"{speed:.1f} TB/s"


class MultiUploadWorker(BaseWorker):
    """Worker para subir múltiples archivos secuencialmente."""
    
    def __init__(self, file_paths: list[Path], dest: str = "upload"):
        super().__init__(f"Subiendo {len(file_paths)} archivo(s)...")
        self._file_paths = file_paths
        self._dest = dest
        self._current_index = 0
    
    def do_work(self) -> Any:
        results = []
        
        for i, file_path in enumerate(self._file_paths):
            if self.is_cancelled():
                break
            
            self.emit_log("INFO", f"[{i+1}/{len(self._file_paths)}] {file_path.name}")
            self.emit_progress(i, len(self._file_paths), f"Subiendo {file_path.name}...")
            
            # Subir archivo individual
            worker = UploadWorker(file_path, self._dest)
            worker.signals.finished.connect(self._on_single_finished)
            
            # Ejecutar síncronamente en este worker
            future = client_wrapper.upload_async(file_path, self._dest)
            success, lines, nodes = future.result()
            
            for line in lines:
                if line.startswith("[ERROR]") or line.startswith("[EXCEPTION]"):
                    self.emit_log("ERROR", line)
                else:
                    self.emit_log("INFO", line)
            
            results.append({
                "filename": file_path.name,
                "success": success,
                "nodes": nodes
            })
            
            if not success:
                self.emit_log("WARNING", f"Falló subida de {file_path.name}, continuando...")
        
        success_count = sum(1 for r in results if r["success"])
        self.emit_log("INFO", f"Completado: {success_count}/{len(self._file_paths)} subidos correctamente")
        self.emit_progress(len(self._file_paths), len(self._file_paths), "Completado")
        
        return {"results": results, "success_count": success_count}
    
    def _on_single_finished(self, worker_id: str, success: bool, message: str, result: Any) -> None:
        pass  # No necesario, manejamos síncronamente
    
    def cancel(self) -> None:
        super().cancel()