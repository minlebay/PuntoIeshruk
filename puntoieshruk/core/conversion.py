"""Pure conversion engine: script segmentation + Substitution Table
character mapping.

No OS, GUI, or subprocess imports here — Architecture AD-1 keeps this
module testable without a display server, and forbids it from ever
knowing about X11/Wayland/Qt.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Callable


class Script(Enum):
    """Which script a character or Segment belongs to (PRD Glossary,
    Architecture AD-8)."""

    LATIN = auto()
    CYRILLIC = auto()
    NEUTRAL = auto()


@dataclass(frozen=True)
class SubstitutionTable:
    """A configurable, keymap-based character mapping between two
    alphabet/layout pairs (PRD Glossary term). Two explicit directional
    maps — never one map inverted at runtime (Architecture AD-6)."""

    name: str
    latin_to_cyrillic: dict[str, str]
    cyrillic_to_latin: dict[str, str]


def segment_by_script(
    text: str, classify: Callable[[str], Script]
) -> list[tuple[Script, str]]:
    """Split `text` into contiguous runs sharing one script, per
    `classify`. Generic run-length segmentation shared by two call sites
    with two different classifiers: conversion (table-membership-aware,
    see `segment_for_conversion`) and X11 injection (simple Unicode-block,
    see `adapters/x11/text_injector.py`) — same merge algorithm, different
    notion of "script".

    Neutral characters never start a Segment on their own (Architecture
    AD-8, PRD FR-3):
    - A neutral run between two *differing*-script segments attaches
      forward, to the segment that follows it.
    - A neutral run between two *same*-script segments does not split
      them — they coalesce into a single segment.
    - A trailing neutral run (nothing follows) attaches to the last
      segment.
    - An all-neutral string (no script-bearing character at all) produces
      a single NEUTRAL segment.
    """
    if not text:
        return []

    segments: list[tuple[Script, str]] = []
    current_script: Script | None = None
    current_chars: list[str] = []
    pending_neutral: list[str] = []

    for char in text:
        script = classify(char)
        if script is Script.NEUTRAL:
            pending_neutral.append(char)
            continue
        if current_script is None:
            current_script = script
        elif script != current_script:
            segments.append((current_script, "".join(current_chars)))
            current_chars = []
            current_script = script
        # Same script as the currently-open segment (or a segment just
        # started) — the pending neutral run joins it, not a new segment.
        current_chars.extend(pending_neutral)
        pending_neutral = []
        current_chars.append(char)

    if current_chars:
        current_chars.extend(pending_neutral)
        # current_chars is only ever populated after current_script is set
        # (see the loop above), so this is always non-None here.
        assert current_script is not None
        segments.append((current_script, "".join(current_chars)))
    elif pending_neutral:
        segments.append((Script.NEUTRAL, "".join(pending_neutral)))

    return segments


def segment_for_conversion(
    text: str, table: SubstitutionTable
) -> list[tuple[Script, str]]:
    """Segment `text` by script for conversion purposes — script is
    determined by Substitution Table key membership, not a Unicode/alpha
    check, so punctuation-position keys (e.g. '[' -> 'х') are correctly
    treated as script-bearing (PRD FR-3, Architecture AD-8)."""

    def classify(char: str) -> Script:
        if char in table.latin_to_cyrillic:
            return Script.LATIN
        if char in table.cyrillic_to_latin:
            return Script.CYRILLIC
        return Script.NEUTRAL

    return segment_by_script(text, classify)


def convert_text(text: str, table: SubstitutionTable) -> str:
    """Convert `text` using `table`, converting each script-Segment
    independently according to its own script (PRD FR-3, Story 1.3) — a
    selection mixing Latin and Cyrillic segments converts each part on its
    own terms in one operation, not the whole string flipped one way.

    A character not present as a key in the chosen map passes through
    unchanged. This naturally handles digits, spaces, and any punctuation
    that isn't part of the keyboard-position mapping, without needing a
    separate "is this character convertible" classification that could
    drift out of sync with the table's actual contents.

    No dictionary/word-validity check is ever applied — correctly-typed
    Latin fragments (e.g. file paths, commands) adjacent to Cyrillic text
    are converted along with the rest; mangling is an accepted trade-off
    (PRD Non-Goals), not a defect.
    """
    converted_parts: list[str] = []
    for script, segment_text in segment_for_conversion(text, table):
        if script is Script.NEUTRAL:
            converted_parts.append(segment_text)
            continue
        mapping = (
            table.latin_to_cyrillic if script is Script.LATIN else table.cyrillic_to_latin
        )
        converted_parts.append("".join(mapping.get(char, char) for char in segment_text))
    return "".join(converted_parts)
