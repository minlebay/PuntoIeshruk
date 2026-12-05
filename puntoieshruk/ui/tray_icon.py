"""System tray icon and context menu (PRD FR-8, FR-10).

Not a port — Architecture AD-2 fixes the port set at five OS-facing
capabilities, none of which is the tray icon. `ui/` is orchestrated
directly by `app.py` (Architecture Spine's UI -> APP diagram edge), never
through a port interface.
"""

from __future__ import annotations

import importlib.metadata
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from puntoieshruk.failure_log import log_failure

ICON_PATH = Path(__file__).resolve().parent / "resources" / "icon.png"


def _get_version() -> str:
    try:
        return importlib.metadata.version("puntoieshruk")
    except importlib.metadata.PackageNotFoundError:
        return "dev"


class TrayIcon:
    def __init__(self) -> None:
        icon = QIcon(str(ICON_PATH))
        if icon.isNull():
            log_failure("ui", RuntimeError(f"tray icon failed to load from {ICON_PATH}"))
        self.tray = QSystemTrayIcon(icon)

        menu = QMenu()
        self.settings_action = menu.addAction("Settings")

        version_action = menu.addAction(f"v{_get_version()}")
        version_action.setEnabled(False)

        quit_action = menu.addAction("Quit")
        quit_action.triggered.connect(QApplication.quit)

        self.tray.setContextMenu(menu)

    def show(self) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            log_failure("ui", RuntimeError("system tray is not available on this session"))
        self.tray.show()
