"""Worker para bajada de archivos."""
from __future__ import annotations
from pathlib import Path
from typing import Any
from concurrent.futures import Future
import time

from client.workers.base_worker import BaseWorker
from client.core.client_wrapper import client_wrapper
from client.core.state_manager import state_manager, TransferInfo
from client.core.signals import state_signals, client_signals


class DownloadWorker(BaseWorker):
    """Worker para descargar un archivo."""
    
    def __init__(self, filename: str, target_dir: str):
        super().__init__(f"Descargando {filename}...")
        self._filename = filename
        self._target_dir = target_dir
        self._future: Future | None = None
        self._transfer_id: str | None = None
        self._start_time: float = 0
        self._save_path: Path | None = None
    
    def do_work(self) -> Any:
        self._start_time = time.time()
        
        # Crear transferencia (tamaño desconocido hasta que empiece)
        self._transfer_id = f"dl_{self._worker_id}_{self._filename}"
        transfer = TransferInfo(
            transfer_id=self._transfer_id,
            filename=self._filename,
            type="download",
            total_blocks=1,  # Se actualizará
            status="Conectando...",
            speed="",
            eta=""
        )
        state_manager.add_transfer(transfer)
        state_signals.transfer_started.emit(self._transfer_id, self._filename)
        
        self.emit_log("INFO", f"Iniciando descarga: {self._filename}")
        self.emit_progress(0, 1, "Iniciando...")
        
        # Ejecutar descarga
        self._future = client_wrapper.download_async(self._filename, self._target_dir)
        success, lines, data = self._future.result()
        
        # Procesar logs
        for line in lines:
            if line.startswith("[ERROR]") or line.startswith("[EXCEPTION]"):
                self.emit_log("ERROR", line)
            else:
                self.emit_log("INFO", line)
        
        elapsed = time.time() - self._start_time
        
        if success and data is not None:
            # Guardar archivo
            target_path = Path(self._target_dir) / self._filename
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_bytes(data)
            self._save_path = target_path
            
            file_size = len(data)
            speed_str = self._format_speed(file_size, elapsed)
            
            # Actualizar estado del archivo en la lista
            # Obtener nodos del último download si están disponibles
            nodes = []  # Se obtendría del sink en client_wrapper
            
            state_manager.add_or_update_file(
                name=self._filename,
                size=file_size,
                nodes=nodes,
                blocks=max(1, (file_size + 1024*1024 - 1) // (1024*1024)),
                busy=False,
                time_str=time.strftime("%d/%m %H:%M")
            )
            
            state_manager.finish_transfer(
                self._transfer_id, True,
                f"Guardado en {target_path} ({elapsed:.1f}s, {speed_str})"
            )
            
            client_signals.file_downloaded.emit(self._filename, data, nodes)
            self.emit_log("INFO", f"Descarga completada: {self._filename} -> {target_path}")
            self.emit_progress(1, 1, "Completado")
            
            return {"success": True, "filename": self._filename, "path": str(target_path), "size": file_size}
        else:
            error_msg = lines[-1] if lines else "Error desconocido"
            state_manager.finish_transfer(self._transfer_id, False, error_msg)
            self.emit_log("ERROR", f"Descarga fallida: {error_msg}")
            self.emit_progress(0, 1, f"Error: {error_msg}")
            
            return {"success": False, "filename": self._filename, "error": error_msg}
    
    def cancel(self) -> None:
        super().cancel()
        if self._future and not self._future.done():
            self._future.cancel()
        if self._transfer_id:
            state_manager.cancel_transfer(self._transfer_id)
    
    def _format_speed(self, size: int, elapsed: float) -> str:
        if elapsed <= 0:
            return "N/A"
        speed = size / elapsed
        for unit in ['B/s', 'KB/s', 'MB/s', 'GB/s']:
            if speed < 1024.0:
                return f"{speed:.1f} {unit}"
            speed /= 1024.0
        return f"{speed:.1f} TB/s"


class MultiDownloadWorker(BaseWorker):
    """Worker para descargar múltiples archivos."""
    
    def __init__(self, filenames: list[str], target_dir: str):
        super().__init__(f"Descargando {len(filenames)} archivo(s)...")
        self._filenames = filenames
        self._target_dir = target_dir
    
    def do_work(self) -> Any:
        results = []
        
        for i, filename in enumerate(self._filenames):
            if self.is_cancelled():
                break
            
            self.emit_log("INFO", f"[{i+1}/{len(self._filenames)}] {filename}")
            self.emit_progress(i, len(self._filenames), f"Descargando {filename}...")
            
            future = client_wrapper.download_async(filename, self._target_dir)
            success, lines, data = future.result()
            
            for line in lines:
                if line.startswith("[ERROR]") or line.startswith("[EXCEPTION]"):
                    self.emit_log("ERROR", line)
                else:
                    self.emit_log("INFO", line)
            
            saved_path = None
            if success and data:
                target_path = Path(self._target_dir) / filename
                target_path.parent.mkdir(parents=True, exist_ok=True)
                target_path.write_bytes(data)
                saved_path = str(target_path)
            
            results.append({
                "filename": filename,
                "success": success,
                "path": saved_path
            })
            
            if not success:
                self.emit_log("WARNING", f"Falló descarga de {filename}, continuando...")
        
        success_count = sum(1 for r in results if r["success"])
        self.emit_log("INFO", f"Completado: {success_count}/{len(self._filenames)} descargados correctamente")
        self.emit_progress(len(self._filenames), len(self._filenames), "Completado")
        
        return {"results": results, "success_count": success_count}
    
    def cancel(self) -> None:
        super().cancel()