"""Tests for the app.py orchestration logic (the hotkey-trigger handler),
with SelectionReader/TextInjector mocked — this is pure wiring logic, no
X11 needed to verify it (AC 1, AC 4)."""

from __future__ import annotations

import threading
from unittest.mock import MagicMock

import pytest

import puntoieshruk.app
from puntoieshruk.adapters.noop.hotkey_listener import NoopHotkeyListener
from puntoieshruk.adapters.noop.selection_reader import NoopSelectionReader
from puntoieshruk.adapters.noop.text_injector import NoopTextInjector
from puntoieshruk.adapters.x11.hotkey_listener import X11HotkeyListener
from puntoieshruk.adapters.x11.selection_reader import X11SelectionReader
from puntoieshruk.adapters.x11.text_injector import X11TextInjector
from puntoieshruk.app import make_guarded_trigger, on_hotkey_triggered, select_io_adapters
from puntoieshruk.core.conversion import SubstitutionTable
from puntoieshruk.ports.session_detector import SessionType


@pytest.fixture(autouse=True)
def _no_real_log_writes(monkeypatch):
    # Story 1.5: on_hotkey_triggered/make_guarded_trigger now call the real
    # log_failure() on any failure path. Default it to a no-op mock for
    # every test in this file so exception-path tests that don't care
    # about logging (most of them) never touch the developer's real
    # $XDG_STATE_HOME log file. Tests that DO care about log_failure's
    # call arguments re-patch it themselves with their own MagicMock,
    # which simply takes precedence within that test.
    monkeypatch.setattr(puntoieshruk.app, "log_failure", MagicMock())


def _small_ru_en_table() -> SubstitutionTable:
    return SubstitutionTable(
        name="ru-en",
        latin_to_cyrillic={
            "g": "п", "h": "р", "b": "и", "d": "в", "t": "е", "n": "т",
        },
        cyrillic_to_latin={
            "п": "g", "р": "h", "и": "b", "в": "d", "е": "t", "т": "n",
        },
    )


class TestOnHotkeyTriggered:
    def test_does_nothing_when_nothing_is_selected(self):
        reader = MagicMock()
        reader.read.return_value = None
        injector = MagicMock()

        on_hotkey_triggered(reader, injector, _small_ru_en_table())

        injector.inject.assert_not_called()

    def test_converts_selection_and_injects_result(self):
        reader = MagicMock()
        reader.read.return_value = "ghbdtn"
        injector = MagicMock()

        on_hotkey_triggered(reader, injector, _small_ru_en_table())

        injector.inject.assert_called_once_with("привет")

    def test_converts_cyrillic_selection_and_injects_latin_result(self):
        # Story 1.2 AC 1 — the reverse direction, via cyrillic_to_latin.
        reader = MagicMock()
        reader.read.return_value = "привет"
        injector = MagicMock()

        on_hotkey_triggered(reader, injector, _small_ru_en_table())

        injector.inject.assert_called_once_with("ghbdtn")

    def test_selection_with_no_letters_passes_through_unchanged(self):
        # Story 1.2 AC 2 — an ambiguous/no-letters selection still goes
        # through the one direction-detection mechanism (defaults to
        # LATIN, per core/conversion.py), not a separate code path; since
        # nothing in it is a table key, the result is unchanged.
        reader = MagicMock()
        reader.read.return_value = "12345"
        injector = MagicMock()

        on_hotkey_triggered(reader, injector, _small_ru_en_table())

        injector.inject.assert_called_once_with("12345")

    def test_selection_reader_failure_is_logged_and_injector_never_called(self, monkeypatch):
        # Story 1.5, AC 1 — the first of three attributed catch boundaries.
        log_failure = MagicMock()
        monkeypatch.setattr(puntoieshruk.app, "log_failure", log_failure)
        reader = MagicMock()
        error = RuntimeError("xclip missing")
        reader.read.side_effect = error
        injector = MagicMock()

        on_hotkey_triggered(reader, injector, _small_ru_en_table())  # must not raise

        log_failure.assert_called_once_with("selection_reader", error)
        injector.inject.assert_not_called()

    def test_core_conversion_failure_is_logged_and_injector_never_called(self, monkeypatch):
        # Story 1.5, AC 2 — the middle catch boundary, around convert_text.
        log_failure = MagicMock()
        monkeypatch.setattr(puntoieshruk.app, "log_failure", log_failure)
        error = ValueError("bad substitution table")
        monkeypatch.setattr(puntoieshruk.app, "convert_text", MagicMock(side_effect=error))
        reader = MagicMock()
        reader.read.return_value = "ghbdtn"
        injector = MagicMock()

        on_hotkey_triggered(reader, injector, _small_ru_en_table())  # must not raise

        log_failure.assert_called_once_with("core", error)
        injector.inject.assert_not_called()

    def test_text_injector_failure_is_logged(self, monkeypatch):
        # Story 1.5, AC 1 — the third catch boundary, around inject().
        log_failure = MagicMock()
        monkeypatch.setattr(puntoieshruk.app, "log_failure", log_failure)
        reader = MagicMock()
        reader.read.return_value = "ghbdtn"
        injector = MagicMock()
        error = RuntimeError("xdotool timed out")
        injector.inject.side_effect = error

        on_hotkey_triggered(reader, injector, _small_ru_en_table())  # must not raise

        log_failure.assert_called_once_with("text_injector", error)


class TestMakeGuardedTrigger:
    """Covers the two safety nets added during code review: a re-entrancy
    guard (Review finding: overlapping hotkey presses can race concurrent
    setxkbmap/xdotool calls) and an exception catch (Review finding: one
    failed conversion permanently kills the listener)."""

    def test_normal_trigger_still_converts_and_injects(self):
        reader = MagicMock()
        reader.read.return_value = "ghbdtn"
        injector = MagicMock()
        lock = threading.Lock()

        trigger = make_guarded_trigger(reader, injector, _small_ru_en_table(), lock)
        trigger()

        injector.inject.assert_called_once_with("привет")

    def test_normal_trigger_converts_reverse_direction_too(self):
        # The production entry point (main() wires exactly this wrapper,
        # not the raw on_hotkey_triggered) must handle both directions.
        reader = MagicMock()
        reader.read.return_value = "привет"
        injector = MagicMock()
        lock = threading.Lock()

        trigger = make_guarded_trigger(reader, injector, _small_ru_en_table(), lock)
        trigger()

        injector.inject.assert_called_once_with("ghbdtn")

    def test_lock_is_released_after_a_normal_trigger(self):
        reader = MagicMock()
        reader.read.return_value = None
        injector = MagicMock()
        lock = threading.Lock()

        trigger = make_guarded_trigger(reader, injector, _small_ru_en_table(), lock)
        trigger()

        assert lock.acquire(blocking=False)
        lock.release()

    def test_exception_in_conversion_is_swallowed_not_propagated(self):
        reader = MagicMock()
        reader.read.side_effect = RuntimeError("xclip exploded")
        injector = MagicMock()
        lock = threading.Lock()

        trigger = make_guarded_trigger(reader, injector, _small_ru_en_table(), lock)
        trigger()  # must not raise

    def test_lock_is_released_even_after_an_exception(self):
        reader = MagicMock()
        reader.read.side_effect = RuntimeError("xclip exploded")
        injector = MagicMock()
        lock = threading.Lock()

        trigger = make_guarded_trigger(reader, injector, _small_ru_en_table(), lock)
        trigger()

        assert lock.acquire(blocking=False)
        lock.release()

    def test_unexpected_exception_reaches_the_backstop_and_is_logged(self, monkeypatch):
        # Story 1.5 — on_hotkey_triggered's three catch boundaries should
        # swallow every known failure mode; this backstop is for a
        # genuinely unforeseen bug in on_hotkey_triggered's own control
        # flow, simulated here by making it raise directly.
        log_failure = MagicMock()
        monkeypatch.setattr(puntoieshruk.app, "log_failure", log_failure)
        error = RuntimeError("unexpected bug")
        monkeypatch.setattr(
            puntoieshruk.app, "on_hotkey_triggered", MagicMock(side_effect=error)
        )
        reader = MagicMock()
        injector = MagicMock()
        lock = threading.Lock()

        trigger = make_guarded_trigger(reader, injector, _small_ru_en_table(), lock)
        trigger()  # must not raise

        log_failure.assert_called_once_with("app", error)
        assert lock.acquire(blocking=False)
        lock.release()

    def test_second_overlapping_trigger_is_dropped_while_first_holds_the_lock(self):
        reader = MagicMock()
        reader.read.return_value = "ghbdtn"
        injector = MagicMock()
        lock = threading.Lock()
        lock.acquire()  # simulate a conversion already in flight

        trigger = make_guarded_trigger(reader, injector, _small_ru_en_table(), lock)
        trigger()  # should drop silently, not block or raise

        injector.inject.assert_not_called()


class TestSelectIoAdapters:
    """Story 1.4, AC 1-3 — the one wiring decision Architecture AD-4
    allows: which of the two adapter sets is chosen for the three
    session-gated ports."""

    def test_x11_session_selects_real_x11_adapters(self):
        selection_reader, text_injector, hotkey_listener = select_io_adapters(SessionType.X11)

        assert isinstance(selection_reader, X11SelectionReader)
        assert isinstance(text_injector, X11TextInjector)
        assert isinstance(hotkey_listener, X11HotkeyListener)

    def test_wayland_session_selects_noop_adapters(self):
        selection_reader, text_injector, hotkey_listener = select_io_adapters(
            SessionType.WAYLAND
        )

        assert isinstance(selection_reader, NoopSelectionReader)
        assert isinstance(text_injector, NoopTextInjector)
        assert isinstance(hotkey_listener, NoopHotkeyListener)
