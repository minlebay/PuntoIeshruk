"""Settings dialog for hotkey configuration (PRD FR-11)."""

from __future__ import annotations

from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from puntoieshruk.failure_log import log_failure
from puntoieshruk.ports.config_store import ConfigStore
from puntoieshruk.ports.hotkey_listener import HotkeyListener

DEFAULT_HOTKEY = "Meta+Alt+C"


class SettingsDialog(QDialog):
    def __init__(
        self,
        config_store: ConfigStore,
        hotkey_listener: HotkeyListener,
    ) -> None:
        super().__init__()
        self._config_store = config_store
        self._hotkey_listener = hotkey_listener

        self.setWindowTitle("Settings")

        try:
            settings = config_store.load_settings()
        except Exception as error:
            log_failure("ui", error)
            settings = {}
        current_hotkey = settings.get("hotkey", DEFAULT_HOTKEY)

        layout = QVBoxLayout()

        layout.addWidget(QLabel("Hotkey:"))
        self._hotkey_edit = QKeySequenceEdit(QKeySequence(current_hotkey))
        self._hotkey_edit.setMaximumSequenceLength(1)
        layout.addWidget(self._hotkey_edit)

        button_layout = QHBoxLayout()
        button_layout.addStretch()

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)

        apply_btn = QPushButton("Apply")
        apply_btn.clicked.connect(self._on_apply)
        button_layout.addWidget(apply_btn)

        layout.addLayout(button_layout)
        self.setLayout(layout)

    def _on_apply(self) -> None:
        seq = self._hotkey_edit.keySequence()
        if seq.isEmpty():
            return

        combo = seq.toString(QKeySequence.PortableText)

        try:
            self._hotkey_listener.rebind(combo)
        except Exception as error:
            log_failure("ui", error)
            return

        try:
            settings = self._config_store.load_settings()
            settings["hotkey"] = combo
            self._config_store.save_settings(settings)
        except Exception as error:
            log_failure("ui", error)

        self.accept()
