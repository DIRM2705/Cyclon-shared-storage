"""Modelo para la cola de transferencias."""
from __future__ import annotations
from typing import List, Optional
from PySide6.QtCore import QAbstractTableModel, Qt, QModelIndex, Signal, Slot
from PySide6.QtGui import QColor

from client.core.state_manager import state_manager, TransferInfo
from client.core.signals import state_signals


class TransferTableModel(QAbstractTableModel):
    """
    Modelo para la tabla de transferencias.
    Columnas: Archivo, Tipo, Progreso, Velocidad, Estado, Acciones
    """
    
    # Roles personalizados
    TransferRole = Qt.UserRole + 1    # TransferInfo completo
    ProgressRole = Qt.UserRole + 2    # Progreso 0-100 (int)
    TypeRole = Qt.UserRole + 3        # "upload" o "download"
    CancelableRole = Qt.UserRole + 4  # Se puede cancelar (bool)
    
    COLUMNS = [
        ("filename", "Archivo", 200),
        ("type", "Tipo", 70),
        ("progress", "Progreso", 150),
        ("speed", "Velocidad", 100),
        ("status", "Estado", 200),
        ("actions", "Acciones", 80),
    ]
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._transfers: List[TransferInfo] = []
        
        # Conectar señales
        state_signals.transfer_started.connect(self._on_transfer_started)
        state_signals.transfer_progress.connect(self._on_transfer_progress)
        state_signals.transfer_finished.connect(self._on_transfer_finished)
        state_signals.transfer_removed.connect(self._on_transfer_removed)
    
    @Slot(str, str)
    def _on_transfer_started(self, transfer_id: str, filename: str) -> None:
        transfer = state_manager.transfers.get(transfer_id)
        if transfer:
            self.beginInsertRows(QModelIndex(), len(self._transfers), len(self._transfers))
            self._transfers.append(transfer)
            self.endInsertRows()
    
    @Slot(str, int, int, str)
    def _on_transfer_progress(self, transfer_id: str, current: int, total: int, status: str) -> None:
        for row, t in enumerate(self._transfers):
            if t.transfer_id == transfer_id:
                idx_progress = self.index(row, 2)
                idx_status = self.index(row, 4)
                self.dataChanged.emit(idx_progress, idx_status)
                break
    
    @Slot(str, bool, str)
    def _on_transfer_finished(self, transfer_id: str, success: bool, message: str) -> None:
        for row, t in enumerate(self._transfers):
            if t.transfer_id == transfer_id:
                idx_status = self.index(row, 4)
                self.dataChanged.emit(idx_status, idx_status)
                break
    
    @Slot(str)
    def _on_transfer_removed(self, transfer_id: str) -> None:
        for row, t in enumerate(self._transfers):
            if t.transfer_id == transfer_id:
                self.beginRemoveRows(QModelIndex(), row, row)
                del self._transfers[row]
                self.endRemoveRows()
                break
    
    # === QAbstractTableModel interface ===
    
    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._transfers)
    
    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return len(self.COLUMNS)
    
    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid() or index.row() >= len(self._transfers):
            return None
        
        transfer = self._transfers[index.row()]
        col_key = self.COLUMNS[index.column()][0]
        
        if role == Qt.DisplayRole:
            if col_key == "filename":
                return transfer.filename
            elif col_key == "type":
                return "↑ Subida" if transfer.type == "upload" else "↓ Bajada"
            elif col_key == "progress":
                return f"{transfer.progress_percent()}%"
            elif col_key == "speed":
                return transfer.speed or ""
            elif col_key == "status":
                return transfer.status
            elif col_key == "actions":
                return "✕" if not transfer.cancel_requested and transfer.status not in ("Completado", "Error", "Cancelado") else ""
            return ""
        
        elif role == Qt.ToolTipRole:
            if col_key == "progress":
                return f"{transfer.completed_blocks}/{transfer.total_blocks} bloques"
            elif col_key == "status":
                return transfer.status
            return transfer.filename
        
        elif role == Qt.TextAlignmentRole:
            if col_key in ("progress", "type", "actions"):
                return Qt.AlignCenter
            elif col_key == "speed":
                return Qt.AlignRight | Qt.AlignVCenter
            return Qt.AlignLeft | Qt.AlignVCenter
        
        elif role == Qt.ForegroundRole:
            if col_key == "status":
                if "Error" in transfer.status:
                    return QColor("#e74c3c")  # Rojo
                elif transfer.status == "Completado":
                    return QColor("#27ae60")  # Verde
                elif "Cancelado" in transfer.status:
                    return QColor("#95a5a6")  # Gris
                elif transfer.status == "Iniciando...":
                    return QColor("#3498db")  # Azul
            return None
        
        # Roles personalizados
        elif role == self.TransferRole:
            return transfer
        elif role == self.ProgressRole:
            return transfer.progress_percent()
        elif role == self.TypeRole:
            return transfer.type
        elif role == self.CancelableRole:
                return (not transfer.cancel_requested and 
                        transfer.status not in ("Completado", "Error", "Cancelado"))
        
        return None
    
    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole) -> Any:
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.COLUMNS[section][1]
        return super().headerData(section, orientation, role)
    
    def get_transfer_at_row(self, row: int) -> Optional[TransferInfo]:
        if 0 <= row < len(self._transfers):
            return self._transfers[row]
        return None
    
    def clear_completed(self) -> int:
        """Elimina transferencias completadas/error/canceladas."""
        to_remove = [
            i for i, t in enumerate(self._transfers)
            if t.status in ("Completado", "Error", "Cancelado")
        ]
        if not to_remove:
            return 0
        
        # Eliminar en orden inverso para no afectar índices
        for i in reversed(to_remove):
            tid = self._transfers[i].transfer_id
            self.beginRemoveRows(QModelIndex(), i, i)
            del self._transfers[i]
            self.endRemoveRows()
            state_signals.transfer_removed.emit(tid)
        
        return len(to_remove)