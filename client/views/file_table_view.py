"""Vista de tabla de archivos con delegados personalizados."""
from __future__ import annotations
from PySide6.QtWidgets import (
    QTableView, QStyledItemDelegate, QStyleOptionProgressBar,
    QStyle, QWidget, QHBoxLayout, QPushButton, QMenu, QAbstractItemView,
    QApplication
)
from PySide6.QtCore import Qt, QModelIndex, QRect, Signal, Slot, QSize
from PySide6.QtGui import QPainter, QColor, QFont, QIcon, QPixmap, QAction

from client.models.file_model import FileTableModel
from client.core.state_manager import state_manager


class ProgressBarDelegate(QStyledItemDelegate):
    """Delegado para mostrar barra de progreso en celdas."""
    
    def __init__(self, parent=None):
        super().__init__(parent)
    
    def paint(self, painter: QPainter, option: QStyleOptionProgressBar, index: QModelIndex) -> None:
        progress = index.data(FileTableModel.ProgressRole)
        if progress is None:
            super().paint(painter, option, index)
            return
        
        # Dibujar barra de progreso
        opt = QStyleOptionProgressBar()
        opt.rect = option.rect
        opt.minimum = 0
        opt.maximum = 100
        opt.progress = progress
        opt.text = f"{progress}%"
        opt.textVisible = True
        opt.textAlignment = Qt.AlignCenter
        
        QApplication.style().drawControl(QStyle.CE_ProgressBar, opt, painter)


class ActionButtonDelegate(QStyledItemDelegate):
    """Delegado para botones de acción (Descargar, Eliminar)."""
    
    download_clicked = Signal(str)  # filename
    delete_clicked = Signal(str)    # filename
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._buttons = {}  # Cache de botones por índice
    
    def paint(self, painter: QPainter, option, index: QModelIndex) -> None:
        # Dibujar botones como texto con iconos
        painter.save()
        
        rect = option.rect
        filename = index.data(FileTableModel.NameRole) or ""
        busy = index.data(FileTableModel.BusyRole) or False
        
        # Fondo
        if option.state & QStyle.State_Selected:
            painter.fillRect(rect, option.palette.highlight())
        else:
            painter.fillRect(rect, option.palette.base())
        
        # Texto de acciones
        painter.setPen(QColor("#3498db") if not busy else QColor("#95a5a6"))
        font = painter.font()
        font.setPointSize(9)
        painter.setFont(font)
        
        text = "⬇  ✕" if not busy else "—"
        painter.drawText(rect.adjusted(8, 0, -8, 0), Qt.AlignCenter, text)
        
        painter.restore()
    
    def editorEvent(self, event, model, option, index):
        if event.type() == event.Type.MouseButtonRelease:
            rect = option.rect
            filename = index.data(FileTableModel.NameRole) or ""
            busy = index.data(FileTableModel.BusyRole) or False
            
            if not busy and filename:
                # Determinar qué botón se clickeó (izquierda = descargar, derecha = eliminar)
                click_x = event.position().x() if hasattr(event, 'position') else event.x()
                mid = rect.left() + rect.width() / 2
                
                if click_x < mid:
                    self.download_clicked.emit(filename)
                else:
                    self.delete_clicked.emit(filename)
                return True
        return False
    
    def sizeHint(self, option, index):
        return QSize(80, 24)


class FileTableView(QTableView):
    """Vista principal de la tabla de archivos."""
    
    # Señales para acciones de usuario
    download_requested = Signal(str)  # filename
    delete_requested = Signal(str)    # filename
    upload_requested = Signal()       # Sin args, abre diálogo
    refresh_requested = Signal()      # Sin args
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._model = FileTableModel(self)
        self.setModel(self._model)
        
        self._setup_view()
        self._setup_delegates()
        self._setup_context_menu()
    
    def _setup_view(self) -> None:
        # Configuración básica
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setAlternatingRowColors(True)
        self.setSortingEnabled(True)
        self.setShowGrid(False)
        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(28)
        
        # Headers
        self.horizontalHeader().setStretchLastSection(False)
        self.horizontalHeader().setSectionsMovable(True)
        self.horizontalHeader().setContextMenuPolicy(Qt.CustomContextMenu)
        self.horizontalHeader().customContextMenuRequested.connect(self._show_header_menu)
        
        # Anchos de columna iniciales
        for i, (_, _, width) in enumerate(FileTableModel.COLUMNS):
            self.setColumnWidth(i, width)
        
        # Permitir drag & drop
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.DragDrop)
    
    def _setup_delegates(self) -> None:
        # Delegado para botones de acción (última columna)
        self._action_delegate = ActionButtonDelegate(self)
        self._action_delegate.download_clicked.connect(self.download_requested.emit)
        self._action_delegate.delete_clicked.connect(self.delete_requested.emit)
        self.setItemDelegateForColumn(len(FileTableModel.COLUMNS) - 1, self._action_delegate)
    
    def _setup_context_menu(self) -> None:
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
    
    def _show_context_menu(self, pos) -> None:
        index = self.indexAt(pos)
        if not index.isValid():
            return
        
        filename = index.data(FileTableModel.NameRole)
        busy = index.data(FileTableModel.BusyRole) or False
        
        menu = QMenu(self)
        
        # Descargar
        download_action = QAction("⬇ Descargar", self)
        download_action.setEnabled(not busy and filename is not None)
        download_action.triggered.connect(lambda: self.download_requested.emit(filename))
        menu.addAction(download_action)
        
        # Eliminar
        delete_action = QAction("🗑 Eliminar", self)
        delete_action.setEnabled(not busy and filename is not None)
        delete_action.triggered.connect(lambda: self.delete_requested.emit(filename))
        menu.addAction(delete_action)
        
        menu.addSeparator()
        
        # Propiedades
        props_action = QAction("ℹ Propiedades", self)
        props_action.setEnabled(filename is not None)
        props_action.triggered.connect(lambda: self._show_properties(filename))
        menu.addAction(props_action)
        
        menu.exec(self.mapToGlobal(pos))
    
    def _show_header_menu(self, pos) -> None:
        """Menú contextual en header para mostrar/ocultar columnas."""
        menu = QMenu(self)
        
        for i, (key, name, _) in enumerate(FileTableModel.COLUMNS):
            action = QAction(name, self)
            action.setCheckable(True)
            action.setChecked(not self.isColumnHidden(i))
            action.toggled.connect(lambda checked, col=i: self.setColumnHidden(col, not checked))
            menu.addAction(action)
        
        menu.exec(self.horizontalHeader().mapToGlobal(pos))
    
    def _show_properties(self, filename: str) -> None:
        """Muestra diálogo de propiedades del archivo."""
        file_info = self._model.get_file_by_name(filename)
        if not file_info:
            return
        
        from PySide6.QtWidgets import QDialog, QVBoxLayout, QFormLayout, QLabel, QDialogButtonBox
        
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Propiedades: {filename}")
        dialog.setModal(True)
        
        layout = QVBoxLayout(dialog)
        
        form = QFormLayout()
        form.addRow("Nombre:", QLabel(file_info.nombre_archivo))
        form.addRow("Tamaño:", QLabel(f"{file_info.size:,} bytes"))
        form.addRow("Bloques:", QLabel(str(file_info.bloques)))
        form.addRow("Estado:", QLabel("En uso" if file_info.en_uso else "Disponible"))
        form.addRow("Fecha:", QLabel(file_info.time))
        
        if file_info.nodes:
            nodes_text = "\n".join(f"{n.get('srv_addr', '?')}: bloques {n.get('min', 0)}-{n.get('max', 0)}" 
                                  for n in file_info.nodes)
            form.addRow("Servidores:", QLabel(nodes_text))
        
        layout.addLayout(form)
        
        buttons = QDialogButtonBox(QDialogButtonBox.Ok)
        buttons.accepted.connect(dialog.accept)
        layout.addWidget(buttons)
        
        dialog.exec()
    
    # === Métodos públicos ===
    
    def set_filter(self, text: str) -> None:
        """Establece filtro de texto."""
        self._model.set_filter(text)
    
    def get_selected_files(self) -> list[str]:
        """Retorna nombres de archivos seleccionados."""
        rows = set(idx.row() for idx in self.selectedIndexes())
        files = []
        for row in rows:
            file_info = self._model.get_file_at_row(row)
            if file_info:
                files.append(file_info.nombre_archivo)
        return files
    
    def get_selected_file_infos(self) -> list:
        """Retorna FileInfo de archivos seleccionados."""
        rows = set(idx.row() for idx in self.selectedIndexes())
        return [self._model.get_file_at_row(row) for row in rows if self._model.get_file_at_row(row)]