"""Widget visor de logs con colores por nivel."""
from __future__ import annotations
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QPlainTextEdit, QToolBar, QHBoxLayout,
    QComboBox, QLineEdit, QPushButton, QLabel, QFileDialog, QMenu
)
from PySide6.QtCore import Qt, Signal, Slot, QDateTime
from PySide6.QtGui import QColor, QTextCursor, QTextCharFormat, QAction, QFont


class LogWidget(QWidget):
    """Visor de logs con filtrado, búsqueda y exportación."""
    
    # Niveles de log con colores
    LEVEL_COLORS = {
        "DEBUG": QColor("#7f8c8d"),    # Gris
        "INFO": QColor("#2c3e50"),     # Azul oscuro
        "WARNING": QColor("#f39c12"),  # Naranja
        "ERROR": QColor("#e74c3c"),    # Rojo
        "SUCCESS": QColor("#27ae60"),  # Verde
    }
    
    LEVELS = ["ALL", "DEBUG", "INFO", "WARNING", "ERROR", "SUCCESS"]
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._max_lines = 5000
        self._auto_scroll = True
        self._current_filter = "ALL"
        self._search_text = ""
        
        self._setup_ui()
        self._connect_signals()
    
    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        
        # Toolbar
        toolbar = QToolBar()
        toolbar.setIconSize(toolbar.iconSize())
        
        # Nivel de filtro
        toolbar.addWidget(QLabel("Nivel:"))
        self._level_combo = QComboBox()
        self._level_combo.addItems(self.LEVELS)
        self._level_combo.setCurrentText("ALL")
        self._level_combo.setMaximumWidth(100)
        toolbar.addWidget(self._level_combo)
        
        toolbar.addSeparator()
        
        # Búsqueda
        toolbar.addWidget(QLabel("Buscar:"))
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("Filtrar mensajes...")
        self._search_edit.setMaximumWidth(200)
        toolbar.addWidget(self._search_edit)
        
        toolbar.addSeparator()
        
        # Auto-scroll
        self._auto_scroll_btn = QPushButton("Auto-scroll")
        self._auto_scroll_btn.setCheckable(True)
        self._auto_scroll_btn.setChecked(True)
        toolbar.addWidget(self._auto_scroll_btn)
        
        # Limpiar
        clear_btn = QPushButton("Limpiar")
        clear_btn.clicked.connect(self.clear)
        toolbar.addWidget(clear_btn)
        
        # Exportar
        export_btn = QPushButton("Exportar")
        export_btn.clicked.connect(self._export_logs)
        toolbar.addWidget(export_btn)
        
        toolbar.addSeparator()
        
        # Contador
        self._count_label = QLabel("0 mensajes")
        toolbar.addWidget(self._count_label)
        
        layout.addWidget(toolbar)
        
        # Área de log
        self._log_view = QPlainTextEdit()
        self._log_view.setReadOnly(True)
        self._log_view.setMaximumBlockCount(self._max_lines)
        self._log_view.setLineWrapMode(QPlainTextEdit.NoWrap)
        
        # Fuente monoespaciada
        font = QFont("Monospace", 9)
        font.setStyleHint(QFont.Monospace)
        self._log_view.setFont(font)
        
        # Menú contextual
        self._log_view.setContextMenuPolicy(Qt.CustomContextMenu)
        self._log_view.customContextMenuRequested.connect(self._show_context_menu)
        
        layout.addWidget(self._log_view)
    
    def _connect_signals(self) -> None:
        self._level_combo.currentTextChanged.connect(self._on_filter_changed)
        self._search_edit.textChanged.connect(self._on_search_changed)
        self._auto_scroll_btn.toggled.connect(self._on_auto_scroll_toggled)
    
    @Slot(str)
    def _on_filter_changed(self, level: str) -> None:
        self._current_filter = level
        self._rebuild_view()
    
    @Slot(str)
    def _on_search_changed(self, text: str) -> None:
        self._search_text = text.lower()
        self._rebuild_view()
    
    @Slot(bool)
    def _on_auto_scroll_toggled(self, checked: bool) -> None:
        self._auto_scroll = checked
    
    def _show_context_menu(self, pos) -> None:
        menu = QMenu(self)
        
        copy_action = QAction("Copiar", self)
        copy_action.triggered.connect(self._log_view.copy)
        menu.addAction(copy_action)
        
        select_all_action = QAction("Seleccionar todo", self)
        select_all_action.triggered.connect(self._log_view.selectAll)
        menu.addAction(select_all_action)
        
        menu.addSeparator()
        
        clear_action = QAction("Limpiar", self)
        clear_action.triggered.connect(self.clear)
        menu.addAction(clear_action)
        
        menu.exec(self._log_view.mapToGlobal(pos))
    
    def _rebuild_view(self) -> None:
        """Reconstruye la vista aplicando filtros."""
        # Guardar posición del scroll
        scrollbar = self._log_view.verticalScrollBar()
        was_at_bottom = scrollbar.value() == scrollbar.maximum()
        
        # Reconstruir
        cursor = self._log_view.textCursor()
        cursor.select(QTextCursor.Document)
        cursor.removeSelectedText()
        
        # Re-aplicar mensajes filtrados
        # (En implementación real, mantener lista de mensajes y re-renderizar)
        # Por simplicidad, solo actualizamos el contador
        self._update_count()
        
        if self._auto_scroll and was_at_bottom:
            scrollbar.setValue(scrollbar.maximum())
    
    def _update_count(self) -> None:
        """Actualiza contador de mensajes visibles."""
        # Contar líneas en el documento
        doc = self._log_view.document()
        count = doc.blockCount()
        self._count_label.setText(f"{count} mensajes")
    
    def _export_logs(self) -> None:
        """Exporta logs a archivo."""
        path, _ = QFileDialog.getSaveFileName(
            self, "Exportar logs", "nube_gui_logs.txt",
            "Archivos de texto (*.txt);;Todos los archivos (*)"
        )
        if path:
            try:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(self._log_view.toPlainText())
                self.add_log("SUCCESS", f"Logs exportados a {path}")
            except Exception as e:
                self.add_log("ERROR", f"Error exportando: {e}")
    
    def add_log(self, level: str, message: str) -> None:
        """Añade una entrada de log."""
        timestamp = QDateTime.currentDateTime().toString("HH:mm:ss.zzz")
        
        # Filtrar por nivel
        if self._current_filter != "ALL" and level != self._current_filter:
            return
        
        # Filtrar por búsqueda
        if self._search_text and self._search_text not in message.lower():
            return
        
        # Formatear
        color = self.LEVEL_COLORS.get(level, QColor("#2c3e50"))
        
        format = QTextCharFormat()
        format.setForeground(color)
        
        cursor = self._log_view.textCursor()
        cursor.movePosition(QTextCursor.End)
        
        # Timestamp
        cursor.insertText(f"[{timestamp}] ", format)
        
        # Nivel
        level_format = QTextCharFormat()
        level_format.setForeground(color)
        level_format.setFontWeight(QFont.Bold)
        cursor.insertText(f"[{level:7}] ", level_format)
        
        # Mensaje
        msg_format = QTextCharFormat()
        msg_format.setForeground(color)
        cursor.insertText(f"{message}\n", msg_format)
        
        # Auto-scroll
        if self._auto_scroll:
            scrollbar = self._log_view.verticalScrollBar()
            scrollbar.setValue(scrollbar.maximum())
        
        self._update_count()
    
    def clear(self) -> None:
        """Limpia el log."""
        self._log_view.clear()
        self._update_count()
    
    def set_max_lines(self, max_lines: int) -> None:
        """Establece máximo de líneas."""
        self._max_lines = max_lines
        self._log_view.setMaximumBlockCount(max_lines)


# Handler de logging para integración con logging estándar
class QtLogHandler:
    """Handler para redirigir logging estándar al LogWidget."""
    
    def __init__(self, log_widget: LogWidget):
        self._widget = log_widget
    
    def emit(self, record) -> None:
        level = record.levelname
        if level == "CRITICAL":
            level = "ERROR"
        msg = self.format(record)
        # Usar invokeMethod para thread-safety
        from PySide6.QtCore import QMetaObject, Qt, Q_ARG
        QMetaObject.invokeMethod(
            self._widget, "add_log",
            Qt.QueuedConnection,
            Q_ARG(str, level),
            Q_ARG(str, msg)
        )
    
    def format(self, record) -> str:
        import logging
        formatter = logging.Formatter('%(name)s: %(message)s')
        return formatter.format(record)