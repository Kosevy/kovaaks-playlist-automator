import sys
import os

# Asegurar que el directorio raíz del proyecto esté en sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _set_windows_app_id() -> None:
    """Asocia un AppUserModelID explícito para icono y agrupación correcta en Windows."""
    if os.name != "nt":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Kosevy.KPA.Desktop")
    except Exception:
        pass


_set_windows_app_id()

from ui.app import KPAApp


def main():
    app = KPAApp()
    app.mainloop()


if __name__ == "__main__":
    main()
