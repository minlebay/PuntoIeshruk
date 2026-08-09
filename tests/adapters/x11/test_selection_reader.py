"""Tests for X11SelectionReader, with subprocess mocked — no real X11
session needed to verify the adapter's own logic (the genuinely
X11-dependent behavior is covered by the manual verification checklist in
the story's Completion Notes)."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from puntoieshruk.adapters.x11.selection_reader import X11SelectionReader


def _mock_result(returncode: int, stdout: str, stderr: str = ""):
    class _Result:
        pass

    result = _Result()
    result.returncode = returncode
    result.stdout = stdout
    result.stderr = stderr
    return result


class TestX11SelectionReader:
    def test_returns_selected_text_on_success(self):
        with patch("subprocess.run", return_value=_mock_result(0, "ghbdtn")) as mock_run:
            reader = X11SelectionReader()
            assert reader.read() == "ghbdtn"
            mock_run.assert_called_once_with(
                ["xclip", "-o", "-selection", "primary"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=2,
            )

    def test_reads_primary_selection_never_clipboard(self):
        # AD-3: must target PRIMARY specifically, never CLIPBOARD.
        with patch("subprocess.run", return_value=_mock_result(0, "x")) as mock_run:
            X11SelectionReader().read()
            args = mock_run.call_args[0][0]
            assert "-selection" in args
            assert args[args.index("-selection") + 1] == "primary"

    def test_returns_none_on_exit_code_1_no_selection(self):
        # xclip's documented exit code for "PRIMARY has no owner".
        with patch("subprocess.run", return_value=_mock_result(1, "")):
            assert X11SelectionReader().read() is None

    def test_returns_none_on_empty_stdout(self):
        with patch("subprocess.run", return_value=_mock_result(0, "")):
            assert X11SelectionReader().read() is None

    def test_raises_on_genuine_failure_distinct_from_no_selection(self):
        # A non-1 non-zero exit code represents a real failure (bad
        # display, internal xclip error) — must raise, never be treated as
        # "nothing selected" (Architecture AD-10).
        with patch(
            "subprocess.run",
            return_value=_mock_result(2, "", stderr="Error: Can't open display"),
        ):
            with pytest.raises(RuntimeError, match="xclip failed unexpectedly"):
                X11SelectionReader().read()
