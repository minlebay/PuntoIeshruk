"""X11 adapter for TextInjector.

Implements the setxkbmap-switch + xdotool-type + setxkbmap-restore sequence
documented in Story 1.1's Dev Notes ("Cyrillic Injection via xdotool") —
never touches CLIPBOARD (Architecture AD-3), and never falls back to a
naive `xdotool type` without first switching layout (unreliable for
Cyrillic — see Dev Notes for the research behind this).
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass

from puntoieshruk.core.conversion import Script, detect_direction
from puntoieshruk.ports.text_injector import TextInjector

_TIMEOUT_SECONDS = 2
# Extra time budget per injected character, on top of the base timeout —
# xdotool types one keystroke at a time, so a long selection needs more
# than the base allowance (Review finding: fixed 2s timeout too short for
# long text).
_PER_CHARACTER_TIMEOUT = 0.1

# XKB layout names for the two scripts this story handles. Only Russian and
# US/English are needed for v1's one Substitution Table pair (Architecture
# AD-6 — additional pairs are a future config addition, not this story's
# concern).
_LAYOUT_FOR_SCRIPT = {
    Script.CYRILLIC: "ru",
    Script.LATIN: "us",
}


@dataclass(frozen=True)
class _KeyboardState:
    """The full `setxkbmap -query` state, not just the layout — restoring
    only `layout` silently drops the user's variant/options (e.g. a real
    `layout: us,ru` + `options: grp:win_space_toggle` multi-layout setup),
    which is exactly the live configuration on this project's dev machine."""

    rules: str
    model: str
    layout: str
    variant: str
    options: str


def _current_state() -> _KeyboardState:
    result = subprocess.run(
        ["setxkbmap", "-query"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=_TIMEOUT_SECONDS,
        check=True,
    )
    fields: dict[str, str] = {}
    for line in result.stdout.splitlines():
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.strip()
    if "layout" not in fields:
        raise RuntimeError(
            f"Could not parse XKB layout from setxkbmap -query output: {result.stdout!r}"
        )
    return _KeyboardState(
        rules=fields.get("rules", ""),
        model=fields.get("model", ""),
        layout=fields["layout"],
        variant=fields.get("variant", ""),
        options=fields.get("options", ""),
    )


def _switch_to_layout(layout: str) -> None:
    subprocess.run(["setxkbmap", layout], timeout=_TIMEOUT_SECONDS, check=True)


def _restore_state(state: _KeyboardState) -> None:
    """Reconstruct the full original keyboard state — layout, variant, and
    options — not just the bare layout name."""
    args = ["setxkbmap"]
    if state.rules:
        args += ["-rules", state.rules]
    if state.model:
        args += ["-model", state.model]
    args += ["-layout", state.layout]
    if state.variant:
        args += ["-variant", state.variant]
    for option in filter(None, state.options.split(",")):
        args += ["-option", option]
    subprocess.run(args, timeout=_TIMEOUT_SECONDS, check=True)


def _injection_timeout(text: str) -> float:
    return _TIMEOUT_SECONDS + len(text) * _PER_CHARACTER_TIMEOUT


class X11TextInjector(TextInjector):
    def inject(self, text: str) -> None:
        original_state = _current_state()
        # `text` here is already the CONVERTED output (e.g. Cyrillic, if the
        # original selection was Latin) — detect_direction() on it tells us
        # which layout we need active to type it.
        target_layout = _LAYOUT_FOR_SCRIPT[detect_direction(text)]
        # Skip switching entirely when already on the target layout — avoids
        # needless flicker/risk on every single-layout setup (Review
        # finding). A multi-layout state (e.g. "us,ru") never equals a bare
        # target like "ru", so this correctly still switches (and fully
        # restores) for multi-layout users.
        needs_switch = original_state.layout != target_layout
        try:
            if needs_switch:
                _switch_to_layout(target_layout)
            subprocess.run(
                ["xdotool", "type", "--", text],
                timeout=_injection_timeout(text),
                check=True,
            )
        finally:
            # Always restore, even if the switch or the type call failed —
            # a mid-injection failure must never leave the user's system on
            # the wrong layout (Dev Notes requirement).
            if needs_switch:
                _restore_state(original_state)
