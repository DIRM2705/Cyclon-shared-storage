"""Modelo de datos para la tabla de archivos (QAbstractTableModel)."""
from __future__ import annotations
from typing import List, Dict, Any, Optional
from PySide6.QtCore import QAbstractTableModel, Qt, QModelIndex, Signal, Slot
from PySide6.QtGui import QIcon, QColor

from client.core.state_manager import state_manager, FileInfo
from client.config.settings import settings


class FileTableModel(QAbstractTableModel):
    """
    Modelo para la tabla de archivos.
    Columnas: Nombre, Tamaño, Bloques, Servidores, Estado, Fecha
    """
    
    # Roles personalizados
    FileRole = Qt.UserRole + 1      # FileInfo completo
    SizeRole = Qt.UserRole + 2      # Tamaño en bytes (int)
    BlocksRole = Qt.UserRole + 3    # Número de bloques (int)
    BusyRole = Qt.UserRole + 4      # En uso (bool)
    NodesRole = Qt.UserRole + 5     # Lista de nodos
    NameRole = Qt.UserRole + 6      # Nombre archivo (str)
    
    COLUMNS = [
        ("name", "Nombre", 250),
        ("size", "Tamaño", 100),
        ("blocks", "Bloques", 70),
        ("servers", "Servidores", 200),
        ("status", "Estado", 100),
        ("date", "Fecha", 120),
    ]
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._files: List[FileInfo] = []
        self._sort_column = 0
        self._sort_order = Qt.AscendingOrder
        self._filter_text = ""
        
        # Conectar a state_manager
        state_signals.files_changed.connect(self._on_files_changed)
        state_signals.demo_mode_changed.connect(self._on_demo_mode_changed)
        
        # Cargar archivos iniciales
        self._refresh_from_state()
    
    def _refresh_from_state(self) -> None:
        """Refresca desde el state manager."""
        files_dict = state_manager.files
        self._files = list(files_dict.values())
        self._apply_sort()
        self.layoutChanged.emit()
    
    @Slot()
    def _on_files_changed(self) -> None:
        """Señal de cambio de archivos."""
        self._refresh_from_state()
    
    @Slot(bool)
    def _on_demo_mode_changed(self, enabled: bool) -> None:
        """Cambio de modo demo."""
        self._refresh_from_state()
    
    def _apply_sort(self) -> None:
        """Aplica ordenamiento actual."""
        if not self._files:
            return
        
        col_key = self.COLUMNS[self._sort_column][0]
        reverse = self._sort_order == Qt.DescendingOrder
        
        def sort_key(f: FileInfo):
            if col_key == "name":
                return f.nombre_archivo.lower()
            elif col_key == "size":
                return f.size
            elif col_key == "blocks":
                return f.bloques
            elif col_key == "servers":
                return len(f.nodes)
            elif col_key == "status":
                return f.en_uso
            elif col_key == "date":
                return f.time
            return ""
        
        self._files.sort(key=sort_key, reverse=reverse)
    
    def _apply_filter(self) -> List[FileInfo]:
        """Aplica filtro de texto."""
        if not self._filter_text:
            return self._files
        text = self._filter_text.lower()
        return [f for f in self._files if text in f.nombre_archivo.lower()]
    
    # === QAbstractTableModel interface ===
    
    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        if parent.isValid():
            return 0
        return len(self._apply_filter())
    
    def columnCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return len(self.COLUMNS)
    
    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> Any:
        if not index.isValid():
            return None
        
        filtered_files = self._apply_filter()
        if index.row() >= len(filtered_files):
            return None
        
        file_info = filtered_files[index.row()]
        col_key = self.COLUMNS[index.column()][0]
        
        if role == Qt.DisplayRole:
            if col_key == "name":
                return file_info.nombre_archivo
            elif col_key == "size":
                return self._format_size(file_info.size)
            elif col_key == "blocks":
                return str(file_info.bloques)
            elif col_key == "servers":
                return ", ".join(n.get("srv_addr", "?") for n in file_info.nodes[:3]) + \
                       (f" +{len(file_info.nodes)-3} más" if len(file_info.nodes) > 3 else "")
            elif col_key == "status":
                return "En uso" if file_info.en_uso else "Disponible"
            elif col_key == "date":
                return file_info.time
            return ""
        
        elif role == Qt.ToolTipRole:
            if col_key == "servers":
                return "\n".join(f"{n.get('srv_addr', '?')}: bloques {n.get('min', 0)}-{n.get('max', 0)}" 
                                for n in file_info.nodes)
            elif col_key == "size":
                return f"{file_info.size:,} bytes ({'aprox' if file_info.approx_size else 'exacto'})"
            return file_info.nombre_archivo
        
        elif role == Qt.TextAlignmentRole:
            if col_key in ("size", "blocks"):
                return Qt.AlignRight | Qt.AlignVCenter
            elif col_key == "status":
                return Qt.AlignCenter
            return Qt.AlignLeft | Qt.AlignVCenter
        
        elif role == Qt.ForegroundRole:
            if col_key == "status" and file_info.en_uso:
                return QColor("#f39c12")  # Naranja para en uso
            elif col_key == "status" and not file_info.en_uso:
                return QColor("#27ae60")  # Verde para disponible
            return None
        
        elif role == Qt.FontRole:
            if col_key == "name":
                from PySide6.QtGui import QFont
                font = QFont()
                font.setBold(True)
                return font
            return None
        
        # Roles personalizados
        elif role == self.FileRole:
            return file_info
        elif role == self.SizeRole:
            return file_info.size
        elif role == self.BlocksRole:
            return file_info.bloques
        elif role == self.BusyRole:
            return file_info.en_uso
        elif role == self.NodesRole:
            return file_info.nodes
        elif role == self.NameRole:
            return file_info.nombre_archivo
        
        return None
    
    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole) -> Any:
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return self.COLUMNS[section][1]
        if orientation == Qt.Horizontal and role == Qt.ToolTipRole:
            return self.COLUMNS[section][1]
        return super().headerData(section, orientation, role)
    
    def sort(self, column: int, order: Qt.SortOrder = Qt.AscendingOrder) -> None:
        """Ordena por columna."""
        self.layoutAboutToBeChanged.emit()
        self._sort_column = column
        self._sort_order = order
        self._apply_sort()
        self.layoutChanged.emit()
    
    def set_filter(self, text: str) -> None:
        """Establece filtro de texto."""
        self.layoutAboutToBeChanged.emit()
        self._filter_text = text.strip().lower()
        self.layoutChanged.emit()
    
    def get_file_at_row(self, row: int) -> Optional[FileInfo]:
        """Obtiene FileInfo en fila visible (con filtro aplicado)."""
        filtered = self._apply_filter()
        if 0 <= row < len(filtered):
            return filtered[row]
        return None
    
    def get_file_by_name(self, name: str) -> Optional[FileInfo]:
        """Busca archivo por nombre exacto."""
        for f in self._files:
            if f.nombre_archivo == name:
                return f
        return None
    
    @staticmethod
    def _format_size(size: int) -> str:
        """Formatea tamaño en bytes a string legible."""
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} PB"


# Importar signals aquí para evitar import circular
from client.core.signals import state_signals