"""Orchestrator wiring for PuntoIeshruk.

Story 1.1 scope: X11-only, no session detection yet — Story 1.4 adds the
SessionDetector gate around this same wiring; building it now would be
work Story 1.4 has to touch again as forward-guessing (see the story's
Task 6 note).
"""

from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Callable

from puntoieshruk.adapters.local.config_store import LocalConfigStore
from puntoieshruk.adapters.x11.hotkey_listener import X11HotkeyListener
from puntoieshruk.adapters.x11.selection_reader import X11SelectionReader
from puntoieshruk.adapters.x11.text_injector import X11TextInjector
from puntoieshruk.core.conversion import SubstitutionTable, convert_text
from puntoieshruk.ports.selection_reader import SelectionReader
from puntoieshruk.ports.text_injector import TextInjector

_TABLES_DIR = Path(__file__).resolve().parent / "tables"
# Matches PRD FR-11's chosen default (checked conflict-free against the
# user's live KDE global shortcuts) — Settings-driven configuration of this
# value is Story 2.5's scope, not this story's.
_DEFAULT_HOTKEY = "Meta+Alt+C"
_DEFAULT_TABLE_PAIR = "ru-en"


def on_hotkey_triggered(
    selection_reader: SelectionReader,
    text_injector: TextInjector,
    table: SubstitutionTable,
) -> None:
    """The hotkey callback: read the current selection, convert it, inject
    it back. No-ops if nothing is selected (AC 4)."""
    selected_text = selection_reader.read()
    if selected_text is None:
        return
    converted_text = convert_text(selected_text, table)
    text_injector.inject(converted_text)


def make_guarded_trigger(
    selection_reader: SelectionReader,
    text_injector: TextInjector,
    table: SubstitutionTable,
    lock: threading.Lock,
) -> Callable[[], None]:
    """Wrap on_hotkey_triggered with the two safety nets a raw pynput
    callback needs: a re-entrancy guard (so an overlapping hotkey press
    can't race concurrent setxkbmap/xdotool calls with the one already in
    flight) and an exception catch (so one failed conversion doesn't kill
    the listener thread forever). Both are silent, matching the PRD's
    no-feedback stance (NFR6); Story 1.5 adds structured logging for the
    caught-exception path — this catch exists now to satisfy Architecture
    AD-7 ("core/adapter exceptions are caught by app.py"), which the
    Dev Notes already committed to.
    """

    def _on_trigger() -> None:
        if not lock.acquire(blocking=False):
            # Already mid-conversion from a previous press — drop this one
            # rather than queue or interleave.
            return
        try:
            on_hotkey_triggered(selection_reader, text_injector, table)
        except Exception:
            pass
        finally:
            lock.release()

    return _on_trigger


def main() -> None:
    selection_reader = X11SelectionReader()
    text_injector = X11TextInjector()
    config_store = LocalConfigStore(_TABLES_DIR)
    hotkey_listener = X11HotkeyListener()

    # Substitution Tables load once at startup, no hot-reload (Architecture
    # AD-6) — reloaded only on process restart.
    table = config_store.load_substitution_table(_DEFAULT_TABLE_PAIR)

    trigger_lock = threading.Lock()
    on_trigger = make_guarded_trigger(selection_reader, text_injector, table, trigger_lock)

    hotkey_listener.start(_DEFAULT_HOTKEY, on_trigger)

    # No tray/Qt event loop yet (Epic 2's scope) — block the main thread so
    # the pynput listener thread keeps running.
    while True:
        time.sleep(3600)


if __name__ == "__main__":
    main()
