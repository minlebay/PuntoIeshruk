"""X11 adapter for HotkeyListener — wraps pynput.keyboard.GlobalHotKeys."""

from __future__ import annotations

from typing import Callable

from pynput import keyboard

from puntoieshruk.ports.hotkey_listener import HotkeyListener

_MODIFIER_MAP = {
    "meta": "<cmd>",
    "super": "<cmd>",
    "ctrl": "<ctrl>",
    "control": "<ctrl>",
    "alt": "<alt>",
    "shift": "<shift>",
}


def _to_pynput_combo(combo: str) -> str:
    """Convert a Qt QKeySequence-style combo string (e.g. "Meta+Alt+C",
    Architecture AD-5) into pynput's GlobalHotKeys format (e.g.
    "<cmd>+<alt>+c")."""
    parts = [part.strip().lower() for part in combo.split("+")]
    return "+".join(_MODIFIER_MAP.get(part, part) for part in parts)


class X11HotkeyListener(HotkeyListener):
    def __init__(self) -> None:
        self._listener: keyboard.GlobalHotKeys | None = None
        self._on_trigger: Callable[[], None] | None = None

    def start(self, combo: str, on_trigger: Callable[[], None]) -> None:
        self._on_trigger = on_trigger
        self._start_listener(combo)

    def rebind(self, combo: str) -> None:
        if self._on_trigger is None:
            raise RuntimeError("rebind() called before start()")
        if self._listener is not None:
            self._listener.stop()
        self._start_listener(combo)

    def _start_listener(self, combo: str) -> None:
        pynput_combo = _to_pynput_combo(combo)
        assert self._on_trigger is not None
        self._listener = keyboard.GlobalHotKeys({pynput_combo: self._on_trigger})
        self._listener.start()
