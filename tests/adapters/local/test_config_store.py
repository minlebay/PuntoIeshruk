"""Tests for LocalConfigStore — session-independent, so these run with a
plain tmp_path fixture, no X11 needed at all."""

from __future__ import annotations

import json

import pytest

from puntoieshruk.adapters.local.config_store import LocalConfigStore
from puntoieshruk.core.conversion import SubstitutionTable


class TestLoadSubstitutionTable:
    def test_loads_substitution_table_from_json_file(self, tmp_path):
        tables_dir = tmp_path / "tables"
        tables_dir.mkdir()
        (tables_dir / "ru-en.json").write_text(
            json.dumps(
                {
                    "name": "ru-en",
                    "latin_to_cyrillic": {"g": "п"},
                    "cyrillic_to_latin": {"п": "g"},
                }
            ),
            encoding="utf-8",
        )

        store = LocalConfigStore(tables_dir, tmp_path / "config")
        table = store.load_substitution_table("ru-en")

        assert table == SubstitutionTable(
            name="ru-en",
            latin_to_cyrillic={"g": "п"},
            cyrillic_to_latin={"п": "g"},
        )

    def test_raises_if_table_file_missing(self, tmp_path):
        tables_dir = tmp_path / "tables"
        tables_dir.mkdir()
        store = LocalConfigStore(tables_dir, tmp_path / "config")
        with pytest.raises(FileNotFoundError):
            store.load_substitution_table("does-not-exist")


class TestLoadSettings:
    def test_returns_empty_dict_when_no_file(self, tmp_path):
        store = LocalConfigStore(tmp_path / "tables", tmp_path / "config")
        assert store.load_settings() == {}

    def test_reads_existing_settings_file(self, tmp_path):
        config_dir = tmp_path / "config"
        config_dir.mkdir()
        (config_dir / "settings.json").write_text(
            json.dumps({"hotkey": "Ctrl+Alt+K"}), encoding="utf-8"
        )
        store = LocalConfigStore(tmp_path / "tables", config_dir)
        assert store.load_settings() == {"hotkey": "Ctrl+Alt+K"}

    def test_raises_on_corrupt_json(self, tmp_path):
        config_dir = tmp_path / "config"
        config_dir.mkdir()
        (config_dir / "settings.json").write_text("not json", encoding="utf-8")
        store = LocalConfigStore(tmp_path / "tables", config_dir)
        with pytest.raises(json.JSONDecodeError):
            store.load_settings()


class TestSaveSettings:
    def test_creates_file_and_dirs(self, tmp_path):
        config_dir = tmp_path / "nested" / "config"
        store = LocalConfigStore(tmp_path / "tables", config_dir)
        store.save_settings({"hotkey": "Meta+Alt+C"})
        assert (config_dir / "settings.json").exists()
        data = json.loads((config_dir / "settings.json").read_text(encoding="utf-8"))
        assert data == {"hotkey": "Meta+Alt+C"}

    def test_round_trip_save_load(self, tmp_path):
        config_dir = tmp_path / "config"
        store = LocalConfigStore(tmp_path / "tables", config_dir)
        store.save_settings({"hotkey": "Ctrl+Shift+X", "extra": 42})
        loaded = store.load_settings()
        assert loaded == {"hotkey": "Ctrl+Shift+X", "extra": 42}

    def test_overwrites_existing_file(self, tmp_path):
        config_dir = tmp_path / "config"
        config_dir.mkdir()
        (config_dir / "settings.json").write_text(
            json.dumps({"hotkey": "old"}), encoding="utf-8"
        )
        store = LocalConfigStore(tmp_path / "tables", config_dir)
        store.save_settings({"hotkey": "new"})
        assert store.load_settings() == {"hotkey": "new"}
