"""X11 adapter for SessionDetector — reads the standard XDG_SESSION_TYPE
environment variable (set by systemd-logind/pam_systemd), the same
mechanism every major desktop environment's own session-aware tooling
uses. No subprocess, unlike this project's other X11 adapters."""

from __future__ import annotations

import os

from puntoieshruk.ports.session_detector import SessionDetector, SessionType


class X11SessionDetector(SessionDetector):
    def detect(self) -> SessionType:
        session_type = os.environ.get("XDG_SESSION_TYPE", "").strip().lower()
        if session_type == "x11":
            return SessionType.X11
        # Fail-safe default: anything not confirmed "x11" (unset,
        # "wayland", "tty", "mir", "unspecified", ...) is treated as
        # WAYLAND, since only a positive X11 match justifies wiring the
        # real adapters (Architecture AD-4). Known trade-off: a genuinely
        # X11 session with XDG_SESSION_TYPE unset (minimal WMs, non-systemd
        # logins, SSH+startx) is silently treated as Wayland too — if a
        # future "hotkey does nothing" report doesn't reproduce under a
        # normal desktop login, check this env var first.
        return SessionType.WAYLAND
