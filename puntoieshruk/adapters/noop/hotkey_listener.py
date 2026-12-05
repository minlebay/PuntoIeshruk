"""No-op adapter for HotkeyListener — wired instead of X11HotkeyListener
when the session isn't confirmed X11 (Architecture AD-4).

Never touches pynput: its global-hotkey backend is X11-specific and not
reliably usable under Wayland. Under this adapter, nothing is ever
listening — pressing the configured combo genuinely does nothing, rather
than attempting registration and swallowing a failure (Story 1.4 AC 2)."""

from __future__ import annotations

from typing import Callable

from puntoieshruk.ports.hotkey_listener import HotkeyListener


class NoopHotkeyListener(HotkeyListener):
    def start(self, combo: str, on_trigger: Callable[[], None]) -> None:
        pass

    def rebind(self, combo: str) -> None:
        pass
