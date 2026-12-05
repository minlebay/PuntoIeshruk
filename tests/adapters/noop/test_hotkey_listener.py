"""Tests for NoopHotkeyListener (Story 1.4, AC 2). Must never touch
pynput/subprocess and must never invoke the trigger callback — under
Wayland, nothing is listening, so pressing the configured hotkey combo is
genuinely a no-op, not a swallowed registration failure."""

from __future__ import annotations

from unittest.mock import MagicMock

from puntoieshruk.adapters.noop.hotkey_listener import NoopHotkeyListener


class TestNoopHotkeyListener:
    def test_start_does_not_raise_and_never_invokes_callback(self):
        on_trigger = MagicMock()

        NoopHotkeyListener().start("Meta+Alt+C", on_trigger)

        on_trigger.assert_not_called()

    def test_rebind_does_not_raise_and_never_invokes_callback(self):
        on_trigger = MagicMock()
        listener = NoopHotkeyListener()
        listener.start("Meta+Alt+C", on_trigger)

        listener.rebind("Meta+Alt+X")  # must not raise

        on_trigger.assert_not_called()
