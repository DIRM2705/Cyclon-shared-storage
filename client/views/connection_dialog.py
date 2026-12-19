"""Diálogo de configuración de conexión."""
from __future__ import annotations
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QSpinBox, QDoubleSpinBox, QCheckBox, QPushButton,
    QDialogButtonBox, QGroupBox, QMessageBox, QTabWidget, QWidget
)
from PySide6.QtCore import Qt, Signal, Slot

from client.config.settings import settings
from client.core.client_wrapper import client_wrapper
from client.workers import ConnectWorker, DemoConnectWorker
from client.core.signals import client_signals, state_signals
from client.workers.base_worker import worker_manager


class ConnectionDialog(QDialog):
    """Diálogo modal para configurar y probar conexión."""
    
    connection_succeeded = Signal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Configuración de Conexión")
        self.setModal(True)
        self.resize(450, 400)
        
        self._connect_worker = None
        self._testing = False
        
        self._setup_ui()
        self._load_settings()
        self._connect_signals()
    
    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        
        # Pestañas
        tabs = QTabWidget()
        layout.addWidget(tabs)
        
        # Pestaña Conexión
        conn_tab = QWidget()
        conn_layout = QFormLayout(conn_tab)
        
        # DNS Host
        self._dns_host_edit = QLineEdit()
        self._dns_host_edit.setPlaceholderText("ej. localhost o 192.168.1.100")
        conn_layout.addRow("DNS Host:", self._dns_host_edit)
        
        # DNS Port
        self._dns_port_spin = QSpinBox()
        self._dns_port_spin.setRange(1, 65535)
        self._dns_port_spin.setValue(50051)
        conn_layout.addRow("DNS Port:", self._dns_port_spin)
        
        # Usuario
        self._user_edit = QLineEdit()
        self._user_edit.setPlaceholderText("ej. usr1")
        conn_layout.addRow("Usuario:", self._user_edit)
        
        # Timeout
        self._timeout_spin = QDoubleSpinBox()
        self._timeout_spin.setRange(1.0, 300.0)
        self._timeout_spin.setValue(30.0)
        self._timeout_spin.setSuffix(" s")
        conn_layout.addRow("Timeout:", self._timeout_spin)
        
        # Max Workers
        self._workers_spin = QSpinBox()
        self._workers_spin.setRange(1, 32)
        self._workers_spin.setValue(4)
        conn_layout.addRow("Max Workers:", self._workers_spin)
        
        tabs.addTab(conn_tab, "Conexión")
        
        # Pestaña Opciones
        opts_tab = QWidget()
        opts_layout = QVBoxLayout(opts_tab)
        
        # Modo Demo
        self._demo_check = QCheckBox("Modo Demo (sin red, solo simulación)")
        self._demo_check.toggled.connect(self._on_demo_toggled)
        opts_layout.addWidget(self._demo_check)
        
        # Auto-refresh
        self._auto_refresh_check = QCheckBox("Auto-refrescar lista de archivos")
        opts_layout.addWidget(self._auto_refresh_check)
        
        self._refresh_interval_spin = QSpinBox()
        self._refresh_interval_spin.setRange(5, 3600)
        self._refresh_interval_spin.setValue(30)
        self._refresh_interval_spin.setSuffix(" s")
        refresh_layout = QHBoxLayout()
        refresh_layout.addWidget(QLabel("Intervalo:"))
        refresh_layout.addWidget(self._refresh_interval_spin)
        refresh_layout.addStretch()
        opts_layout.addLayout(refresh_layout)
        
        opts_layout.addStretch()
        tabs.addTab(opts_tab, "Opciones")
        
        # Botones
        button_box = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel | QDialogButtonBox.Apply)
        button_box.accepted.connect(self._on_accept)
        button_box.rejected.connect(self.reject)
        button_box.button(QDialogButtonBox.Apply).clicked.connect(self._apply_settings)
        layout.addWidget(button_box)
        
        # Botón probar conexión
        self._test_btn = QPushButton("Probar Conexión")
        self._test_btn.clicked.connect(self._test_connection)
        button_box.addButton(self._test_btn, QDialogButtonBox.ActionRole)
        
        # Status label
        self._status_label = QLabel("")
        self._status_label.setWordWrap(True)
        layout.addWidget(self._status_label)
    
    def _connect_signals(self) -> None:
        client_signals.connected.connect(self._on_connection_result)
        state_signals.demo_mode_changed.connect(self._on_demo_mode_changed)
    
    def _load_settings(self) -> None:
        self._dns_host_edit.setText(settings.get_dns_host())
        self._dns_port_spin.setValue(settings.get_dns_port())
        self._user_edit.setText(settings.get_user())
        self._timeout_spin.setValue(settings.get_timeout())
        self._workers_spin.setValue(settings.get_max_workers())
        self._demo_check.setChecked(settings.get_demo_mode())
        self._auto_refresh_check.setChecked(settings.get_auto_refresh())
        self._refresh_interval_spin.setValue(settings.get_refresh_interval())
        self._on_demo_toggled(settings.get_demo_mode())
    
    def _on_demo_toggled(self, checked: bool) -> None:
        """Habilita/deshabilita campos según modo demo."""
        enabled = not checked
        self._dns_host_edit.setEnabled(enabled)
        self._dns_port_spin.setEnabled(enabled)
        self._user_edit.setEnabled(enabled)
        self._timeout_spin.setEnabled(enabled)
        self._workers_spin.setEnabled(enabled)
        self._test_btn.setEnabled(enabled)
        
        if checked:
            self._status_label.setText("⚠ Modo demo: no se requiere conexión de red")
            self._status_label.setStyleSheet("color: #f39c12;")
        else:
            self._status_label.setText("")
    
    def _on_demo_mode_changed(self, enabled: bool) -> None:
        self._demo_check.blockSignals(True)
        self._demo_check.setChecked(enabled)
        self._demo_check.blockSignals(False)
        self._on_demo_toggled(enabled)
    
    def _apply_settings(self) -> None:
        """Aplica configuración sin cerrar diálogo."""
        settings.set_dns_host(self._dns_host_edit.text().strip())
        settings.set_dns_port(self._dns_port_spin.value())
        settings.set_user(self._user_edit.text().strip())
        settings.set_timeout(self._timeout_spin.value())
        settings.set_max_workers(self._workers_spin.value())
        settings.set_demo_mode(self._demo_check.isChecked())
        
        # Actualizar client_wrapper
        client_wrapper.set_demo_mode(self._demo_check.isChecked())
        
        self._status_label.setText("✓ Configuración guardada")
        self._status_label.setStyleSheet("color: #27ae60;")
    
    def _on_accept(self) -> None:
        self._apply_settings()
        self.accept()
    
    def _test_connection(self) -> None:
        """Prueba la conexión en background."""
        if self._testing:
            return
        
        self._testing = True
        self._test_btn.setEnabled(False)
        self._test_btn.setText("Conectando...")
        self._status_label.setText("Conectando...")
        self._status_label.setStyleSheet("color: #3498db;")
        
        # Crear worker apropiado
        if settings.get_demo_mode():
            self._connect_worker = DemoConnectWorker()
        else:
            self._connect_worker = ConnectWorker()
        
        self._connect_worker.signals.finished.connect(self._on_test_finished)
        self._connect_worker.signals.log.connect(self._on_worker_log)
        
        worker_manager.start_worker(self._connect_worker)
    
    @Slot(str, bool, str, object)
    def _on_test_finished(self, worker_id: str, success: bool, message: str, result: object) -> None:
        self._testing = False
        self._test_btn.setEnabled(True)
        self._test_btn.setText("Probar Conexión")
        
        if success:
            self._status_label.setText("✓ Conexión exitosa")
            self._status_label.setStyleSheet("color: #27ae60;")
            self.connection_succeeded.emit()
        else:
            self._status_label.setText(f"✗ Error: {message}")
            self._status_label.setStyleSheet("color: #e74c3c;")
        
        self._connect_worker = None
    
    @Slot(str, str)
    def _on_worker_log(self, level: str, message: str) -> None:
        # Mostrar último log en status
        if level in ("ERROR", "WARNING"):
            self._status_label.setText(message)
            if level == "ERROR":
                self._status_label.setStyleSheet("color: #e74c3c;")
            else:
                self._status_label.setStyleSheet("color: #f39c12;")
    
    @Slot(bool, str)
    def _on_connection_result(self, success: bool, message: str) -> None:
        # Señal global de conexión (puede venir de auto-conexión al inicio)
        pass