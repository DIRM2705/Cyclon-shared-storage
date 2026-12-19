"""Punto de entrada principal del cliente Qt de NubeSOII."""
from __future__ import annotations
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt, QCoreApplication, QTimer
from PySide6.QtGui import QIcon

from client.views.main_window import MainWindow
from client.config.settings import settings
from client.core.client_wrapper import client_wrapper
from client.core.state_manager import state_manager


def setup_application() -> QApplication:
    """Configura la aplicación Qt."""
    # Habilitar high DPI scaling
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps)
    
    app = QApplication(sys.argv)
    app.setApplicationName("NubeGUI")
    app.setApplicationVersion("0.1.0")
    app.setOrganizationName("NubeSOII")
    app.setOrganizationDomain("nubesoii.local")
    
    # Establecer icono de la aplicación
    icon_path = Path(__file__).parent / "resources" / "icons" / "app_icon.png"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    else:
        # Usar icono estándar de Qt
        from PySide6.QtWidgets import QStyle
        app.setWindowIcon(app.style().standardIcon(QStyle.SP_ComputerIcon))
    
    # Aplicar tema
    apply_theme(app, settings.get_theme())
    
    return app


def apply_theme(app: QApplication, theme: str) -> None:
    """Aplica tema visual a la aplicación."""
    if theme == "dark":
        app.setStyleSheet(DARK_STYLESHEET)
    elif theme == "light":
        app.setStyleSheet(LIGHT_STYLESHEET)
    else:
        # Sistema - usar estilo nativo
        app.setStyleSheet("")


DARK_STYLESHEET = """
/* Tema oscuro para NubeGUI */
QMainWindow, QWidget {
    background-color: #2b2b2b;
    color: #e0e0e0;
}

QToolBar {
    background-color: #333333;
    border: none;
    spacing: 4px;
    padding: 4px;
}

QToolBar QLabel {
    color: #e0e0e0;
}

QPushButton {
    background-color: #444444;
    border: 1px solid #555555;
    border-radius: 4px;
    padding: 6px 12px;
    color: #e0e0e0;
}

QPushButton:hover {
    background-color: #555555;
    border-color: #666666;
}

QPushButton:pressed {
    background-color: #3a3a3a;
}

QPushButton:disabled {
    background-color: #2a2a2a;
    color: #666666;
    border-color: #333333;
}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #333333;
    border: 1px solid #555555;
    border-radius: 3px;
    padding: 4px 8px;
    color: #e0e0e0;
    selection-background-color: #3498db;
}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border-color: #3498db;
}

QComboBox::drop-down {
    border: none;
    width: 20px;
}

QComboBox QAbstractItemView {
    background-color: #333333;
    border: 1px solid #555555;
    selection-background-color: #3498db;
}

QTableView {
    background-color: #2b2b2b;
    alternate-background-color: #333333;
    gridline-color: #444444;
    color: #e0e0e0;
    selection-background-color: #3498db;
    selection-color: #ffffff;
}

QHeaderView::section {
    background-color: #333333;
    border: 1px solid #444444;
    padding: 6px;
    color: #e0e0e0;
    font-weight: bold;
}

QHeaderView::section:hover {
    background-color: #444444;
}

QScrollBar:vertical {
    background-color: #2b2b2b;
    width: 12px;
    border: none;
}

QScrollBar::handle:vertical {
    background-color: #555555;
    border-radius: 6px;
    min-height: 30px;
}

QScrollBar::handle:vertical:hover {
    background-color: #666666;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0;
}

QProgressBar {
    border: 1px solid #555555;
    border-radius: 4px;
    background-color: #333333;
    text-align: center;
    color: #e0e0e0;
}

QProgressBar::chunk {
    background-color: #3498db;
    border-radius: 3px;
}

QStatusBar {
    background-color: #333333;
    border-top: 1px solid #444444;
    color: #e0e0e0;
}

QMenuBar {
    background-color: #333333;
    color: #e0e0e0;
}

QMenuBar::item:selected {
    background-color: #444444;
}

QMenu {
    background-color: #333333;
    border: 1px solid #555555;
    color: #e0e0e0;
}

QMenu::item:selected {
    background-color: #3498db;
}

QMenu::separator {
    height: 1px;
    background-color: #555555;
    margin: 4px 8px;
}

QTabWidget::pane {
    border: 1px solid #444444;
    background-color: #2b2b2b;
}

QTabBar::tab {
    background-color: #333333;
    border: 1px solid #444444;
    padding: 8px 16px;
    margin-right: 2px;
    color: #e0e0e0;
}

QTabBar::tab:selected {
    background-color: #2b2b2b;
    border-bottom-color: #2b2b2b;
}

QTabBar::tab:hover {
    background-color: #444444;
}

QDockWidget {
    titlebar-close-icon: url(close.png);
    titlebar-normal-icon: url(undock.png);
}

QDockWidget::title {
    background-color: #333333;
    padding: 6px;
    color: #e0e0e0;
}

QDialog {
    background-color: #2b2b2b;
    color: #e0e0e0;
}

QGroupBox {
    border: 1px solid #555555;
    border-radius: 4px;
    margin-top: 12px;
    color: #e0e0e0;
}

QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: #e0e0e0;
}

QCheckBox {
    color: #e0e0e0;
}

QCheckBox::indicator {
    width: 16px;
    height: 16px;
    border: 1px solid #555555;
    border-radius: 3px;
    background-color: #333333;
}

QCheckBox::indicator:checked {
    background-color: #3498db;
    border-color: #3498db;
}

QLabel {
    color: #e0e0e0;
}

QPlainTextEdit {
    background-color: #1e1e1e;
    border: 1px solid #444444;
    color: #d4d4d4;
    font-family: 'Monospace', 'Consolas', monospace;
}

QToolTip {
    background-color: #333333;
    border: 1px solid #555555;
    color: #e0e0e0;
    padding: 4px 8px;
}
"""

LIGHT_STYLESHEET = """
/* Tema claro para NubeGUI */
QMainWindow, QWidget {
    background-color: #f5f5f5;
    color: #2c3e50;
}

QToolBar {
    background-color: #ffffff;
    border-bottom: 1px solid #e0e0e0;
    spacing: 4px;
    padding: 4px;
}

QPushButton {
    background-color: #ffffff;
    border: 1px solid #d0d0d0;
    border-radius: 4px;
    padding: 6px 12px;
    color: #2c3e50;
}

QPushButton:hover {
    background-color: #f0f0f0;
    border-color: #b0b0b0;
}

QPushButton:pressed {
    background-color: #e0e0e0;
}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #ffffff;
    border: 1px solid #d0d0d0;
    border-radius: 3px;
    padding: 4px 8px;
    color: #2c3e50;
    selection-background-color: #3498db;
}

QTableView {
    background-color: #ffffff;
    alternate-background-color: #f9f9f9;
    gridline-color: #e0e0e0;
    color: #2c3e50;
    selection-background-color: #3498db;
    selection-color: #ffffff;
}

QHeaderView::section {
    background-color: #f0f0f0;
    border: 1px solid #e0e0e0;
    padding: 6px;
    color: #2c3e50;
    font-weight: bold;
}

QProgressBar {
    border: 1px solid #d0d0d0;
    border-radius: 4px;
    background-color: #f0f0f0;
    text-align: center;
    color: #2c3e50;
}

QProgressBar::chunk {
    background-color: #3498db;
    border-radius: 3px;
}

QStatusBar {
    background-color: #ffffff;
    border-top: 1px solid #e0e0e0;
    color: #2c3e50;
}

QMenuBar {
    background-color: #ffffff;
    color: #2c3e50;
}

QMenu {
    background-color: #ffffff;
    border: 1px solid #d0d0d0;
    color: #2c3e50;
}

QMenu::item:selected {
    background-color: #3498db;
    color: white;
}

QTabWidget::pane {
    border: 1px solid #d0d0d0;
    background-color: #ffffff;
}

QTabBar::tab {
    background-color: #f0f0f0;
    border: 1px solid #d0d0d0;
    padding: 8px 16px;
    margin-right: 2px;
    color: #2c3e50;
}

QTabBar::tab:selected {
    background-color: #ffffff;
    border-bottom-color: #ffffff;
}

QPlainTextEdit {
    background-color: #ffffff;
    border: 1px solid #d0d0d0;
    color: #2c3e50;
    font-family: 'Monospace', 'Consolas', monospace;
}
"""


def main() -> int:
    """Función principal."""
    app = setup_application()
    
    # Crear y mostrar ventana principal
    window = MainWindow()
    window.show()
    
    # Ejecutar loop de eventos
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())