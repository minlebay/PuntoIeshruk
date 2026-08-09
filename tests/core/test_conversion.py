"""Tests for the pure conversion engine (Architecture AD-1: no display
server needed to run these — that's the entire point of keeping core/
OS-independent).

Covers Story 1.1's AC 1 (Latin selection -> Cyrillic conversion via the
default Substitution Table) and AC 3 (no dictionary/word-validity check —
purely mechanical, verified here by feeding it non-word garbage and
asserting it converts anyway).
"""

from __future__ import annotations

import pytest

from puntoieshruk.core.conversion import (
    Script,
    SubstitutionTable,
    convert_text,
    detect_direction,
)


@pytest.fixture
def ru_en_table() -> SubstitutionTable:
    return SubstitutionTable(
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


class TestDetectDirection:
    def test_pure_latin_text_is_latin_direction(self):
        assert detect_direction("hello") is Script.LATIN

    def test_pure_cyrillic_text_is_cyrillic_direction(self):
        assert detect_direction("привет") is Script.CYRILLIC

    def test_any_cyrillic_character_present_selects_cyrillic_direction(self):
        # Mixed content still resolves to a single mechanical direction call
        # for this story's scope (Story 1.3 handles true per-segment mixing).
        assert detect_direction("hello п") is Script.CYRILLIC

    def test_digits_and_punctuation_only_default_to_latin(self):
        assert detect_direction("12345!") is Script.LATIN

    def test_empty_string_defaults_to_latin(self):
        assert detect_direction("") is Script.LATIN


class TestConvertText:
    def test_latin_typed_selection_converts_to_cyrillic(self, ru_en_table):
        # Classic real-world example: "ghbdtn" typed in EN layout was meant
        # to be "привет" typed in RU layout.
        assert convert_text("ghbdtn", ru_en_table) == "привет"

    def test_cyrillic_typed_selection_converts_to_latin(self, ru_en_table):
        assert convert_text("привет", ru_en_table) == "ghbdtn"

    def test_no_dictionary_or_word_validity_check_is_applied(self, ru_en_table):
        # "bad" is a real English word; its mechanical conversion is not a
        # real Russian word. AC 3 requires conversion to happen anyway, with
        # no judgment about whether the output makes sense.
        assert convert_text("bad", ru_en_table) == "ифв"

    def test_unmapped_characters_pass_through_unchanged(self, ru_en_table):
        # 't' and 'h' are in the fixture table; digits/space/'!'/'i' are not.
        assert convert_text("th 123!i", ru_en_table) == "ер 123!i"

    def test_case_is_preserved_per_character(self, ru_en_table):
        table_with_case = SubstitutionTable(
            name="ru-en",
            latin_to_cyrillic={"g": "п", "G": "П"},
            cyrillic_to_latin={"п": "g", "П": "G"},
        )
        assert convert_text("Gg", table_with_case) == "Пп"

    def test_empty_string_converts_to_empty_string(self, ru_en_table):
        assert convert_text("", ru_en_table) == ""


class TestSubstitutionTableIsImmutable:
    def test_substitution_table_fields_cannot_be_reassigned(self, ru_en_table):
        with pytest.raises(AttributeError):
            ru_en_table.name = "something-else"  # type: ignore[misc]
