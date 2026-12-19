"""Señales Qt personalizadas para comunicación cross-thread."""
from __future__ import annotations
from typing import Any
from PySide6.QtCore import QObject, Signal


class ClientSignals(QObject):
    """Señales emitidas por el ClientWrapper para operaciones asíncronas."""
    
    # Conexión y autenticación
    connected = Signal(bool, str)  # success, message
    disconnected = Signal(str)  # reason
    
    # Operaciones de archivos
    files_listed = Signal(list)  # lista de archivos
    file_uploaded = Signal(str, list, str)  # filename, nodes, message
    file_download_progress = Signal(str, int, int)  # filename, current_block, total_blocks
    file_downloaded = Signal(str, bytes, list)  # filename, data, nodes
    file_deleted = Signal(str, bool, str)  # filename, success, message
    
    # Progreso general
    progress = Signal(str, int, int)  # operation_id, current, total
    log_message = Signal(str, str)  # level, message
    
    # Errores
    error = Signal(str, str)  # operation, error_message


class StateSignals(QObject):
    """Señales para cambios en el estado de la aplicación."""
    
    files_changed = Signal()
    connection_changed = Signal(bool, str)  # connected, detail
    transfer_started = Signal(str, str)  # transfer_id, filename
    transfer_progress = Signal(str, int, int, str)  # transfer_id, current, total, status
    transfer_finished = Signal(str, bool, str)  # transfer_id, success, message
    transfer_removed = Signal(str)  # transfer_id
    demo_mode_changed = Signal(bool)


class TransferSignals(QObject):
    """Señales para una transferencia individual."""
    
    progress = Signal(int, int)  # current, total
    status = Signal(str)  # status message
    finished = Signal(bool, str, object)  # success, message, result_data
    error = Signal(str)


# Instancias globales para uso fácil (patrón singleton simple)
client_signals = ClientSignals()
state_signals = StateSignals()