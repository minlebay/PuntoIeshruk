"""Tests for NoopTextInjector (Story 1.4, AC 2)."""

from __future__ import annotations

import pytest

from puntoieshruk.adapters.noop.text_injector import NoopTextInjector


class TestNoopTextInjector:
    @pytest.mark.parametrize("text", ["", "hello", "привет", "bad привет config.yaml"])
    def test_inject_never_raises(self, text):
        NoopTextInjector().inject(text)  # must not raise
