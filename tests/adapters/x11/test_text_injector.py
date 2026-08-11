"""Tests for X11TextInjector, with subprocess mocked.

Covers the exact setxkbmap-switch -> xdotool-type -> setxkbmap-restore
sequence from Story 1.1's Dev Notes, including the "always restore, even
on failure" requirement, the "skip when already on target layout"
optimization, and full-state (not just bare layout) restoration. Real
Cyrillic-typing behavior against a live X11 session is covered by the
manual verification checklist, not here.
"""

from __future__ import annotations

import subprocess
from unittest.mock import patch

import pytest

from puntoieshruk.adapters.x11.text_injector import X11TextInjector
from puntoieshruk.core.conversion import SubstitutionTable, convert_text


def _query_result(layout: str, variant: str = "", options: str = "", rules: str = "evdev", model: str = "pc105"):
    class _Result:
        pass

    result = _Result()
    result.returncode = 0
    result.stdout = (
        f"rules:      {rules}\n"
        f"model:      {model}\n"
        f"layout:     {layout}\n"
        f"variant:    {variant}\n"
        f"options:    {options}\n"
    )
    result.stderr = ""
    return result


def _ok_result():
    class _Result:
        pass

    result = _Result()
    result.returncode = 0
    result.stdout = ""
    result.stderr = ""
    return result


class TestX11TextInjector:
    def test_switches_to_russian_layout_to_inject_cyrillic_then_restores(self):
        calls: list[list[str]] = []

        def fake_run(args, **kwargs):
            calls.append(args)
            if args[:2] == ["setxkbmap", "-query"]:
                return _query_result("us")
            return _ok_result()

        with patch("subprocess.run", side_effect=fake_run):
            X11TextInjector().inject("привет")

        assert calls[0] == ["setxkbmap", "-query"]
        assert calls[1] == ["setxkbmap", "ru"]
        assert calls[2] == ["xdotool", "type", "--", "привет"]
        restore_call = calls[3]
        assert restore_call[0] == "setxkbmap"
        assert restore_call[restore_call.index("-layout") + 1] == "us"  # restored to the original

    def test_switches_to_us_layout_to_inject_latin_then_restores(self):
        calls: list[list[str]] = []

        def fake_run(args, **kwargs):
            calls.append(args)
            if args[:2] == ["setxkbmap", "-query"]:
                return _query_result("ru")
            return _ok_result()

        with patch("subprocess.run", side_effect=fake_run):
            X11TextInjector().inject("hello")

        assert calls[1] == ["setxkbmap", "us"]
        assert calls[2] == ["xdotool", "type", "--", "hello"]
        restore_call = calls[3]
        assert restore_call[0] == "setxkbmap"
        assert restore_call[restore_call.index("-layout") + 1] == "ru"  # restored to the original

    def test_skips_switch_and_restore_when_already_on_target_layout(self):
        calls: list[list[str]] = []

        def fake_run(args, **kwargs):
            calls.append(args)
            if args[:2] == ["setxkbmap", "-query"]:
                return _query_result("ru")
            return _ok_result()

        with patch("subprocess.run", side_effect=fake_run):
            X11TextInjector().inject("привет")

        # Query, then straight to xdotool — no switch, no restore.
        assert calls == [
            ["setxkbmap", "-query"],
            ["xdotool", "type", "--", "привет"],
        ]

    def test_restores_full_state_including_variant_and_options(self):
        # This is the live configuration on the project's own dev machine
        # (layout: us,ru, options: grp:win_space_toggle) — restoring only
        # the bare layout would silently drop this.
        calls: list[list[str]] = []

        def fake_run(args, **kwargs):
            calls.append(args)
            if args[:2] == ["setxkbmap", "-query"]:
                return _query_result("us,ru", options="grp:win_space_toggle")
            return _ok_result()

        with patch("subprocess.run", side_effect=fake_run):
            X11TextInjector().inject("привет")

        restore_call = calls[-1]
        assert restore_call[0] == "setxkbmap"
        assert "-layout" in restore_call
        assert restore_call[restore_call.index("-layout") + 1] == "us,ru"
        assert "-option" in restore_call
        assert restore_call[restore_call.index("-option") + 1] == "grp:win_space_toggle"

    def test_restores_variant_when_present(self):
        calls: list[list[str]] = []

        def fake_run(args, **kwargs):
            calls.append(args)
            if args[:2] == ["setxkbmap", "-query"]:
                return _query_result("us", variant="intl")
            return _ok_result()

        with patch("subprocess.run", side_effect=fake_run):
            X11TextInjector().inject("привет")

        restore_call = calls[-1]
        assert "-variant" in restore_call
        assert restore_call[restore_call.index("-variant") + 1] == "intl"

    def test_never_stages_text_via_clipboard(self):
        calls: list[list[str]] = []

        def fake_run(args, **kwargs):
            calls.append(args)
            if args[:2] == ["setxkbmap", "-query"]:
                return _query_result("us")
            return _ok_result()

        with patch("subprocess.run", side_effect=fake_run):
            X11TextInjector().inject("привет")

        for call_args in calls:
            assert "xclip" not in call_args
            assert "clipboard" not in call_args

    def test_restores_original_layout_even_if_injection_fails(self):
        calls: list[list[str]] = []

        def fake_run(args, **kwargs):
            calls.append(args)
            if args[:2] == ["setxkbmap", "-query"]:
                return _query_result("us")
            if args[0] == "xdotool":
                raise subprocess.CalledProcessError(returncode=1, cmd=args)
            return _ok_result()

        with patch("subprocess.run", side_effect=fake_run):
            with pytest.raises(subprocess.CalledProcessError):
                X11TextInjector().inject("привет")

        # Despite the xdotool failure, the restore call must still happen.
        assert calls[-1][0] == "setxkbmap"
        assert "-layout" in calls[-1]

    def test_timeout_scales_with_text_length(self):
        captured_kwargs = {}

        def fake_run(args, **kwargs):
            if args[:2] == ["setxkbmap", "-query"]:
                return _query_result("us")
            if args[0] == "xdotool":
                captured_kwargs["timeout"] = kwargs["timeout"]
            return _ok_result()

        long_text = "п" * 100
        with patch("subprocess.run", side_effect=fake_run):
            X11TextInjector().inject(long_text)

        # Base 2s plus a per-character allowance — must exceed the flat
        # 2s used for setxkbmap/xclip calls.
        assert captured_kwargs["timeout"] > 2


class TestX11TextInjectorMixedScriptSegments:
    """Story 1.3: converted output can itself be genuinely mixed-script —
    inject() must switch layout once per segment, not once for the whole
    string."""

    def test_two_segment_mixed_string_switches_and_types_each_in_order(self):
        calls: list[list[str]] = []

        def fake_run(args, **kwargs):
            calls.append(args)
            if args[:2] == ["setxkbmap", "-query"]:
                return _query_result("us")
            return _ok_result()

        with patch("subprocess.run", side_effect=fake_run):
            X11TextInjector().inject("привет hello")

        assert calls[0] == ["setxkbmap", "-query"]
        assert calls[1] == ["setxkbmap", "ru"]
        assert calls[2] == ["xdotool", "type", "--", "привет"]
        assert calls[3] == ["setxkbmap", "us"]
        assert calls[4] == ["xdotool", "type", "--", " hello"]
        restore_call = calls[5]
        assert restore_call[0] == "setxkbmap"
        assert restore_call[restore_call.index("-layout") + 1] == "us"

    def test_three_segments_where_first_and_third_share_script_switch_correctly(self):
        # The exact scenario a "compare against frozen original" bug would
        # silently mis-handle: starting from "us", segment 3's target
        # ("ru") must be compared against the *current* layout ("us", set
        # by segment 2), not skipped because it doesn't match segment 1's
        # switch.
        calls: list[list[str]] = []

        def fake_run(args, **kwargs):
            calls.append(args)
            if args[:2] == ["setxkbmap", "-query"]:
                return _query_result("us")
            return _ok_result()

        with patch("subprocess.run", side_effect=fake_run):
            X11TextInjector().inject("привет hello пока")

        switch_calls = [
            c for c in calls if len(c) == 2 and c[0] == "setxkbmap" and c[1] != "-query"
        ]
        assert switch_calls == [
            ["setxkbmap", "ru"],
            ["setxkbmap", "us"],
            ["setxkbmap", "ru"],
        ]
        type_calls = [c for c in calls if c[0] == "xdotool"]
        assert type_calls == [
            ["xdotool", "type", "--", "привет"],
            ["xdotool", "type", "--", " hello"],
            ["xdotool", "type", "--", " пока"],
        ]

    def test_all_neutral_string_does_zero_layout_switches(self):
        calls: list[list[str]] = []

        def fake_run(args, **kwargs):
            calls.append(args)
            if args[:2] == ["setxkbmap", "-query"]:
                return _query_result("us")
            return _ok_result()

        with patch("subprocess.run", side_effect=fake_run):
            X11TextInjector().inject("12345")

        assert calls == [
            ["setxkbmap", "-query"],
            ["xdotool", "type", "--", "12345"],
        ]

    def test_skip_optimization_applies_per_segment_against_running_layout(self):
        # Starting already on "ru": segment 1 (Cyrillic) needs no switch;
        # segment 2 (Latin) does; the decision for segment 2 must use the
        # *current* layout, not the frozen original.
        calls: list[list[str]] = []

        def fake_run(args, **kwargs):
            calls.append(args)
            if args[:2] == ["setxkbmap", "-query"]:
                return _query_result("ru")
            return _ok_result()

        with patch("subprocess.run", side_effect=fake_run):
            X11TextInjector().inject("привет hello")

        assert calls[1] == ["xdotool", "type", "--", "привет"]  # no switch before it
        assert calls[2] == ["setxkbmap", "us"]
        assert calls[3] == ["xdotool", "type", "--", " hello"]
        restore_call = calls[-1]
        assert restore_call[restore_call.index("-layout") + 1] == "ru"


class TestConvertTextThenInjectPipeline:
    """Story 1.3's central risk: convert_text()'s table-aware segmentation
    and the injector's simpler Unicode-block re-segmentation must agree on
    where a mixed selection's boundaries fall once it's been converted.
    Nothing else in the suite runs real Substitution Table output through
    the injector — the two layers were only ever tested in isolation."""

    def test_real_table_mixed_conversion_drives_correct_switch_sequence(self):
        table = SubstitutionTable(
            name="ru-en",
            latin_to_cyrillic={
                "g": "п", "h": "р", "b": "и", "d": "в", "t": "е", "n": "т",
                "a": "ф", "e": "у",
            },
            cyrillic_to_latin={
                "п": "g", "р": "h", "и": "b", "в": "d", "е": "t", "т": "n",
                "ф": "a", "у": "e",
            },
        )
        # "bad" (Latin) converts to "ифв" (Cyrillic); "привет" (Cyrillic)
        # converts to "ghbdtn" (Latin) — the converted output is itself
        # mixed-script, in the opposite arrangement from the input.
        converted = convert_text("bad привет", table)
        assert converted == "ифв ghbdtn"

        calls: list[list[str]] = []

        def fake_run(args, **kwargs):
            calls.append(args)
            if args[:2] == ["setxkbmap", "-query"]:
                return _query_result("us")
            return _ok_result()

        with patch("subprocess.run", side_effect=fake_run):
            X11TextInjector().inject(converted)

        assert calls[0] == ["setxkbmap", "-query"]
        assert calls[1] == ["setxkbmap", "ru"]
        assert calls[2] == ["xdotool", "type", "--", "ифв"]
        assert calls[3] == ["setxkbmap", "us"]
        assert calls[4] == ["xdotool", "type", "--", " ghbdtn"]
        restore_call = calls[5]
        assert restore_call[0] == "setxkbmap"
        assert restore_call[restore_call.index("-layout") + 1] == "us"
