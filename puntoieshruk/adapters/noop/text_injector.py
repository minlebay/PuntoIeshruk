"""No-op adapter for TextInjector — wired instead of X11TextInjector when
the session isn't confirmed X11 (Architecture AD-4)."""

from __future__ import annotations

from puntoieshruk.ports.text_injector import TextInjector


class NoopTextInjector(TextInjector):
    def inject(self, text: str) -> None:
        pass
