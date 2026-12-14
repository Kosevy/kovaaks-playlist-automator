import sys
import json
import os
from typing import Dict, Any

from core.i18n import detect_system_language

DEFAULT_STEAM_PLAYLIST_PATH = r"C:\Program Files (x86)\Steam\steamapps\common\FPSAimTrainer\FPSAimTrainer\Saved\SaveGames\Playlists"


def get_app_base_dir() -> str:
    """
    Retorna el directorio base de la aplicación.
    - Si se ejecuta como ejecutable congelado (PyInstaller): carpeta donde reside el .exe.
    - Si se ejecuta en desarrollo / código fuente: directorio raíz del proyecto.
    """
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_resource_path(relative_path: str) -> str:
    """
    Resuelve rutas a activos empaquetados (iconos, imágenes) tanto en desarrollo
    como en ejecutables PyInstaller (--onedir con sys._MEIPASS).
    """
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidate = os.path.join(meipass, relative_path)
            if os.path.exists(candidate):
                return candidate
    return os.path.join(get_app_base_dir(), relative_path)


def get_user_data_dir() -> str:
    """
    Determina la carpeta de datos persistentes del usuario (config.json y caché EVXL):
    - En modo portátil (.portable o config.json junto al .exe): usa get_app_base_dir().
    - En instalación Windows estándar: usa %APPDATA%\\KPA.
    - En desarrollo: usa la raíz del proyecto.
    """
    if getattr(sys, "frozen", False):
        base = get_app_base_dir()
        if os.path.isfile(os.path.join(base, ".portable")) or os.path.isfile(os.path.join(base, "config.json")):
            return base
        appdata = os.environ.get("APPDATA")
        if appdata:
            data_dir = os.path.join(appdata, "KPA")
            try:
                os.makedirs(data_dir, exist_ok=True)
                return data_dir
            except Exception:
                return base
        return base
    return get_app_base_dir()


CONFIG_FILE_NAME = os.path.join(get_user_data_dir(), "config.json")

DEFAULT_CONFIG: Dict[str, Any] = {
    "steam_input": "",
    "benchmark_input": "",
    "playlist_dir": DEFAULT_STEAM_PLAYLIST_PATH if os.path.isdir(DEFAULT_STEAM_PLAYLIST_PATH) else "",
    "playlist_name": "improve-weaknesses",
    "language": detect_system_language(),
    "monitor_enabled": True,
    "auto_copy_sens": True,
    "preferred_copy_format": "cm360",
    "notify_early_transition": True,
    "auto_close_overlay": False,
    "auto_close_seconds": 8,
    "overlay_corner": "top_right",
    "overlay_monitor": 0,
    "overlay_remember_drag": True,
    "overlay_custom_x": None,
    "overlay_custom_y": None
}


class ConfigManager:
    """Manages application configuration loading and persistence."""

    def __init__(self, config_path: str = CONFIG_FILE_NAME):
        self.config_path = config_path

    def load_config(self) -> Dict[str, Any]:
        """Loads configuration from config.json. Falls back to defaults if not found or corrupted."""
        config = DEFAULT_CONFIG.copy()
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        config.update(data)
            except Exception:
                # If reading fails, keep defaults
                pass
        return config

    def save_config(self, config_data: Dict[str, Any]) -> None:
        """Saves configuration data into config.json."""
        try:
            parent_dir = os.path.dirname(os.path.abspath(self.config_path))
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(config_data, f, indent=4, ensure_ascii=False)
        except Exception as e:
            # Handle potential filesystem write errors
            raise IOError(f"Error al guardar {self.config_path}: {e}")

