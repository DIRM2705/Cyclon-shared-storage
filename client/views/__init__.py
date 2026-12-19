"""Views package."""
from client.views.main_window import MainWindow
from client.views.file_table_view import FileTableView
from client.views.transfer_widget import TransferWidget
from client.views.log_widget import LogWidget
from client.views.connection_dialog import ConnectionDialog

__all__ = [
    "MainWindow",
    "FileTableView",
    "TransferWidget",
    "LogWidget",
    "ConnectionDialog",
]