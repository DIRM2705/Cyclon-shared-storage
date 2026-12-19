"""Wrapper thread-safe alrededor de ``client.core.client`` para uso en Qt."""
from __future__ import annotations
import sys
import io
import contextlib
import threading
from pathlib import Path
from typing import Optional, List, Dict, Any, Callable
from concurrent.futures import ThreadPoolExecutor, Future

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

from client.core.signals import client_signals
from client.config.settings import settings


class ClientWrapper(QObject):
    """
    Wrapper thread-safe para ``client.core.client``.

    Expone métodos asíncronos que ejecutan las operaciones del módulo cliente
    en un ThreadPool separado, emitiendo señales Qt al completar.
    """
    
    def __init__(self, parent: Optional[QObject] = None):
        super().__init__(parent)
        self._client_module = None
        self._demo_mode = settings.get_demo_mode()
        self._lock = threading.RLock()
        self._executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="client_wrapper")
        self._demo_store: Dict[str, bytes] = {}
        self._demo_nodes = [
            "172.31.2.11:22",
            "172.31.2.12:22", 
            "172.31.2.13:22"
        ]
    
    def _get_client(self):
        """Importa perezosamente el módulo cliente del paquete."""
        with self._lock:
            if self._client_module is None:
                from client.core import client as client_module
                self._client_module = client_module
            return self._client_module
    
    def set_demo_mode(self, enabled: bool) -> None:
        """Activa/desactiva modo demo."""
        self._demo_mode = enabled
        settings.set_demo_mode(enabled)
    
    def is_demo_mode(self) -> bool:
        return self._demo_mode
    
    def _run_in_thread(self, func: Callable, *args, **kwargs) -> Future:
        """Ejecuta una función en el thread pool del wrapper."""
        return self._executor.submit(func, *args, **kwargs)
    
    def _capture_output(self, func: Callable, *args, **kwargs) -> tuple[bool, List[str], Any]:
        """
        Ejecuta una función capturando stdout/stderr.
        Returns: (success, log_lines, result)
        """
        stdout_capture = io.StringIO()
        stderr_capture = io.StringIO()
        result = None
        error = None
        
        try:
            with contextlib.redirect_stdout(stdout_capture), \
                 contextlib.redirect_stderr(stderr_capture):
                result = func(*args, **kwargs)
            success = True
        except Exception as e:
            success = False
            error = e
        finally:
            stdout_log = stdout_capture.getvalue()
            stderr_log = stderr_capture.getvalue()
        
        # Procesar logs como hace grafica2.py
        lines = []
        for line in stdout_log.splitlines():
            line = line.strip()
            if line and not line.startswith(("<paramiko", "[<_io")) and not line.isdigit():
                lines.append(line)
        
        for line in stderr_log.splitlines():
            line = line.strip()
            if line:
                lines.append(f"[ERROR] {line}")
        
        if error:
            lines.append(f"[EXCEPTION] {type(error).__name__}: {error}")
        
        return success, lines, result
    
    # === OPERACIONES PÚBLICAS (asíncronas via workers) ===
    
    def connect_async(self) -> Future:
        """Inicia conexión y autenticación en background."""
        def _connect():
            client = self._get_client()
            
            if self._demo_mode:
                client_signals.log_message.emit("INFO", "Modo demo: simulando conexión...")
                return True, ["Modo demo activo"], None
            
            success, lines, _ = self._capture_output(lambda: (client.update_host(), client.authenticate()))
            
            if success:
                # Verificar que realmente conectó
                if client.fs_stub is not None and client.auth_stub is not None:
                    return True, lines + ["Middleware localizado vía DNS"], None
                else:
                    return False, lines + ["No se pudo inicializar stubs gRPC"], None
            else:
                return False, lines, None
        
        return self._run_in_thread(_connect)
    
    def list_files_async(self) -> Future:
        """Lista archivos en background."""
        def _list():
            client = self._get_client()
            
            if self._demo_mode:
                # En modo demo, devolver archivos del demo_store
                files = []
                for name, data in self._demo_store.items():
                    nodes = self._calculate_demo_nodes(len(data))
                    files.append({
                        "nombre_archivo": name,
                        "bloques": (len(data) + 1024*1024 - 1) // (1024*1024),
                        "en_uso": False,
                        "nodes": nodes
                    })
                return True, ["Lista de archivos (demo)"], files
            
            success, lines, files = self._capture_output(client.list_files)

            if success:
                file_list = []
                for f in files or []:
                    file_list.append({
                        "nombre_archivo": f.nombre_archivo,
                        "bloques": f.bloques,
                        "en_uso": f.en_uso,
                        "nodes": []  # No viene en list_files
                    })
                return True, lines, file_list
            else:
                return False, lines, []
        
        return self._run_in_thread(_list)
    
    def upload_async(self, file_path: Path, dest: str = "upload") -> Future:
        """Sube un archivo en background."""
        def _upload():
            client = self._get_client()
            
            if self._demo_mode:
                import time
                import math
                data = file_path.read_bytes()
                self._demo_store[file_path.name] = data
                time.sleep(1.2)  # Simular latencia
                
                # Calcular nodos demo
                nodes = self._calculate_demo_nodes(len(data))
                return True, [f"{file_path.name} repartido en {len(nodes)} servidores (demo)"], nodes
            
            success, lines, result, sink = self._capture_output_with_spy(
                client.upload, file_path, dest
            )

            # Verificar si realmente completó
            upload_ok = (
                success
                and result is not False
                and (result is True or any("Carga completada" in l for l in lines))
            )
            
            nodes = []
            if sink and "subir_archivo" in sink:
                resp = sink["subir_archivo"]
                if resp and hasattr(resp, 'nodes'):
                    nodes = [{"srv_addr": n.srv_addr, "min": n.min, "max": n.max} for n in resp.nodes]
            
            return upload_ok, lines, nodes
        
        return self._run_in_thread(_upload)
    
    def download_async(self, filename: str, target_dir: str) -> Future:
        """Descarga un archivo en background."""
        def _download():
            client = self._get_client()
            
            if self._demo_mode:
                import time
                time.sleep(0.8)
                data = self._demo_store.get(filename)
                if data is None:
                    return False, [f"Archivo {filename} no encontrado (demo)"], None
                return True, [f"Descargado {filename} (demo)"], data
            
            from pathlib import Path as PPath
            import tempfile
            
            dest_path = PPath(target_dir) / filename
            dest_path.parent.mkdir(parents=True, exist_ok=True)
            
            success, lines, result, sink = self._capture_output_with_spy(
                client.download, PPath("upload") / filename, str(target_dir)
            )

            download_ok = success and result is not False and dest_path.exists()
            data = None
            nodes = []
            
            if download_ok:
                data = dest_path.read_bytes()
                dest_path.unlink(missing_ok=True)
                
                if sink and "descargar_archivo" in sink:
                    resp = sink["descargar_archivo"]
                    if resp and hasattr(resp, 'chunks'):
                        nodes = [{"srv_addr": c.srv_addr, "min": c.min, "max": c.max} for c in resp.chunks]
            elif not success:
                # Intentar sincronizar estado
                try:
                    client.list_files()
                except Exception:
                    pass
            
            return download_ok, lines, data
        
        return self._run_in_thread(_download)
    
    def delete_async(self, filename: str) -> Future:
        """Elimina un archivo en background."""
        def _delete():
            client = self._get_client()
            
            if self._demo_mode:
                import time
                time.sleep(0.3)
                if filename in self._demo_store:
                    del self._demo_store[filename]
                    return True, [f"Eliminado {filename} (demo)"]
                else:
                    return False, [f"Archivo {filename} no existe (demo)"]
            
            from pathlib import Path as PPath
            success, lines, result = self._capture_output(
                client.delete, PPath("upload") / filename
            )

            delete_ok = success and (
                result is True or any("Archivo eliminado" in l for l in lines)
            )
            
            if not delete_ok:
                # Sincronizar
                try:
                    client.list_files()
                except Exception:
                    pass
            
            return delete_ok, lines
        
        return self._run_in_thread(_delete)
    
    def _capture_output_with_spy(
        self, func: Callable, *args, **kwargs
    ) -> tuple[bool, List[str], Any, Dict]:
        """Ejecuta función con spy en el stub gRPC para capturar respuestas."""
        import io
        import contextlib
        
        # Spy simple para capturar respuestas gRPC
        sink = {}
        
        class Spy:
            def __init__(self, stub):
                self._stub = stub
            def __getattr__(self, name):
                f = getattr(self._stub, name)
                def wrapper(*a, **k):
                    result = f(*a, **k)
                    sink[name] = result
                    return result
                return wrapper
        
        client = self._get_client()
        real_stub = client.fs_stub
        client.fs_stub = Spy(real_stub)
        
        try:
            stdout_capture = io.StringIO()
            stderr_capture = io.StringIO()
            result = None
            error = None
            
            try:
                with contextlib.redirect_stdout(stdout_capture), \
                     contextlib.redirect_stderr(stderr_capture):
                    result = func(*args, **kwargs)
                success = True
            except Exception as e:
                success = False
                error = e
            finally:
                client.fs_stub = real_stub
            
            stdout_log = stdout_capture.getvalue()
            stderr_log = stderr_capture.getvalue()
            
            lines = []
            for line in stdout_log.splitlines():
                line = line.strip()
                if line and not line.startswith(("<paramiko", "[<_io")) and not line.isdigit():
                    lines.append(line)
            
            for line in stderr_log.splitlines():
                line = line.strip()
                if line:
                    lines.append(f"[ERROR] {line}")
            
            if error:
                lines.append(f"[EXCEPTION] {type(error).__name__}: {error}")

            return success, lines, result, sink
        except Exception as e:
            client.fs_stub = real_stub
            return False, [f"Error en spy: {e}"], None, {}
    
    def _calculate_demo_nodes(self, size: int) -> List[Dict]:
        """Calcula distribución de bloques en nodos demo."""
        import math
        MB = 1024 * 1024
        nb = max(1, math.ceil(size / MB))
        k = min(3, nb)
        out = []
        a = 0
        for i in range(k):
            n = nb // k + (1 if i < nb % k else 0)
            out.append({"srv_addr": self._demo_nodes[i], "min": a, "max": a + n - 1})
            a += n
        return out
    
    def shutdown(self) -> None:
        """Cierra el executor."""
        self._executor.shutdown(wait=True)


# Instancia global
client_wrapper = ClientWrapper()