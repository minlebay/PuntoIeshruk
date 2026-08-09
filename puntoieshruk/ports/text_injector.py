"""TextInjector port (Architecture AD-2)."""

from __future__ import annotations

from abc import ABC, abstractmethod


class TextInjector(ABC):
    """Writes text into the currently focused application, replacing the
    selection that was just read.

    Must never read from or write to CLIPBOARD, in either direction
    (Architecture AD-3, PRD FR-4). Raises on failure (Architecture AD-10).
    """

    @abstractmethod
    def inject(self, text: str) -> None:
        raise NotImplementedError
