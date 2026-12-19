"""Worker para conexión y autenticación."""
from __future__ import annotations
from typing import Any
from concurrent.futures import Future

from client.workers.base_worker import BaseWorker
from client.core.client_wrapper import client_wrapper
from client.core.state_manager import state_manager
from client.core.signals import client_signals


class ConnectWorker(BaseWorker):
    """Worker para conectar al middleware y autenticar."""
    
    def __init__(self):
        super().__init__("Conectando al middleware...")
        self._future: Future | None = None
    
    def do_work(self) -> Any:
        self.emit_log("INFO", "Iniciando conexión...")
        
        # Ejecutar conexión asíncrona
        self._future = client_wrapper.connect_async()
        
        # Esperar resultado
        success, lines, _ = self._future.result()
        
        # Emitir logs
        for line in lines:
            if line.startswith("[ERROR]") or line.startswith("[EXCEPTION]"):
                self.emit_log("ERROR", line)
            else:
                self.emit_log("INFO", line)
        
        # Actualizar estado
        state_manager.set_connected(success, lines[-1] if lines else ("Conectado" if success else "Error de conexión"))
        
        # Emitir señal de cliente
        client_signals.connected.emit(success, lines[-1] if lines else "")
        
        if success:
            # Auto-listar archivos
            self.emit_log("INFO", "Obteniendo lista de archivos...")
            list_future = client_wrapper.list_files_async()
            list_success, list_lines, file_list = list_future.result()
            
            for line in list_lines:
                self.emit_log("INFO", line)
            
            if list_success and file_list:
                state_manager.update_files(file_list)
                self.emit_log("INFO", f"Se encontraron {len(file_list)} archivo(s)")
            elif not list_success:
                self.emit_log("WARNING", "No se pudo obtener lista de archivos")
        
        return {"success": success, "lines": lines}
    
    def cancel(self) -> None:
        super().cancel()
        if self._future and not self._future.done():
            self._future.cancel()


class RefreshWorker(BaseWorker):
    """Worker para refrescar lista de archivos."""
    
    def __init__(self):
        super().__init__("Refrescando lista...")
        self._future: Future | None = None
    
    def do_work(self) -> Any:
        self.emit_log("INFO", "Solicitando lista de archivos al middleware...")
        
        self._future = client_wrapper.list_files_async()
        success, lines, file_list = self._future.result()
        
        for line in lines:
            if line.startswith("[ERROR]") or line.startswith("[EXCEPTION]"):
                self.emit_log("ERROR", line)
            else:
                self.emit_log("INFO", line)
        
        if success and file_list:
            state_manager.update_files(file_list)
            self.emit_log("INFO", f"Lista actualizada: {len(file_list)} archivo(s)")
        else:
            self.emit_log("WARNING", "No se pudo actualizar la lista")
        
        return {"success": success, "count": len(file_list) if file_list else 0}
    
    def cancel(self) -> None:
        super().cancel()
        if self._future and not self._future.done():
            self._future.cancel()