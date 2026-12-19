"""Widget para mostrar cola de transferencias con progreso."""
from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QTableView, QToolBar, QHBoxLayout,
    QPushButton, QLabel, QProgressBar, QHeaderView, QMenu,
    QStyledItemDelegate, QStyle, QApplication
)
from PySide6.QtCore import Qt, QModelIndex, Signal, Slot, QSize
from PySide6.QtGui import QAction, QFont, QColor

from client.models.transfer_model import TransferTableModel
from client.core.state_manager import state_manager
from client.core.signals import state_signals


class TransferProgressDelegate(QStyledItemDelegate):
    """Delegado para barra de progreso en columna de progreso."""
    
    def paint(self, painter, option, index):
        from PySide6.QtWidgets import QStyleOptionProgressBar, QStyle, QApplication
        
        progress = index.data(TransferTableModel.ProgressRole)
        if progress is None:
            super().paint(painter, option, index)
            return
        
        opt = QStyleOptionProgressBar()
        opt.rect = option.rect
        opt.minimum = 0
        opt.maximum = 100
        opt.progress = progress
        opt.text = f"{progress}%"
        opt.textVisible = True
        opt.textAlignment = Qt.AlignCenter
        
        QApplication.style().drawControl(QStyle.CE_ProgressBar, opt, painter)


class CancelButtonDelegate(QStyledItemDelegate):
    """Delegado para botón cancelar."""
    
    cancel_clicked = Signal(str)  # transfer_id
    
    def paint(self, painter, option, index):
        painter.save()
        
        rect = option.rect
        transfer_id = index.data(TransferTableModel.TransferRole)
        if transfer_id:
            transfer_id = transfer_id.transfer_id
        
        cancelable = index.data(TransferTableModel.CancelableRole) or False
        
        # Fondo
        if option.state & QStyle.State_Selected:
            painter.fillRect(rect, option.palette.highlight())
        else:
            painter.fillRect(rect, option.palette.base())
        
        if cancelable and transfer_id:
            painter.setPen(QColor("#e74c3c"))
            font = painter.font()
            font.setPointSize(10)
            painter.setFont(font)
            painter.drawText(rect, Qt.AlignCenter, "✕")
        
        painter.restore()
    
    def editorEvent(self, event, model, option, index):
        if event.type() == event.Type.MouseButtonRelease:
            cancelable = index.data(TransferTableModel.CancelableRole) or False
            transfer = index.data(TransferTableModel.TransferRole)
            if cancelable and transfer:
                self.cancel_clicked.emit(transfer.transfer_id)
                return True
        return False
    
    def sizeHint(self, option, index):
        return QSize(30, 24)


# Importar para delegados
from PySide6.QtWidgets import QStyledItemDelegate, QStyle
from PySide6.QtGui import QColor


class TransferWidget(QWidget):
    """Widget contenedor para la cola de transferencias."""
    
    cancel_requested = Signal(str)  # transfer_id
    clear_completed_requested = Signal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._model = TransferTableModel(self)
        self._setup_ui()
        self._connect_signals()
    
    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        
        # Toolbar
        toolbar = QToolBar()
        toolbar.setIconSize(toolbar.iconSize())
        
        # Barra de progreso global
        self._global_progress = QProgressBar()
        self._global_progress.setMaximumWidth(200)
        self._global_progress.setTextVisible(True)
        self._global_progress.setFormat("Global: %p%")
        toolbar.addWidget(self._global_progress)
        
        toolbar.addSeparator()
        
        # Contador
        self._count_label = QLabel("0 transferencias")
        toolbar.addWidget(self._count_label)
        
        toolbar.addSeparator()
        
        # Limpiar completadas
        clear_btn = QPushButton("Limpiar completadas")
        clear_btn.clicked.connect(self.clear_completed_requested.emit)
        toolbar.addWidget(clear_btn)
        
        # Cancelar todas
        cancel_all_btn = QPushButton("Cancelar todas")
        cancel_all_btn.clicked.connect(self._cancel_all)
        toolbar.addWidget(cancel_all_btn)
        
        layout.addWidget(toolbar)
        
        # Tabla
        self._table = QTableView()
        self._table.setModel(self._model)
        self._table.setSelectionBehavior(QTableView.SelectRows)
        self._table.setSelectionMode(QTableView.SingleSelection)
        self._table.setAlternatingRowColors(True)
        self._table.setShowGrid(False)
        self._table.verticalHeader().setVisible(False)
        self._table.verticalHeader().setDefaultSectionSize(26)
        self._table.horizontalHeader().setStretchLastSection(False)
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        
        # Delegados
        self._progress_delegate = TransferProgressDelegate(self._table)
        self._table.setItemDelegateForColumn(2, self._progress_delegate)  # Progreso
        
        self._cancel_delegate = CancelButtonDelegate(self._table)
        self._cancel_delegate.cancel_clicked.connect(self.cancel_requested.emit)
        self._table.setItemDelegateForColumn(5, self._cancel_delegate)  # Acciones
        
        # Anchos de columna
        widths = [200, 70, 150, 100, 200, 50]
        for i, w in enumerate(widths):
            self._table.setColumnWidth(i, w)
        
        layout.addWidget(self._table)
    
    def _connect_signals(self) -> None:
        state_signals.transfer_started.connect(self._on_transfer_started)
        state_signals.transfer_progress.connect(self._on_transfer_progress)
        state_signals.transfer_finished.connect(self._on_transfer_finished)
        state_signals.transfer_removed.connect(self._on_transfer_removed)
    
    @Slot(str, str)
    def _on_transfer_started(self, transfer_id: str, filename: str) -> None:
        self._update_global_progress()
        self._update_count()
    
    @Slot(str, int, int, str)
    def _on_transfer_progress(self, transfer_id: str, current: int, total: int, status: str) -> None:
        self._update_global_progress()
    
    @Slot(str, bool, str)
    def _on_transfer_finished(self, transfer_id: str, success: bool, message: str) -> None:
        self._update_global_progress()
        self._update_count()
    
    @Slot(str)
    def _on_transfer_removed(self, transfer_id: str) -> None:
        self._update_global_progress()
        self._update_count()
    
    def _update_global_progress(self) -> None:
        """Actualiza barra de progreso global."""
        transfers = state_manager.transfers
        if not transfers:
            self._global_progress.setValue(0)
            self._global_progress.setFormat("Sin transferencias")
            return
        
        total_progress = 0
        active_count = 0
        for t in transfers.values():
            if t.status not in ("Completado", "Error", "Cancelado"):
                total_progress += t.progress_percent()
                active_count += 1
        
        if active_count > 0:
            avg = total_progress // active_count
            self._global_progress.setValue(avg)
            self._global_progress.setFormat(f"Global: {avg}% ({active_count} activas)")
        else:
            self._global_progress.setValue(100)
            self._global_progress.setFormat("Todas completadas")
    
    def _update_count(self) -> None:
        count = len(state_manager.transfers)
        active = state_manager.active_transfer_count
        self._count_label.setText(f"{count} transferencias ({active} activas)")
    
    def _cancel_all(self) -> None:
        """Cancela todas las transferencias activas."""
        for t in state_manager.transfers.values():
            if t.status not in ("Completado", "Error", "Cancelado"):
                state_manager.cancel_transfer(t.transfer_id)
                self.cancel_requested.emit(t.transfer_id)
    
    def clear_completed(self) -> int:
        """Elimina transferencias completadas de la vista."""
        return self._model.clear_completed()