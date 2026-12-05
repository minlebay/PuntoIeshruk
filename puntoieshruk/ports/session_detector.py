"""SessionDetector port (Architecture AD-2, AD-4)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from enum import Enum, auto


class SessionType(Enum):
    """Whether the active desktop session is X11 or Wayland (PRD Glossary).

    Strict binary — any session that isn't confirmed X11 is WAYLAND for
    gating purposes (Architecture AD-4): the only question this answers is
    "is it safe to wire the real X11 adapters," not "identify every
    possible session type."
    """

    X11 = auto()
    WAYLAND = auto()


class SessionDetector(ABC):
    """Detects the active session type once at startup (PRD FR-5).

    `app.py` calls `detect()` exactly once and uses the result to choose
    between the real X11 adapters and the no-op adapter set (Architecture
    AD-4) — no other code branches on session type.
    """

    @abstractmethod
    def detect(self) -> SessionType:
        raise NotImplementedError
