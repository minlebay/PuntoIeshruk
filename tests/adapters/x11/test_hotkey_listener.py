"""Tests for X11HotkeyListener, with pynput.keyboard.GlobalHotKeys mocked —
no real global hotkey grab needed to verify combo-string translation and
rebind wiring."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from puntoieshruk.adapters.x11.hotkey_listener import X11HotkeyListener, _to_pynput_combo


class TestComboTranslation:
    def test_translates_default_hotkey_to_pynput_format(self):
        assert _to_pynput_combo("Meta+Alt+C") == "<cmd>+<alt>+c"

    def test_translates_ctrl_and_shift(self):
        assert _to_pynput_combo("Ctrl+Shift+A") == "<ctrl>+<shift>+a"

    def test_lowercases_and_strips_whitespace(self):
        assert _to_pynput_combo(" Meta + Alt + C ") == "<cmd>+<alt>+c"


class TestX11HotkeyListener:
    def test_start_registers_combo_and_starts_listener(self):
        with patch("puntoieshruk.adapters.x11.hotkey_listener.keyboard") as mock_keyboard:
            mock_global_hotkeys = MagicMock()
            mock_keyboard.GlobalHotKeys.return_value = mock_global_hotkeys

            on_trigger = MagicMock()
            listener = X11HotkeyListener()
            listener.start("Meta+Alt+C", on_trigger)

            mock_keyboard.GlobalHotKeys.assert_called_once_with({"<cmd>+<alt>+c": on_trigger})
            mock_global_hotkeys.start.assert_called_once()

    def test_rebind_stops_old_listener_and_starts_new_one_with_same_callback(self):
        with patch("puntoieshruk.adapters.x11.hotkey_listener.keyboard") as mock_keyboard:
            first_listener = MagicMock()
            second_listener = MagicMock()
            mock_keyboard.GlobalHotKeys.side_effect = [first_listener, second_listener]

            on_trigger = MagicMock()
            listener = X11HotkeyListener()
            listener.start("Meta+Alt+C", on_trigger)
            listener.rebind("Ctrl+Shift+X")

            first_listener.stop.assert_called_once()
            mock_keyboard.GlobalHotKeys.assert_called_with({"<ctrl>+<shift>+x": on_trigger})
            second_listener.start.assert_called_once()

    def test_rebind_before_start_raises(self):
        listener = X11HotkeyListener()
        with pytest.raises(RuntimeError):
            listener.rebind("Meta+Alt+C")
