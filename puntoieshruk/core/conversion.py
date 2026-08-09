"""Pure conversion engine: direction detection + Substitution Table
character mapping.

No OS, GUI, or subprocess imports here — Architecture AD-1 keeps this
module testable without a display server, and forbids it from ever
knowing about X11/Wayland/Qt.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto

# Cyrillic Unicode block. Used only to decide overall conversion direction
# (PRD FR-2) — never to judge individual characters as "valid" or not
# (Architecture AD-8: no dictionary/word-validity checks, ever).
_CYRILLIC_BLOCK = range(0x0400, 0x0500)


class Script(Enum):
    """Which alphabet a selection is being converted FROM, for direction
    detection (PRD FR-2, Architecture AD-8)."""

    LATIN = auto()
    CYRILLIC = auto()


def detect_direction(text: str) -> Script:
    """Mechanically determine conversion direction: if `text` contains any
    Cyrillic-block character, treat it as Cyrillic input (to be converted
    to Latin); otherwise treat it as Latin input (to be converted to
    Cyrillic).

    Purely mechanical — never a linguistic judgment call (Architecture
    AD-8). An empty or all-neutral (digits/punctuation-only) string
    defaults to LATIN, which is harmless since there is nothing to convert
    either way.
    """
    for char in text:
        if ord(char) in _CYRILLIC_BLOCK:
            return Script.CYRILLIC
    return Script.LATIN


@dataclass(frozen=True)
class SubstitutionTable:
    """A configurable, keymap-based character mapping between two
    alphabet/layout pairs (PRD Glossary term). Two explicit directional
    maps — never one map inverted at runtime (Architecture AD-6)."""

    name: str
    latin_to_cyrillic: dict[str, str]
    cyrillic_to_latin: dict[str, str]


def convert_text(text: str, table: SubstitutionTable) -> str:
    """Convert `text` character by character using `table`, in the
    direction returned by detect_direction().

    A character not present as a key in the chosen map passes through
    unchanged. This naturally handles digits, spaces, and any punctuation
    that isn't part of the keyboard-position mapping, without needing a
    separate "is this character convertible" classification that could
    drift out of sync with the table's actual contents.

    This story (1.1) only exercises the single-script case end to end, but
    nothing here assumes single-script input — Story 1.3 can call this same
    function once per Segment without any change to this function.
    """
    direction = detect_direction(text)
    mapping = (
        table.latin_to_cyrillic if direction is Script.LATIN else table.cyrillic_to_latin
    )
    return "".join(mapping.get(char, char) for char in text)
