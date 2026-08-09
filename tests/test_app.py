"""Tests for the app.py orchestration logic (the hotkey-trigger handler),
with SelectionReader/TextInjector mocked — this is pure wiring logic, no
X11 needed to verify it (AC 1, AC 4)."""

from __future__ import annotations

import threading
from unittest.mock import MagicMock

from puntoieshruk.app import make_guarded_trigger, on_hotkey_triggered
from puntoieshruk.core.conversion import SubstitutionTable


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

    def test_second_overlapping_trigger_is_dropped_while_first_holds_the_lock(self):
        reader = MagicMock()
        reader.read.return_value = "ghbdtn"
        injector = MagicMock()
        lock = threading.Lock()
        lock.acquire()  # simulate a conversion already in flight

        trigger = make_guarded_trigger(reader, injector, _small_ru_en_table(), lock)
        trigger()  # should drop silently, not block or raise

        injector.inject.assert_not_called()
