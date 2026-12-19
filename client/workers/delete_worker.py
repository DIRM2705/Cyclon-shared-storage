"""Worker para eliminación de archivos."""
from __future__ import annotations
from typing import Any
from concurrent.futures import Future

from client.workers.base_worker import BaseWorker
from client.core.client_wrapper import client_wrapper
from client.core.state_manager import state_manager
from client.core.signals import client_signals


class DeleteWorker(BaseWorker):
    """Worker para eliminar un archivo."""
    
    def __init__(self, filename: str):
        super().__init__(f"Eliminando {filename}...")
        self._filename = filename
        self._future: Future | None = None
    
    def do_work(self) -> Any:
        self.emit_log("INFO", f"Solicitando eliminación: {self._filename}")
        
        self._future = client_wrapper.delete_async(self._filename)
        success, lines = self._future.result()
        
        for line in lines:
            if line.startswith("[ERROR]") or line.startswith("[EXCEPTION]"):
                self.emit_log("ERROR", line)
            else:
                self.emit_log("INFO", line)
        
        if success:
            # Eliminar del estado local
            state_manager.remove_file(self._filename)
            client_signals.file_deleted.emit(self._filename, True, "Archivo eliminado")
            self.emit_log("INFO", f"Eliminado correctamente: {self._filename}")
            return {"success": True, "filename": self._filename}
        else:
            error_msg = lines[-1] if lines else "Error desconocido"
            client_signals.file_deleted.emit(self._filename, False, error_msg)
            self.emit_log("ERROR", f"Eliminación fallida: {error_msg}")
            return {"success": False, "filename": self._filename, "error": error_msg}
    
    def cancel(self) -> None:
        super().cancel()
        if self._future and not self._future.done():
            self._future.cancel()


class MultiDeleteWorker(BaseWorker):
    """Worker para eliminar múltiples archivos."""
    
    def __init__(self, filenames: list[str]):
        super().__init__(f"Eliminando {len(filenames)} archivo(s)...")
        self._filenames = filenames
    
    def do_work(self) -> Any:
        results = []
        
        for i, filename in enumerate(self._filenames):
            if self.is_cancelled():
                break
            
            self.emit_log("INFO", f"[{i+1}/{len(self._filenames)}] Eliminando {filename}")
            self.emit_progress(i, len(self._filenames), f"Eliminando {filename}...")
            
            future = client_wrapper.delete_async(filename)
            success, lines = future.result()
            
            for line in lines:
                if line.startswith("[ERROR]") or line.startswith("[EXCEPTION]"):
                    self.emit_log("ERROR", line)
                else:
                    self.emit_log("INFO", line)
            
            if success:
                state_manager.remove_file(filename)
            
            results.append({
                "filename": filename,
                "success": success
            })
            
            if not success:
                self.emit_log("WARNING", f"Falló eliminación de {filename}, continuando...")
        
        success_count = sum(1 for r in results if r["success"])
        self.emit_log("INFO", f"Completado: {success_count}/{len(self._filenames)} eliminados correctamente")
        self.emit_progress(len(self._filenames), len(self._filenames), "Completado")
        
        return {"results": results, "success_count": success_count}
    
    def cancel(self) -> None:
        super().cancel()