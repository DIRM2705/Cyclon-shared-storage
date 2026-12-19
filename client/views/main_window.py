"""Ventana principal de la aplicación."""
from __future__ import annotations
import os
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QToolBar, QStatusBar, QMenuBar, QFileDialog, QMessageBox,
    QLabel, QLineEdit, QPushButton, QComboBox, QDockWidget,
    QSystemTrayIcon, QStyle, QTabWidget, QMenu
)
from PySide6.QtCore import Qt, QTimer, QSettings, QSize, Signal, Slot
from PySide6.QtGui import QAction, QIcon, QKeySequence, QCloseEvent

from client.models.file_model import FileTableModel
from client.models.transfer_model import TransferTableModel
from client.views.file_table_view import FileTableView
from client.views.transfer_widget import TransferWidget
from client.views.log_widget import LogWidget
from client.views.connection_dialog import ConnectionDialog
from client.core.state_manager import state_manager
from client.core.client_wrapper import client_wrapper
from client.core.signals import client_signals, state_signals
from client.workers import (
    UploadWorker, MultiUploadWorker,
    DownloadWorker, MultiDownloadWorker,
    DeleteWorker, MultiDeleteWorker,
    ConnectWorker, RefreshWorker,
    DemoConnectWorker, DemoRefreshWorker,
)
from client.workers.base_worker import worker_manager
from client.config.settings import settings


class MainWindow(QMainWindow):
    """Ventana principal de NubeGUI Qt."""
    
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NubeSOII - Cliente Gráfico")
        self.resize(1200, 800)
        
        self._connect_dialog: Optional[ConnectionDialog] = None
        self._tray_icon: Optional[QSystemTrayIcon] = None
        self._auto_refresh_timer = QTimer()
        self._auto_refresh_timer.timeout.connect(self._auto_refresh)
        
        self._setup_ui()
        self._setup_menu_bar()
        self._setup_toolbar()
        self._setup_status_bar()
        self._setup_tray()
        self._connect_signals()
        self._restore_settings()
        
        # Conexión inicial (asíncrona)
        QTimer.singleShot(100, self._initial_connect)
    
    def _setup_ui(self) -> None:
        # Widget central con splitter
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(4, 4, 4, 4)
        main_layout.setSpacing(4)
        
        # Toolbar de filtros/búsqueda
        filter_bar = QToolBar()
        filter_bar.setIconSize(QSize(16, 16))
        
        filter_bar.addWidget(QLabel("Buscar:"))
        self._search_edit = QLineEdit()
        self._search_edit.setPlaceholderText("Filtrar archivos...")
        self._search_edit.setMaximumWidth(300)
        self._search_edit.textChanged.connect(self._on_search_changed)
        filter_bar.addWidget(self._search_edit)
        
        filter_bar.addSeparator()
        
        self._demo_combo = QComboBox()
        self._demo_combo.addItems(["Normal", "Demo"])
        self._demo_combo.setCurrentIndex(1 if settings.get_demo_mode() else 0)
        self._demo_combo.currentIndexChanged.connect(self._on_demo_mode_changed)
        filter_bar.addWidget(QLabel("Modo:"))
        filter_bar.addWidget(self._demo_combo)
        
        main_layout.addWidget(filter_bar)
        
        # Splitter principal
        self._main_splitter = QSplitter(Qt.Vertical)
        main_layout.addWidget(self._main_splitter)
        
        # Panel superior: Tabla de archivos
        self._file_view = FileTableView()
        self._file_view.download_requested.connect(self._on_download_requested)
        self._file_view.delete_requested.connect(self._on_delete_requested)
        self._file_view.upload_requested.connect(self._on_upload_requested)
        self._file_view.refresh_requested.connect(self._on_refresh_requested)
        self._main_splitter.addWidget(self._file_view)
        
        # Panel inferior: Transferencias + Logs (tabs)
        self._bottom_tabs = QTabWidget()
        self._main_splitter.addWidget(self._bottom_tabs)
        
        # Pestaña Transferencias
        self._transfer_widget = TransferWidget()
        self._transfer_widget.cancel_requested.connect(self._on_cancel_transfer)
        self._transfer_widget.clear_completed_requested.connect(self._on_clear_transfers)
        self._bottom_tabs.addTab(self._transfer_widget, "Transferencias")
        
        # Pestaña Logs
        self._log_widget = LogWidget()
        self._bottom_tabs.addTab(self._log_widget, "Logs")
        
        # Proporciones iniciales del splitter (70/30)
        self._main_splitter.setSizes([550, 250])
        
        # Dock widget para logs (opcional, alternativo a tabs)
        self._log_dock = QDockWidget("Logs", self)
        self._log_dock.setWidget(self._log_widget)
        self._log_dock.setAllowedAreas(Qt.BottomDockWidgetArea | Qt.RightDockWidgetArea)
        self.addDockWidget(Qt.BottomDockWidgetArea, self._log_dock)
        self._log_dock.hide()  # Oculto por defecto, usar tabs
    
    def _setup_menu_bar(self) -> None:
        menubar = self.menuBar()
        
        # Menú Archivo
        file_menu = menubar.addMenu("&Archivo")
        
        upload_action = QAction("&Subir archivo(s)...", self)
        upload_action.setShortcut(QKeySequence("Ctrl+U"))
        upload_action.triggered.connect(self._on_upload_requested)
        file_menu.addAction(upload_action)
        
        file_menu.addSeparator()
        
        exit_action = QAction("&Salir", self)
        exit_action.setShortcut(QKeySequence("Ctrl+Q"))
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # Menú Ver
        view_menu = menubar.addMenu("&Ver")
        
        refresh_action = QAction("&Refrescar lista", self)
        refresh_action.setShortcut(QKeySequence("F5"))
        refresh_action.triggered.connect(self._on_refresh_requested)
        view_menu.addAction(refresh_action)
        
        view_menu.addSeparator()
        
        self._show_logs_action = QAction("Mostrar &Logs", self)
        self._show_logs_action.setCheckable(True)
        self._show_logs_action.setChecked(False)
        self._show_logs_action.toggled.connect(self._log_dock.setVisible)
        view_menu.addAction(self._show_logs_action)
        
        self._show_transfers_action = QAction("Mostrar &Transferencias", self)
        self._show_transfers_action.setCheckable(True)
        self._show_transfers_action.setChecked(True)
        self._show_transfers_action.toggled.connect(lambda v: self._bottom_tabs.setTabVisible(0, v))
        view_menu.addAction(self._show_transfers_action)
        
        # Menú Herramientas
        tools_menu = menubar.addMenu("&Herramientas")
        
        connect_action = QAction("&Configurar conexión...", self)
        connect_action.triggered.connect(self._show_connection_dialog)
        tools_menu.addAction(connect_action)
        
        tools_menu.addSeparator()
        
        clear_transfers_action = QAction("Limpiar transferencias &completadas", self)
        clear_transfers_action.triggered.connect(self._on_clear_transfers)
        tools_menu.addAction(clear_transfers_action)
        
        # Menú Ayuda
        help_menu = menubar.addMenu("A&yuda")
        
        about_action = QAction("&Acerca de", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)
    
    def _setup_toolbar(self) -> None:
        toolbar = QToolBar("Principal")
        toolbar.setIconSize(QSize(24, 24))
        toolbar.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.addToolBar(toolbar)
        
        # Conectar
        self._connect_action = QAction(self.style().standardIcon(QStyle.SP_DialogApplyButton), "Conectar", self)
        self._connect_action.triggered.connect(self._show_connection_dialog)
        toolbar.addAction(self._connect_action)
        
        # Desconectar
        self._disconnect_action = QAction(self.style().standardIcon(QStyle.SP_DialogCancelButton), "Desconectar", self)
        self._disconnect_action.triggered.connect(self._disconnect)
        self._disconnect_action.setEnabled(False)
        toolbar.addAction(self._disconnect_action)
        
        toolbar.addSeparator()
        
        # Refrescar
        refresh_action = QAction(self.style().standardIcon(QStyle.SP_BrowserReload), "Refrescar", self)
        refresh_action.setShortcut(QKeySequence("F5"))
        refresh_action.triggered.connect(self._on_refresh_requested)
        toolbar.addAction(refresh_action)
        
        toolbar.addSeparator()
        
        # Subir
        upload_action = QAction(self.style().standardIcon(QStyle.SP_ArrowUp), "Subir", self)
        upload_action.setShortcut(QKeySequence("Ctrl+U"))
        upload_action.triggered.connect(self._on_upload_requested)
        toolbar.addAction(upload_action)
        
        # Descargar
        download_action = QAction(self.style().standardIcon(QStyle.SP_ArrowDown), "Descargar", self)
        download_action.setShortcut(QKeySequence("Ctrl+D"))
        download_action.triggered.connect(self._on_download_selected)
        toolbar.addAction(download_action)
        
        # Eliminar
        delete_action = QAction(self.style().standardIcon(QStyle.SP_TrashIcon), "Eliminar", self)
        delete_action.setShortcut(QKeySequence.Delete)
        delete_action.triggered.connect(self._on_delete_selected)
        toolbar.addAction(delete_action)
        
        toolbar.addSeparator()
        
        # Modo demo toggle
        self._demo_toggle_action = QAction("Modo Demo", self)
        self._demo_toggle_action.setCheckable(True)
        self._demo_toggle_action.setChecked(settings.get_demo_mode())
        self._demo_toggle_action.toggled.connect(self._on_demo_mode_toggled)
        toolbar.addAction(self._demo_toggle_action)
    
    def _setup_status_bar(self) -> None:
        status = QStatusBar()
        self.setStatusBar(status)
        
        # Estado de conexión
        self._conn_status_label = QLabel("● Desconectado")
        self._conn_status_label.setMinimumWidth(150)
        status.addWidget(self._conn_status_label)
        
        status.addPermanentWidget(QLabel("|"))
        
        # Modo
        self._mode_label = QLabel("Normal")
        status.addPermanentWidget(self._mode_label)
        
        status.addPermanentWidget(QLabel("|"))
        
        # Contador archivos
        self._file_count_label = QLabel("Archivos: 0")
        status.addPermanentWidget(self._file_count_label)
        
        status.addPermanentWidget(QLabel("|"))
        
        # Transferencias activas
        self._transfer_count_label = QLabel("Transferencias: 0")
        status.addPermanentWidget(self._transfer_count_label)
    
    def _setup_tray(self) -> None:
        """Configura icono en system tray."""
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        
        self._tray_icon = QSystemTrayIcon(self)
        self._tray_icon.setIcon(self.style().standardIcon(QStyle.SP_ComputerIcon))
        self._tray_icon.setToolTip("NubeSOII")
        
        # Menú tray
        tray_menu = QMenu()
        
        show_action = QAction("Mostrar", self)
        show_action.triggered.connect(self.showNormal)
        tray_menu.addAction(show_action)
        
        tray_menu.addSeparator()
        
        connect_action = QAction("Conectar", self)
        connect_action.triggered.connect(self._show_connection_dialog)
        tray_menu.addAction(connect_action)
        
        refresh_action = QAction("Refrescar", self)
        refresh_action.triggered.connect(self._on_refresh_requested)
        tray_menu.addAction(refresh_action)
        
        tray_menu.addSeparator()
        
        quit_action = QAction("Salir", self)
        quit_action.triggered.connect(self.close)
        tray_menu.addAction(quit_action)
        
        self._tray_icon.setContextMenu(tray_menu)
        self._tray_icon.activated.connect(self._on_tray_activated)
        self._tray_icon.show()
    
    def _connect_signals(self) -> None:
        # Estado de conexión
        state_signals.connection_changed.connect(self._on_connection_changed)
        
        # Archivos
        state_signals.files_changed.connect(self._on_files_changed)
        
        # Transferencias
        state_signals.transfer_started.connect(self._on_transfer_started)
        state_signals.transfer_finished.connect(self._on_transfer_finished)
        
        # Logs del cliente
        client_signals.log_message.connect(self._log_widget.add_log)
        
        # Demo mode
        state_signals.demo_mode_changed.connect(self._on_demo_mode_changed_external)
    
    def _restore_settings(self) -> None:
        """Restaura geometría y estado de ventana."""
        geometry = settings.get_window_geometry()
        if geometry:
            self.restoreGeometry(geometry)
        
        state = settings.get_window_state()
        if state:
            self.restoreState(state)
        
        splitter_state = settings.get_splitter_state()
        if splitter_state:
            self._main_splitter.restoreState(splitter_state)
    
    def _save_settings(self) -> None:
        """Guarda geometría y estado de ventana."""
        settings.save_window_geometry(self.saveGeometry())
        settings.save_window_state(self.saveState())
        settings.save_splitter_state(self._main_splitter.saveState())
    
    def _initial_connect(self) -> None:
        """Conexión inicial al arrancar."""
        if settings.get_demo_mode():
            # Modo demo: conectar automáticamente
            worker = DemoConnectWorker() if settings.get_demo_mode() else ConnectWorker()
            worker.signals.finished.connect(self._on_initial_connect_finished)
            worker_manager.start_worker(worker)
        else:
            # Modo normal: mostrar diálogo si no hay config guardada
            if not settings.get_dns_host() or settings.get_dns_host() == "localhost":
                self._show_connection_dialog()
            else:
                # Intentar conectar automáticamente
                worker = ConnectWorker()
                worker.signals.finished.connect(self._on_initial_connect_finished)
                worker_manager.start_worker(worker)
    
    @Slot(str, bool, str, object)
    def _on_initial_connect_finished(self, worker_id: str, success: bool, message: str, result: object) -> None:
        if success:
            self._log_widget.add_log("SUCCESS", "Conexión inicial exitosa")
            # Iniciar auto-refresh si está habilitado
            if settings.get_auto_refresh():
                self._start_auto_refresh()
        else:
            self._log_widget.add_log("ERROR", f"Conexión inicial fallida: {message}")
            if not settings.get_demo_mode():
                self._show_connection_dialog()
    
    # === Slots para señales de estado ===
    
    @Slot(bool, str)
    def _on_connection_changed(self, connected: bool, detail: str) -> None:
        if connected:
            self._conn_status_label.setText(f"● Conectado: {detail}")
            self._conn_status_label.setStyleSheet("color: #27ae60; font-weight: bold;")
            self._connect_action.setEnabled(False)
            self._disconnect_action.setEnabled(True)
            self._demo_toggle_action.setEnabled(False)
            self._demo_combo.setEnabled(False)
            
            if settings.get_auto_refresh():
                self._start_auto_refresh()
        else:
            self._conn_status_label.setText(f"● Desconectado: {detail}")
            self._conn_status_label.setStyleSheet("color: #e74c3c; font-weight: bold;")
            self._connect_action.setEnabled(True)
            self._disconnect_action.setEnabled(False)
            self._demo_toggle_action.setEnabled(True)
            self._demo_combo.setEnabled(True)
            self._stop_auto_refresh()
        
        self._update_mode_label()
    
    @Slot()
    def _on_files_changed(self) -> None:
        count = state_manager.file_count
        self._file_count_label.setText(f"Archivos: {count}")
    
    @Slot(str, str)
    def _on_transfer_started(self, transfer_id: str, filename: str) -> None:
        self._transfer_count_label.setText(f"Transferencias: {state_manager.active_transfer_count}")
        self._bottom_tabs.setCurrentIndex(0)  # Mostrar pestaña transferencias
    
    @Slot(str, bool, str)
    def _on_transfer_finished(self, transfer_id: str, success: bool, message: str) -> None:
        self._transfer_count_label.setText(f"Transferencias: {state_manager.active_transfer_count}")
        
        # Notificación tray
        if self._tray_icon and self._tray_icon.isVisible():
            if success:
                self._tray_icon.showMessage("NubeSOII", f"Completado: {message}", QSystemTrayIcon.Information, 3000)
            else:
                self._tray_icon.showMessage("NubeSOII", f"Error: {message}", QSystemTrayIcon.Critical, 5000)
    
    @Slot(bool)
    def _on_demo_mode_changed_external(self, enabled: bool) -> None:
        self._demo_toggle_action.blockSignals(True)
        self._demo_toggle_action.setChecked(enabled)
        self._demo_toggle_action.blockSignals(False)
        
        self._demo_combo.blockSignals(True)
        self._demo_combo.setCurrentIndex(1 if enabled else 0)
        self._demo_combo.blockSignals(False)
        
        self._update_mode_label()
    
    def _update_mode_label(self) -> None:
        if settings.get_demo_mode():
            self._mode_label.setText("Modo: DEMO")
            self._mode_label.setStyleSheet("color: #f39c12; font-weight: bold;")
        else:
            self._mode_label.setText("Modo: Normal")
            self._mode_label.setStyleSheet("color: #2c3e50;")
    
    # === Handlers de acciones de usuario ===
    
    def _on_search_changed(self, text: str) -> None:
        self._file_view.set_filter(text)
    
    def _on_demo_mode_changed(self, index: int) -> None:
        enabled = index == 1
        self._toggle_demo_mode(enabled)
    
    def _on_demo_mode_toggled(self, checked: bool) -> None:
        self._toggle_demo_mode(checked)
    
    def _toggle_demo_mode(self, enabled: bool) -> None:
        if enabled == settings.get_demo_mode():
            return
        
        # Si hay conexión activa, desconectar primero
        if state_manager.connected:
            self._disconnect()
        
        settings.set_demo_mode(enabled)
        client_wrapper.set_demo_mode(enabled)
        state_signals.demo_mode_changed.emit(enabled)
        
        self._demo_toggle_action.setChecked(enabled)
        self._demo_combo.setCurrentIndex(1 if enabled else 0)
        self._update_mode_label()
        
        self._log_widget.add_log("INFO", f"Modo demo {'activado' if enabled else 'desactivado'}")
        
        # Reconectar en nuevo modo
        QTimer.singleShot(500, self._initial_connect)
    
    def _on_upload_requested(self) -> None:
        if not state_manager.connected and not settings.get_demo_mode():
            QMessageBox.warning(self, "Sin conexión", "Primero debe conectarse al middleware.")
            self._show_connection_dialog()
            return
        
        files, _ = QFileDialog.getOpenFileNames(
            self, "Seleccionar archivos para subir",
            settings.get_last_upload_dir(),
            "Todos los archivos (*)"
        )
        
        if not files:
            return
        
        settings.set_last_upload_dir(str(Path(files[0]).parent))
        
        if len(files) == 1:
            worker = UploadWorker(Path(files[0]), "upload")
        else:
            worker = MultiUploadWorker([Path(f) for f in files], "upload")
        
        worker.signals.log.connect(self._log_widget.add_log)
        worker_manager.start_worker(worker)
    
    def _on_download_requested(self, filename: str) -> None:
        if not state_manager.connected and not settings.get_demo_mode():
            QMessageBox.warning(self, "Sin conexión", "Primero debe conectarse al middleware.")
            return
        
        target_dir = QFileDialog.getExistingDirectory(
            self, "Seleccionar carpeta de destino",
            settings.get_last_download_dir()
        )
        
        if not target_dir:
            return
        
        settings.set_last_download_dir(target_dir)
        
        worker = DownloadWorker(filename, target_dir)
        worker.signals.log.connect(self._log_widget.add_log)
        worker_manager.start_worker(worker)
    
    def _on_download_selected(self) -> None:
        files = self._file_view.get_selected_files()
        if not files:
            return
        
        if len(files) == 1:
            self._on_download_requested(files[0])
        else:
            target_dir = QFileDialog.getExistingDirectory(
                self, "Seleccionar carpeta de destino",
                settings.get_last_download_dir()
            )
            
            if not target_dir:
                return
            
            settings.set_last_download_dir(target_dir)
            
            worker = MultiDownloadWorker(files, target_dir)
            worker.signals.log.connect(self._log_widget.add_log)
            worker_manager.start_worker(worker)
    
    def _on_delete_requested(self, filename: str) -> None:
        if not state_manager.connected and not settings.get_demo_mode():
            QMessageBox.warning(self, "Sin conexión", "Primero debe conectarse al middleware.")
            return
        
        reply = QMessageBox.question(
            self, "Confirmar eliminación",
            f"¿Eliminar '{filename}' permanentemente?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply != QMessageBox.Yes:
            return
        
        worker = DeleteWorker(filename)
        worker.signals.log.connect(self._log_widget.add_log)
        worker_manager.start_worker(worker)
    
    def _on_delete_selected(self) -> None:
        files = self._file_view.get_selected_files()
        if not files:
            return
        
        reply = QMessageBox.question(
            self, "Confirmar eliminación",
            f"¿Eliminar {len(files)} archivo(s) seleccionados?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )
        
        if reply != QMessageBox.Yes:
            return
        
        worker = MultiDeleteWorker(files)
        worker.signals.log.connect(self._log_widget.add_log)
        worker_manager.start_worker(worker)
    
    def _on_refresh_requested(self) -> None:
        if not state_manager.connected and not settings.get_demo_mode():
            QMessageBox.warning(self, "Sin conexión", "Primero debe conectarse al middleware.")
            return
        
        worker = RefreshWorker() if not settings.get_demo_mode() else DemoRefreshWorker()
        worker.signals.log.connect(self._log_widget.add_log)
        worker_manager.start_worker(worker)
    
    def _on_cancel_transfer(self, transfer_id: str) -> None:
        if state_manager.cancel_transfer(transfer_id):
            self._log_widget.add_log("INFO", f"Cancelando transferencia {transfer_id}")
    
    def _on_clear_transfers(self) -> None:
        count = self._transfer_widget.clear_completed()
        if count > 0:
            self._log_widget.add_log("INFO", f"Limpiadas {count} transferencias completadas")
    
    def _disconnect(self) -> None:
        """Desconecta del middleware."""
        state_manager.set_connected(False, "Desconectado por usuario")
        client_wrapper._client_module = None  # Forzar reconexión
        self._stop_auto_refresh()
        self._log_widget.add_log("INFO", "Desconectado")
    
    def _show_connection_dialog(self) -> None:
        if self._connect_dialog is None:
            self._connect_dialog = ConnectionDialog(self)
            self._connect_dialog.connection_succeeded.connect(self._on_dialog_connect_succeeded)
            self._connect_dialog.finished.connect(self._on_dialog_finished)
        
        self._connect_dialog.show()
        self._connect_dialog.raise_()
        self._connect_dialog.activateWindow()
    
    @Slot()
    def _on_dialog_connect_succeeded(self) -> None:
        self._log_widget.add_log("SUCCESS", "Conexión establecida desde diálogo")
        if settings.get_auto_refresh():
            self._start_auto_refresh()
    
    def _on_dialog_finished(self, result: int) -> None:
        self._connect_dialog = None
    
    def _start_auto_refresh(self) -> None:
        interval = settings.get_refresh_interval() * 1000
        self._auto_refresh_timer.start(interval)
    
    def _stop_auto_refresh(self) -> None:
        self._auto_refresh_timer.stop()
    
    def _auto_refresh(self) -> None:
        if state_manager.connected:
            self._on_refresh_requested()
    
    def _show_about(self) -> None:
        QMessageBox.about(
            self, "Acerca de NubeSOII",
            "<h3>NubeSOII - Cliente Gráfico Qt</h3>"
            "<p>Versión 0.1.0</p>"
            "<p>Cliente de almacenamiento distribuido con interfaz gráfica nativa.</p>"
            "<p>Basado en PySide6 (Qt 6)</p>"
        )
    
    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.DoubleClick:
            self.showNormal()
            self.raise_()
            self.activateWindow()
    
    # === Eventos de ventana ===
    
    def closeEvent(self, event: QCloseEvent) -> None:
        """Maneja cierre de ventana."""
        # Preguntar si minimizar a tray
        if self._tray_icon and self._tray_icon.isVisible():
            reply = QMessageBox.question(
                self, "NubeSOII",
                "¿Minimizar a bandeja del sistema en lugar de cerrar?",
                QMessageBox.Yes | QMessageBox.No | QMessageBox.Cancel,
                QMessageBox.Yes
            )
            
            if reply == QMessageBox.Yes:
                event.ignore()
                self.hide()
                self._tray_icon.showMessage("NubeSOII", "Aplicación minimizada a bandeja", QSystemTrayIcon.Information, 2000)
                return
            elif reply == QMessageBox.Cancel:
                event.ignore()
                return
        
        # Guardar configuración
        self._save_settings()
        state_manager.shutdown()
        client_wrapper.shutdown()
        worker_manager.cancel_all()
        
        event.accept()
    
    def changeEvent(self, event) -> None:
        if event.type() == event.Type.WindowStateChange:
            if self.isMinimized() and self._tray_icon and self._tray_icon.isVisible():
                # Opcional: ocultar al minimizar
                pass
        super().changeEvent(event)