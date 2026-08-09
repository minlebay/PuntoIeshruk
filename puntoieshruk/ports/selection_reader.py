"""SelectionReader port (Architecture AD-2)."""

from __future__ import annotations

from abc import ABC, abstractmethod


class SelectionReader(ABC):
    """Reads the current PRIMARY selection (PRD Glossary).

    Returns None when there is no active selection (Architecture AD-10) —
    never an empty string. Implementations raise on adapter failure
    (missing binary, timeout, non-text content); callers must not treat a
    raised exception the same as "nothing selected".
    """

    @abstractmethod
    def read(self) -> str | None:
        raise NotImplementedError
