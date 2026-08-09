"""Tests for LocalConfigStore — session-independent, so these run with a
plain tmp_path fixture, no X11 needed at all."""

from __future__ import annotations

import json

import pytest

from puntoieshruk.adapters.local.config_store import LocalConfigStore
from puntoieshruk.core.conversion import SubstitutionTable


class TestLocalConfigStore:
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

        store = LocalConfigStore(tables_dir)
        table = store.load_substitution_table("ru-en")

        assert table == SubstitutionTable(
            name="ru-en",
            latin_to_cyrillic={"g": "п"},
            cyrillic_to_latin={"п": "g"},
        )

    def test_raises_if_table_file_missing(self, tmp_path):
        tables_dir = tmp_path / "tables"
        tables_dir.mkdir()
        store = LocalConfigStore(tables_dir)
        with pytest.raises(FileNotFoundError):
            store.load_substitution_table("does-not-exist")
