"""X11 adapter for TextInjector.

Implements the setxkbmap-switch + xdotool-type + setxkbmap-restore sequence
documented in Story 1.1's Dev Notes ("Cyrillic Injection via xdotool") —
never touches CLIPBOARD (Architecture AD-3), and never falls back to a
naive `xdotool type` without first switching layout (unreliable for
Cyrillic — see Dev Notes for the research behind this).

Story 1.3: injects per-segment, not once for the whole string — converted
output can itself be genuinely mixed-script now that core/conversion.py
converts each Segment independently, and a single layout switch cannot
correctly type both a Cyrillic run and an adjacent Latin run.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass

from puntoieshruk.core.conversion import Script, segment_by_script
from puntoieshruk.ports.text_injector import TextInjector

_TIMEOUT_SECONDS = 2
# Extra time budget per injected character, on top of the base timeout —
# xdotool types one keystroke at a time, so a long selection needs more
# than the base allowance (Review finding: fixed 2s timeout too short for
# long text). Computed once from the full text and reused verbatim for
# every per-segment xdotool call, not prorated per segment.
_PER_CHARACTER_TIMEOUT = 0.1

# XKB layout names for the two scripts this story handles. Only Russian and
# US/English are needed for v1's one Substitution Table pair (Architecture
# AD-6 — additional pairs are a future config addition, not this story's
# concern).
_LAYOUT_FOR_SCRIPT = {
    Script.CYRILLIC: "ru",
    Script.LATIN: "us",
}


def _classify_for_injection(char: str) -> Script:
    """Simple, table-independent classifier for injection-side
    segmentation. Post-conversion output is always literal Cyrillic-block
    characters or plain ASCII — never an ambiguous placeholder like the
    table's punctuation-position keys (e.g. '[') — so a Unicode-block
    check suffices here, unlike core's table-aware
    `segment_for_conversion()`."""
    if 0x0400 <= ord(char) <= 0x04FF:
        return Script.CYRILLIC
    if char.isalpha():
        return Script.LATIN
    return Script.NEUTRAL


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
        timeout = _injection_timeout(text)

        # A running tracker of the layout actually active right now — NOT
        # a repeated comparison against original_state. Comparing each
        # segment's target against the frozen original would incorrectly
        # skip a needed switch-back for a later segment that happens to
        # share the original layout (e.g. Cyrillic -> Latin, starting from
        # "us": segment 2's target "us" would wrongly look like a no-op
        # against the frozen original, even though segment 1 already
        # switched away to "ru").
        current_layout = original_state.layout
        switched = False

        try:
            for script, segment_text in segment_by_script(text, _classify_for_injection):
                if script is not Script.NEUTRAL:
                    target_layout = _LAYOUT_FOR_SCRIPT[script]
                    if target_layout != current_layout:
                        # Mark switched *before* attempting the switch, not
                        # after — if _switch_to_layout itself raises, the
                        # restore in `finally` must still run (Review
                        # finding: setting this only on success skipped the
                        # restore on a failed switch, contradicting the
                        # "always restore on failure" requirement above).
                        switched = True
                        _switch_to_layout(target_layout)
                        current_layout = target_layout
                subprocess.run(
                    ["xdotool", "type", "--", segment_text],
                    timeout=timeout,
                    check=True,
                )
        finally:
            # Always restore the true original state, even if a switch or
            # a type call failed partway through — a mid-injection failure
            # must never leave the user's system on the wrong layout (Dev
            # Notes requirement). Only needed if we ever actually switched.
            if switched:
                _restore_state(original_state)
