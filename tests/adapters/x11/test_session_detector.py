"""Tests for X11SessionDetector — pure os.environ read, no display server
needed (Story 1.4, AC 1, 3)."""

from __future__ import annotations

from puntoieshruk.adapters.x11.session_detector import X11SessionDetector
from puntoieshruk.ports.session_detector import SessionType


class TestX11SessionDetector:
    def test_x11_session_type_detected_as_x11(self, monkeypatch):
        monkeypatch.setenv("XDG_SESSION_TYPE", "x11")
        assert X11SessionDetector().detect() is SessionType.X11

    def test_detection_is_case_insensitive(self, monkeypatch):
        monkeypatch.setenv("XDG_SESSION_TYPE", "X11")
        assert X11SessionDetector().detect() is SessionType.X11

    def test_wayland_session_type_detected_as_wayland(self, monkeypatch):
        monkeypatch.setenv("XDG_SESSION_TYPE", "wayland")
        assert X11SessionDetector().detect() is SessionType.WAYLAND

    def test_unset_session_type_defaults_to_wayland(self, monkeypatch):
        # Fail-safe default (Design decisions) — only a confirmed "x11"
        # match is treated as safe to wire the real adapters.
        monkeypatch.delenv("XDG_SESSION_TYPE", raising=False)
        assert X11SessionDetector().detect() is SessionType.WAYLAND

    def test_unrecognized_session_type_defaults_to_wayland(self, monkeypatch):
        monkeypatch.setenv("XDG_SESSION_TYPE", "tty")
        assert X11SessionDetector().detect() is SessionType.WAYLAND

    def test_detection_strips_whitespace_and_is_case_insensitive_together(self, monkeypatch):
        monkeypatch.setenv("XDG_SESSION_TYPE", "  X11\n")
        assert X11SessionDetector().detect() is SessionType.X11
