"""Tests for NoopSelectionReader (Story 1.4, AC 2)."""

from __future__ import annotations

from puntoieshruk.adapters.noop.selection_reader import NoopSelectionReader


class TestNoopSelectionReader:
    def test_read_always_returns_none(self):
        assert NoopSelectionReader().read() is None
