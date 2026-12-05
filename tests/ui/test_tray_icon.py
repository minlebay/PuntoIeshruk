"""Tests for TrayIcon (Story 2.1, AC 1).

Forces QT_QPA_PLATFORM=offscreen so this suite never requires a real
display connection. Confirms construction-level correctness only — whether
the icon is actually visible in a real KDE Plasma tray depends on the OS's
live tray protocol (D-Bus StatusNotifierItem), which `offscreen` doesn't
simulate; that's the Manual Verification Checklist's job, not this file's.
"""

from __future__ import annotations

import os
from unittest.mock import MagicMock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

import puntoieshruk.ui.tray_icon
from puntoieshruk.ui.tray_icon import ICON_PATH, TrayIcon


@pytest.fixture(scope="module")
def qapp():
    # Qt permits exactly one QApplication per process.
    return QApplication.instance() or QApplication([])


class TestIconAsset:
    def test_bundled_icon_file_exists(self):
        assert ICON_PATH.exists()

    def test_bundled_icon_loads_into_a_non_null_qicon(self, qapp):
        icon = QIcon(str(ICON_PATH))
        assert not icon.isNull()

    def test_bundled_icon_has_the_expected_dimensions(self, qapp):
        icon = QIcon(str(ICON_PATH))
        sizes = icon.availableSizes()
        assert sizes, "icon should expose at least one available size"
        assert all(size.width() == 64 and size.height() == 64 for size in sizes)


class TestTrayIcon:
    def test_construction_does_not_raise(self, qapp):
        TrayIcon()  # must not raise

    def test_show_does_not_raise(self, qapp):
        TrayIcon().show()  # must not raise

    def test_icon_is_set_after_construction(self, qapp):
        tray_icon = TrayIcon()
        assert not tray_icon.tray.icon().isNull()

    def test_is_visible_after_show(self, qapp):
        tray_icon = TrayIcon()
        tray_icon.show()
        assert tray_icon.tray.isVisible()

    def test_missing_icon_is_logged(self, qapp, monkeypatch, tmp_path):
        log_failure = MagicMock()
        monkeypatch.setattr(puntoieshruk.ui.tray_icon, "log_failure", log_failure)
        monkeypatch.setattr(puntoieshruk.ui.tray_icon, "ICON_PATH", tmp_path / "missing.png")

        TrayIcon()

        log_failure.assert_called_once()
        assert log_failure.call_args[0][0] == "ui"

    def test_unavailable_system_tray_is_logged(self, qapp, monkeypatch):
        log_failure = MagicMock()
        monkeypatch.setattr(puntoieshruk.ui.tray_icon, "log_failure", log_failure)
        monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: False))

        TrayIcon().show()

        log_failure.assert_called_once()
        assert log_failure.call_args[0][0] == "ui"


class TestContextMenu:
    def test_context_menu_is_set(self, qapp):
        tray_icon = TrayIcon()
        assert tray_icon.tray.contextMenu() is not None

    def test_context_menu_has_three_actions(self, qapp):
        tray_icon = TrayIcon()
        actions = tray_icon.tray.contextMenu().actions()
        assert len(actions) == 3

    def test_first_action_is_settings(self, qapp):
        tray_icon = TrayIcon()
        actions = tray_icon.tray.contextMenu().actions()
        assert actions[0].text() == "Settings"
        assert actions[0].isEnabled()

    def test_settings_action_is_public_attribute(self, qapp):
        tray_icon = TrayIcon()
        assert hasattr(tray_icon, "settings_action")
        assert tray_icon.settings_action.text() == "Settings"

    def test_second_action_is_version_label(self, qapp):
        tray_icon = TrayIcon()
        actions = tray_icon.tray.contextMenu().actions()
        assert actions[1].text().startswith("v")
        assert not actions[1].isEnabled()

    def test_version_reads_from_package_metadata(self, qapp):
        import importlib.metadata
        expected_version = importlib.metadata.version("puntoieshruk")
        tray_icon = TrayIcon()
        actions = tray_icon.tray.contextMenu().actions()
        assert actions[1].text() == f"v{expected_version}"

    def test_version_fallback_when_not_installed(self, qapp, monkeypatch):
        import importlib.metadata
        monkeypatch.setattr(
            puntoieshruk.ui.tray_icon,
            "_get_version",
            lambda: "dev",
        )
        tray_icon = TrayIcon()
        actions = tray_icon.tray.contextMenu().actions()
        assert actions[1].text() == "vdev"

    def test_third_action_is_quit(self, qapp):
        tray_icon = TrayIcon()
        actions = tray_icon.tray.contextMenu().actions()
        assert actions[2].text() == "Quit"
        assert actions[2].isEnabled()

    def test_quit_action_calls_application_quit(self, qapp, monkeypatch):
        quit_called = []
        monkeypatch.setattr(QApplication, "quit", lambda: quit_called.append(True))
        tray_icon = TrayIcon()
        actions = tray_icon.tray.contextMenu().actions()
        actions[2].trigger()
        assert quit_called
