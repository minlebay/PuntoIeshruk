"""HotkeyListener port (Architecture AD-2, AD-5)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Callable


class HotkeyListener(ABC):
    """Listens for a global hotkey and invokes a callback when it fires.

    `rebind` is part of the contract from day one (Architecture AD-5) even
    though nothing calls it until Story 2.5's Settings integration —
    retrofitting it later would mean touching every implementation again.
    """

    @abstractmethod
    def start(self, combo: str, on_trigger: Callable[[], None]) -> None:
        raise NotImplementedError

    @abstractmethod
    def rebind(self, combo: str) -> None:
        raise NotImplementedError
