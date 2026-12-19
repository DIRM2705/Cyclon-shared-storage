"""Configuración centralizada usando QSettings."""
from __future__ import annotations
import os
import configparser
from pathlib import Path
from typing import Any, Optional
from PySide6.QtCore import QSettings, QStandardPaths


class Settings:
    """Gestor de configuración multiplataforma usando QSettings."""
    
    # Organización y aplicación para QSettings
    ORG_NAME = "NubeSOII"
    APP_NAME = "NubeGUI"
    
    # Claves de configuración
    KEY_DNS_HOST = "dns/host"
    KEY_DNS_PORT = "dns/port"
    KEY_USER = "auth/user"
    KEY_TIMEOUT = "connections/timeout"
    KEY_MAX_WORKERS = "connections/max_workers"
    KEY_DEMO_MODE = "app/demo_mode"
    KEY_LAST_UPLOAD_DIR = "paths/last_upload_dir"
    KEY_LAST_DOWNLOAD_DIR = "paths/last_download_dir"
    KEY_WINDOW_GEOMETRY = "window/geometry"
    KEY_WINDOW_STATE = "window/state"
    KEY_SPLITTER_STATE = "window/splitter_state"
    KEY_AUTO_REFRESH = "app/auto_refresh"
    KEY_REFRESH_INTERVAL = "app/refresh_interval"
    KEY_SHOW_HIDDEN = "view/show_hidden"
    KEY_THEME = "appearance/theme"
    KEY_LANGUAGE = "appearance/language"
    
    # Valores por defecto
    DEFAULTS = {
        KEY_DNS_HOST: "localhost",
        KEY_DNS_PORT: "50051",
        KEY_USER: "usr1",
        KEY_TIMEOUT: "30.0",
        KEY_MAX_WORKERS: "4",
        KEY_DEMO_MODE: False,
        KEY_LAST_UPLOAD_DIR: str(Path.home()),
        KEY_LAST_DOWNLOAD_DIR: str(Path.home() / "Downloads"),
        KEY_AUTO_REFRESH: True,
        KEY_REFRESH_INTERVAL: 30,  # segundos
        KEY_SHOW_HIDDEN: False,
        KEY_THEME: "system",  # system, light, dark
        KEY_LANGUAGE: "es",
    }
    
    def __init__(self):
        self._settings = QSettings(self.ORG_NAME, self.APP_NAME)
        self._client_config = configparser.ConfigParser()
        self._load_client_config()
    
    def _load_client_config(self) -> None:
        """Carga client.config y .env para valores por defecto."""
        search_dirs = [Path.cwd(), Path(__file__).resolve().parents[2]]

        # Buscar client.config en directorio actual y raíz del proyecto
        for base in search_dirs:
            config_path = base / "client.config"
            if config_path.exists():
                self._client_config.read(config_path, encoding="utf-8")
                break

        # Cargar .env si existe
        for base in search_dirs:
            env_path = base / ".env"
            if env_path.exists():
                from dotenv import load_dotenv
                load_dotenv(env_path)
                break
    
    def get(self, key: str, default: Any = None) -> Any:
        """Obtiene un valor de configuración."""
        default_value = self.DEFAULTS.get(key, default)
        return self._settings.value(key, default_value)
    
    def set(self, key: str, value: Any) -> None:
        """Establece un valor de configuración."""
        self._settings.setValue(key, value)
    
    def get_dns_host(self) -> str:
        return self.get(self.KEY_DNS_HOST)
    
    def set_dns_host(self, host: str) -> None:
        self.set(self.KEY_DNS_HOST, host)
    
    def get_dns_port(self) -> int:
        return int(self.get(self.KEY_DNS_PORT))
    
    def set_dns_port(self, port: int) -> None:
        self.set(self.KEY_DNS_PORT, str(port))
    
    def get_user(self) -> str:
        return self.get(self.KEY_USER)
    
    def set_user(self, user: str) -> None:
        self.set(self.KEY_USER, user)
    
    def get_timeout(self) -> float:
        return float(self.get(self.KEY_TIMEOUT))
    
    def set_timeout(self, timeout: float) -> None:
        self.set(self.KEY_TIMEOUT, str(timeout))
    
    def get_max_workers(self) -> int:
        return int(self.get(self.KEY_MAX_WORKERS))
    
    def set_max_workers(self, workers: int) -> None:
        self.set(self.KEY_MAX_WORKERS, str(workers))
    
    @staticmethod
    def _to_bool(value: Any) -> bool:
        """Normaliza valores booleanos devueltos por QSettings."""
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            return value.strip().lower() in ("1", "true", "yes", "on")
        return bool(value)

    def get_demo_mode(self) -> bool:
        return self._to_bool(self.get(self.KEY_DEMO_MODE))

    def set_demo_mode(self, enabled: bool) -> None:
        self.set(self.KEY_DEMO_MODE, bool(enabled))
    
    def get_last_upload_dir(self) -> str:
        return self.get(self.KEY_LAST_UPLOAD_DIR)
    
    def set_last_upload_dir(self, path: str) -> None:
        self.set(self.KEY_LAST_UPLOAD_DIR, path)
    
    def get_last_download_dir(self) -> str:
        return self.get(self.KEY_LAST_DOWNLOAD_DIR)
    
    def set_last_download_dir(self, path: str) -> None:
        self.set(self.KEY_LAST_DOWNLOAD_DIR, path)
    
    def get_auto_refresh(self) -> bool:
        return self._to_bool(self.get(self.KEY_AUTO_REFRESH))

    def set_auto_refresh(self, enabled: bool) -> None:
        self.set(self.KEY_AUTO_REFRESH, bool(enabled))
    
    def get_refresh_interval(self) -> int:
        return int(self.get(self.KEY_REFRESH_INTERVAL))
    
    def set_refresh_interval(self, seconds: int) -> None:
        self.set(self.KEY_REFRESH_INTERVAL, seconds)
    
    def get_theme(self) -> str:
        return self.get(self.KEY_THEME)
    
    def set_theme(self, theme: str) -> None:
        self.set(self.KEY_THEME, theme)
    
    def save_window_geometry(self, geometry) -> None:
        self.set(self.KEY_WINDOW_GEOMETRY, geometry)
    
    def get_window_geometry(self):
        return self._settings.value(self.KEY_WINDOW_GEOMETRY)
    
    def save_window_state(self, state) -> None:
        self.set(self.KEY_WINDOW_STATE, state)
    
    def get_window_state(self):
        return self._settings.value(self.KEY_WINDOW_STATE)
    
    def save_splitter_state(self, state) -> None:
        self.set(self.KEY_SPLITTER_STATE, state)
    
    def get_splitter_state(self):
        return self._settings.value(self.KEY_SPLITTER_STATE)
    
    # Métodos para leer de client.config
    def get_client_config_value(self, section: str, key: str, fallback: Any = None) -> Any:
        """Lee un valor de client.config."""
        try:
            return self._client_config.get(section, key)
        except (configparser.NoSectionError, configparser.NoOptionError):
            return fallback
    
    def get_client_config_int(self, section: str, key: str, fallback: int = 0) -> int:
        try:
            return self._client_config.getint(section, key)
        except (configparser.NoSectionError, configparser.NoOptionError, ValueError):
            return fallback
    
    def get_client_config_float(self, section: str, key: str, fallback: float = 0.0) -> float:
        try:
            return self._client_config.getfloat(section, key)
        except (configparser.NoSectionError, configparser.NoOptionError, ValueError):
            return fallback


# Instancia global
settings = Settings()