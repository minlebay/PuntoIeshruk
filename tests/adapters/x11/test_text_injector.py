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
