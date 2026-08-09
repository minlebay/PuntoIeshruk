"""X11 adapter for SelectionReader — reads PRIMARY only, never CLIPBOARD
(Architecture AD-3)."""

from __future__ import annotations

import subprocess

from puntoieshruk.ports.selection_reader import SelectionReader

_TIMEOUT_SECONDS = 2
# xclip's documented exit code when PRIMARY has no owner (i.e. nothing is
# currently selected) — the expected no-op case (AC 4), not a failure.
_NO_SELECTION_EXIT_CODE = 1


class X11SelectionReader(SelectionReader):
    def read(self) -> str | None:
        result = subprocess.run(
            ["xclip", "-o", "-selection", "primary"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=_TIMEOUT_SECONDS,
        )
        if result.returncode == _NO_SELECTION_EXIT_CODE:
            return None
        if result.returncode != 0:
            # A genuine failure (bad display, xclip internal error, etc.) —
            # must raise, never be conflated with "nothing selected"
            # (Architecture AD-10).
            raise RuntimeError(
                f"xclip failed unexpectedly (exit {result.returncode}): {result.stderr}"
            )
        if result.stdout == "":
            return None
        return result.stdout
