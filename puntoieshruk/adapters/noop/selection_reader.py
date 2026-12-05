"""No-op adapter for SelectionReader — wired instead of X11SelectionReader
when the session isn't confirmed X11 (Architecture AD-4)."""

from __future__ import annotations

from puntoieshruk.ports.selection_reader import SelectionReader


class NoopSelectionReader(SelectionReader):
    def read(self) -> str | None:
        return None
