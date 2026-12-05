"""Tests for failure_log.py (Story 1.5, AC 1, 2). Fully isolated from the
real user's log file via monkeypatched XDG_STATE_HOME + tmp_path."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from puntoieshruk.failure_log import log_failure


@pytest.fixture(autouse=True)
def _isolated_state_home(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path))
    return tmp_path


def _log_file(state_home):
    return state_home / "puntoieshruk" / "puntoieshruk.log"


class TestLogFailure:
    def test_writes_one_json_lines_entry_with_exactly_three_keys(self, _isolated_state_home):
        log_failure("selection_reader", RuntimeError("xclip exploded"))

        lines = _log_file(_isolated_state_home).read_text(encoding="utf-8").splitlines()
        assert len(lines) == 1
        entry = json.loads(lines[0])
        assert set(entry.keys()) == {"timestamp", "adapter", "error"}

    def test_adapter_field_matches_component_argument(self, _isolated_state_home):
        log_failure("text_injector", RuntimeError("xdotool exploded"))

        entry = json.loads(_log_file(_isolated_state_home).read_text(encoding="utf-8").splitlines()[0])
        assert entry["adapter"] == "text_injector"

    def test_error_field_contains_exception_type_and_message(self, _isolated_state_home):
        log_failure("core", ValueError("bad substitution table"))

        entry = json.loads(_log_file(_isolated_state_home).read_text(encoding="utf-8").splitlines()[0])
        assert entry["error"] == "ValueError: bad substitution table"

    def test_creates_log_directory_and_file_if_missing(self, _isolated_state_home):
        assert not _log_file(_isolated_state_home).exists()

        log_failure("app", RuntimeError("boom"))

        assert _log_file(_isolated_state_home).exists()

    def test_two_calls_append_two_lines_not_overwrite(self, _isolated_state_home):
        log_failure("selection_reader", RuntimeError("first"))
        log_failure("text_injector", RuntimeError("second"))

        lines = _log_file(_isolated_state_home).read_text(encoding="utf-8").splitlines()
        assert len(lines) == 2

    def test_two_calls_to_same_path_do_not_duplicate_handlers(self, _isolated_state_home):
        # If a duplicate handler were attached on a second call resolving to
        # the same path, this single call would produce more than one line.
        log_failure("selection_reader", RuntimeError("first"))
        log_failure("text_injector", RuntimeError("second"))
        log_failure("core", RuntimeError("third"))

        lines = _log_file(_isolated_state_home).read_text(encoding="utf-8").splitlines()
        assert len(lines) == 3


class TestLogFailureXdgFallback:
    def test_unset_xdg_state_home_falls_back_to_home_local_state(self, monkeypatch, tmp_path):
        # Every other test in this file sets XDG_STATE_HOME via the autouse
        # fixture — this is the one test that exercises the fallback branch
        # itself, so it must NOT touch the real developer home directory.
        monkeypatch.delenv("XDG_STATE_HOME", raising=False)
        monkeypatch.setattr(Path, "home", lambda: tmp_path)

        log_failure("selection_reader", RuntimeError("fallback path test"))

        fallback_log = tmp_path / ".local" / "state" / "puntoieshruk" / "puntoieshruk.log"
        assert fallback_log.exists()
