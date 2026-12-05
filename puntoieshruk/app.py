"""Orchestrator wiring for PuntoIeshruk.

Session-gated wiring (Architecture AD-4): SessionDetector is consulted
exactly once in main(), and its result picks one of two adapter sets for
SelectionReader/TextInjector/HotkeyListener via select_io_adapters().
SessionType.WAYLAND wiring is a safe no-op — real Wayland *support* (vs.
safe inaction) remains out of scope (PRD §5 Non-Goals).

Qt owns the main thread's event loop (Story 2.1) — the pynput hotkey
listener runs on its own independent background thread regardless.
"""

from __future__ import annotations

import os
import sys
import threading
from pathlib import Path
from typing import Callable

from PySide6.QtWidgets import QApplication

from puntoieshruk.adapters.local.config_store import LocalConfigStore
from puntoieshruk.adapters.noop.hotkey_listener import NoopHotkeyListener
from puntoieshruk.adapters.noop.selection_reader import NoopSelectionReader
from puntoieshruk.adapters.noop.text_injector import NoopTextInjector
from puntoieshruk.adapters.x11.hotkey_listener import X11HotkeyListener
from puntoieshruk.adapters.x11.selection_reader import X11SelectionReader
from puntoieshruk.adapters.x11.session_detector import X11SessionDetector
from puntoieshruk.adapters.x11.text_injector import X11TextInjector
from puntoieshruk.core.conversion import SubstitutionTable, convert_text
from puntoieshruk.failure_log import log_failure
from puntoieshruk.ports.hotkey_listener import HotkeyListener
from puntoieshruk.ports.selection_reader import SelectionReader
from puntoieshruk.ports.session_detector import SessionType
from puntoieshruk.ports.text_injector import TextInjector
from puntoieshruk.ui.settings_dialog import DEFAULT_HOTKEY, SettingsDialog
from puntoieshruk.ui.tray_icon import TrayIcon

_TABLES_DIR = Path(__file__).resolve().parent / "tables"
_DEFAULT_TABLE_PAIR = "ru-en"


def on_hotkey_triggered(
    selection_reader: SelectionReader,
    text_injector: TextInjector,
    table: SubstitutionTable,
) -> None:
    """The hotkey callback: read the current selection, convert it, inject
    it back. No-ops if nothing is selected (AC 4). Three separate catch
    boundaries (Architecture AD-7) so a failure is attributed to exactly
    the component that raised it — each returns immediately, no further
    step is attempted after a failure (Story 1.5)."""
    try:
        selected_text = selection_reader.read()
    except Exception as error:
        log_failure("selection_reader", error)
        return
    if selected_text is None:
        return
    try:
        converted_text = convert_text(selected_text, table)
    except Exception as error:
        log_failure("core", error)
        return
    try:
        text_injector.inject(converted_text)
    except Exception as error:
        log_failure("text_injector", error)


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
    no-feedback stance (NFR6). on_hotkey_triggered's own three catch
    boundaries (Story 1.5) should swallow every known failure mode, so
    this outer catch is now a last-resort backstop for genuinely
    unforeseen failures — it still logs, under component "app".
    """

    def _on_trigger() -> None:
        if not lock.acquire(blocking=False):
            # Already mid-conversion from a previous press — drop this one
            # rather than queue or interleave.
            return
        try:
            on_hotkey_triggered(selection_reader, text_injector, table)
        except Exception as error:
            log_failure("app", error)
        finally:
            lock.release()

    return _on_trigger


def select_io_adapters(
    session_type: SessionType,
) -> tuple[SelectionReader, TextInjector, HotkeyListener]:
    """The one wiring decision Architecture AD-4 allows: the real X11
    adapters for a confirmed X11 session, the no-op adapter set otherwise
    (AC 2, AC 3). ConfigStore is deliberately not part of this decision —
    AD-4 only gates these three ports."""
    if session_type is SessionType.X11:
        return X11SelectionReader(), X11TextInjector(), X11HotkeyListener()
    return NoopSelectionReader(), NoopTextInjector(), NoopHotkeyListener()


def _resolve_config_dir() -> Path:
    config_home = os.environ.get("XDG_CONFIG_HOME")
    base = Path(config_home) if config_home else Path.home() / ".config"
    return base / "puntoieshruk"


def main() -> None:
    # Qt permits exactly one QApplication per process — instance() reuse
    # matches the same singleton-safety pattern the test suite's own qapp
    # fixture already uses for the identical constraint.
    qt_app = QApplication.instance() or QApplication(sys.argv)

    session_type = X11SessionDetector().detect()
    selection_reader, text_injector, hotkey_listener = select_io_adapters(session_type)

    # ConfigStore is not session-gated (Architecture AD-4) — stays wired
    # unconditionally regardless of session type.
    config_dir = _resolve_config_dir()
    config_store = LocalConfigStore(_TABLES_DIR, config_dir)

    # Substitution Tables load once at startup, no hot-reload (Architecture
    # AD-6) — reloaded only on process restart.
    table = config_store.load_substitution_table(_DEFAULT_TABLE_PAIR)

    try:
        saved_settings = config_store.load_settings()
    except Exception as error:
        log_failure("config_store", error)
        saved_settings = {}
    hotkey = saved_settings.get("hotkey", DEFAULT_HOTKEY)

    trigger_lock = threading.Lock()
    on_trigger = make_guarded_trigger(selection_reader, text_injector, table, trigger_lock)

    hotkey_listener.start(hotkey, on_trigger)

    tray_icon = TrayIcon()

    def open_settings() -> None:
        SettingsDialog(config_store, hotkey_listener).exec()

    tray_icon.settings_action.triggered.connect(open_settings)
    tray_icon.show()

    sys.exit(qt_app.exec())


if __name__ == "__main__":
    main()
