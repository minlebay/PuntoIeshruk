"""Data-integrity tests for the shipped default `tables/ru-en.json`
Substitution Table (Story 1.1 Task 5). Catches hand-authoring mistakes in
the table itself, independent of the conversion engine's own logic (which
is already covered by tests/core/test_conversion.py against a small
fixture table)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from puntoieshruk.adapters.local.config_store import LocalConfigStore
from puntoieshruk.core.conversion import convert_text

_TABLES_DIR = Path(__file__).resolve().parents[2] / "puntoieshruk" / "tables"


@pytest.fixture
def ru_en_table():
    return LocalConfigStore(_TABLES_DIR, _TABLES_DIR.parent).load_substitution_table("ru-en")


class TestRuEnTableStructure:
    def test_table_file_is_valid_json_with_required_keys(self):
        data = json.loads((_TABLES_DIR / "ru-en.json").read_text(encoding="utf-8"))
        assert data["name"] == "ru-en"
        assert isinstance(data["latin_to_cyrillic"], dict)
        assert isinstance(data["cyrillic_to_latin"], dict)

    def test_every_letter_of_the_alphabet_is_covered_both_cases(self, ru_en_table):
        for letter in "abcdefghijklmnopqrstuvwxyz":
            assert letter in ru_en_table.latin_to_cyrillic, f"missing lowercase '{letter}'"
            assert letter.upper() in ru_en_table.latin_to_cyrillic, f"missing uppercase '{letter.upper()}'"

    def test_all_33_cyrillic_lowercase_letters_are_covered(self, ru_en_table):
        russian_alphabet = "абвгдеёжзийклмнопрстуфхцчшщъыьэюя"
        assert len(russian_alphabet) == 33
        for letter in russian_alphabet:
            assert letter in ru_en_table.cyrillic_to_latin, f"missing Cyrillic lowercase '{letter}'"

    def test_maps_round_trip_consistently(self, ru_en_table):
        # Every latin_to_cyrillic entry's Cyrillic value must map back to
        # the exact same Latin key via cyrillic_to_latin, and vice versa —
        # this is what "two explicit directional maps, not one inverted at
        # runtime" (Architecture AD-6) is supposed to guarantee stays true.
        for latin_char, cyrillic_char in ru_en_table.latin_to_cyrillic.items():
            assert ru_en_table.cyrillic_to_latin[cyrillic_char] == latin_char
        for cyrillic_char, latin_char in ru_en_table.cyrillic_to_latin.items():
            assert ru_en_table.latin_to_cyrillic[latin_char] == cyrillic_char


class TestRuEnTableAgainstRealConversionExamples:
    def test_classic_ghbdtn_example(self, ru_en_table):
        assert convert_text("ghbdtn", ru_en_table) == "привет"
        assert convert_text("привет", ru_en_table) == "ghbdtn"

    def test_uppercase_example(self, ru_en_table):
        assert convert_text("Ghbdtn", ru_en_table) == "Привет"

    def test_uppercase_example_reverse_direction(self, ru_en_table):
        # Story 1.2: the reverse direction against the real table, not just
        # the small fixture used at the app-wiring level.
        assert convert_text("Привет", ru_en_table) == "Ghbdtn"

    def test_word_using_the_bracket_position_letter(self, ru_en_table):
        # '[' -> 'х', ']' -> 'ъ', ';' -> 'ж', "'" -> 'э', ',' -> 'б',
        # '.' -> 'ю', '`' -> 'ё' — these punctuation-position keys carry
        # real Cyrillic letters that don't fit on the 26 alpha keys, and
        # must round-trip like any other. "холодно" (cold) uses х.
        assert convert_text("[jkjlyj", ru_en_table) == "холодно"
        assert convert_text("холодно", ru_en_table) == "[jkjlyj"
