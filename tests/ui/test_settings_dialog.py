"""Tests for SettingsDialog — uses QT_QPA_PLATFORM=offscreen and mocked
ConfigStore/HotkeyListener, no real file I/O or X11."""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from unittest.mock import MagicMock

import pytest
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication

from puntoieshruk.ui.settings_dialog import SettingsDialog


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def mock_config_store():
    store = MagicMock()
    store.load_settings.return_value = {"hotkey": "Meta+Alt+C"}
    return store


@pytest.fixture
def mock_hotkey_listener():
    return MagicMock()


@pytest.fixture
def dialog(qapp, mock_config_store, mock_hotkey_listener):
    return SettingsDialog(mock_config_store, mock_hotkey_listener)


class TestSettingsDialogConstruction:
    def test_shows_current_hotkey(self, dialog):
        seq = dialog._hotkey_edit.keySequence()
        assert seq.toString(QKeySequence.PortableText) == "Meta+Alt+C"

    def test_shows_default_when_no_settings(self, qapp, mock_hotkey_listener):
        store = MagicMock()
        store.load_settings.return_value = {}
        dlg = SettingsDialog(store, mock_hotkey_listener)
        seq = dlg._hotkey_edit.keySequence()
        assert seq.toString(QKeySequence.PortableText) == "Meta+Alt+C"

    def test_shows_default_when_load_settings_fails(self, qapp, mock_hotkey_listener, monkeypatch):
        monkeypatch.setattr(
            "puntoieshruk.ui.settings_dialog.log_failure",
            lambda component, error: None,
        )
        store = MagicMock()
        store.load_settings.side_effect = Exception("corrupt json")
        dlg = SettingsDialog(store, mock_hotkey_listener)
        seq = dlg._hotkey_edit.keySequence()
        assert seq.toString(QKeySequence.PortableText) == "Meta+Alt+C"

    def test_window_title(self, dialog):
        assert dialog.windowTitle() == "Settings"

    def test_max_sequence_length_is_one(self, dialog):
        assert dialog._hotkey_edit.maximumSequenceLength() == 1


class TestApplyButton:
    def test_apply_rebinds_then_saves(self, dialog, mock_config_store, mock_hotkey_listener):
        new_seq = QKeySequence("Ctrl+Alt+K")
        dialog._hotkey_edit.setKeySequence(new_seq)
        dialog._on_apply()

        mock_hotkey_listener.rebind.assert_called_once_with("Ctrl+Alt+K")

        mock_config_store.save_settings.assert_called_once()
        saved = mock_config_store.save_settings.call_args[0][0]
        assert saved["hotkey"] == "Ctrl+Alt+K"

    def test_apply_preserves_other_settings(self, qapp, mock_hotkey_listener):
        store = MagicMock()
        store.load_settings.return_value = {"hotkey": "Meta+Alt+C", "autostart": True}
        dlg = SettingsDialog(store, mock_hotkey_listener)

        new_seq = QKeySequence("Ctrl+Shift+X")
        dlg._hotkey_edit.setKeySequence(new_seq)
        dlg._on_apply()

        saved = store.save_settings.call_args[0][0]
        assert saved["hotkey"] == "Ctrl+Shift+X"
        assert saved["autostart"] is True

    def test_empty_hotkey_rejected(self, dialog, mock_config_store, mock_hotkey_listener):
        dialog._hotkey_edit.setKeySequence(QKeySequence())
        dialog._on_apply()
        mock_config_store.save_settings.assert_not_called()
        mock_hotkey_listener.rebind.assert_not_called()


class TestErrorHandling:
    def test_rebind_failure_logged_and_save_skipped(self, dialog, mock_config_store, mock_hotkey_listener, monkeypatch):
        log_calls = []
        monkeypatch.setattr(
            "puntoieshruk.ui.settings_dialog.log_failure",
            lambda component, error: log_calls.append((component, error)),
        )
        mock_hotkey_listener.rebind.side_effect = RuntimeError("pynput error")

        new_seq = QKeySequence("Ctrl+Alt+K")
        dialog._hotkey_edit.setKeySequence(new_seq)
        dialog._on_apply()

        assert len(log_calls) == 1
        assert log_calls[0][0] == "ui"
        assert isinstance(log_calls[0][1], RuntimeError)
        mock_config_store.save_settings.assert_not_called()

    def test_save_failure_logged_after_successful_rebind(self, dialog, mock_config_store, mock_hotkey_listener, monkeypatch):
        log_calls = []
        monkeypatch.setattr(
            "puntoieshruk.ui.settings_dialog.log_failure",
            lambda component, error: log_calls.append((component, error)),
        )
        mock_config_store.save_settings.side_effect = OSError("disk full")

        new_seq = QKeySequence("Ctrl+Alt+K")
        dialog._hotkey_edit.setKeySequence(new_seq)
        dialog._on_apply()

        mock_hotkey_listener.rebind.assert_called_once_with("Ctrl+Alt+K")
        assert len(log_calls) == 1
        assert log_calls[0][0] == "ui"
        assert isinstance(log_calls[0][1], OSError)


class TestCancelButton:
    def test_cancel_does_not_save(self, dialog, mock_config_store, mock_hotkey_listener):
        dialog.reject()
        mock_config_store.save_settings.assert_not_called()
        mock_hotkey_listener.rebind.assert_not_called()
