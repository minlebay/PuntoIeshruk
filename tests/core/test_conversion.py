"""Tests for the pure conversion engine (Architecture AD-1: no display
server needed to run these — that's the entire point of keeping core/
OS-independent).

Covers Story 1.1's AC 1 (Latin selection -> Cyrillic conversion) and AC 3
(no dictionary/word-validity check), and Story 1.3's per-segment,
table-aware segmentation (AC 1-3) which supersedes the old whole-string
`detect_direction()` mechanism.
"""

from __future__ import annotations

import pytest

from puntoieshruk.core.conversion import (
    Script,
    SubstitutionTable,
    convert_text,
    segment_by_script,
    segment_for_conversion,
)


@pytest.fixture
def ru_en_table() -> SubstitutionTable:
    return SubstitutionTable(
        name="ru-en",
        latin_to_cyrillic={
            "g": "п", "h": "р", "b": "и", "d": "в", "t": "е", "n": "т",
            "a": "ф", "e": "у", "[": "х",
        },
        cyrillic_to_latin={
            "п": "g", "р": "h", "и": "b", "в": "d", "е": "t", "т": "n",
            "ф": "a", "у": "e", "х": "[",
        },
    )


def _simple_classifier(char: str) -> Script:
    """A table-independent classifier for segment_by_script's own generic
    tests — the same shape the injection-side classifier will use in
    adapters/x11/text_injector.py (Cyrillic-block -> CYRILLIC, other
    alphabetic -> LATIN, else NEUTRAL)."""
    if 0x0400 <= ord(char) <= 0x04FF:
        return Script.CYRILLIC
    if char.isalpha():
        return Script.LATIN
    return Script.NEUTRAL


class TestSegmentByScript:
    def test_empty_string_has_no_segments(self):
        assert segment_by_script("", _simple_classifier) == []

    def test_single_script_run_is_one_segment(self):
        assert segment_by_script("hello", _simple_classifier) == [(Script.LATIN, "hello")]

    def test_alternating_scripts_produce_separate_segments(self):
        assert segment_by_script("helloпривет", _simple_classifier) == [
            (Script.LATIN, "hello"),
            (Script.CYRILLIC, "привет"),
        ]

    def test_neutral_run_between_differing_segments_attaches_forward(self):
        assert segment_by_script("hello привет", _simple_classifier) == [
            (Script.LATIN, "hello"),
            (Script.CYRILLIC, " привет"),
        ]

    def test_neutral_run_between_same_script_segments_coalesces(self):
        # The critical case flagged during story review: a space between
        # two Latin runs must NOT split them into separate segments.
        assert segment_by_script("hello world", _simple_classifier) == [
            (Script.LATIN, "hello world"),
        ]

    def test_trailing_neutral_run_attaches_to_last_segment(self):
        assert segment_by_script("hello!!!", _simple_classifier) == [
            (Script.LATIN, "hello!!!"),
        ]

    def test_leading_neutral_run_attaches_to_first_segment(self):
        assert segment_by_script("!!!hello", _simple_classifier) == [
            (Script.LATIN, "!!!hello"),
        ]

    def test_all_neutral_string_is_single_neutral_segment(self):
        assert segment_by_script("12345", _simple_classifier) == [
            (Script.NEUTRAL, "12345"),
        ]

    def test_three_segments_where_first_and_third_share_script(self):
        # Cyrillic -> Latin -> Cyrillic: the exact shape that would trip up
        # a layout-switch implementation comparing against a frozen
        # "original" state instead of a running one (see text_injector).
        assert segment_by_script("приветhelloпока", _simple_classifier) == [
            (Script.CYRILLIC, "привет"),
            (Script.LATIN, "hello"),
            (Script.CYRILLIC, "пока"),
        ]


class TestSegmentForConversion:
    def test_punctuation_position_key_is_script_bearing_not_neutral(self, ru_en_table):
        # '[' is a LATIN table key (-> 'х'), not alphabetic — must be
        # classified as LATIN by table-membership, not NEUTRAL.
        assert segment_for_conversion("[", ru_en_table) == [(Script.LATIN, "[")]

    def test_punctuation_position_key_coalesces_with_adjacent_same_script(self, ru_en_table):
        # '[' is LATIN (table key); 'b' and 'a' are also LATIN table keys —
        # must be ONE Latin segment, not split around the bracket.
        assert segment_for_conversion("ba[d", ru_en_table) == [
            (Script.LATIN, "ba[d"),
        ]

    def test_mixed_table_aware_segmentation(self, ru_en_table):
        assert segment_for_conversion("bad привет", ru_en_table) == [
            (Script.LATIN, "bad"),
            (Script.CYRILLIC, " привет"),
        ]


class TestConvertText:
    def test_latin_typed_selection_converts_to_cyrillic(self, ru_en_table):
        # Classic real-world example: "ghbdtn" typed in EN layout was meant
        # to be "привет" typed in RU layout.
        assert convert_text("ghbdtn", ru_en_table) == "привет"

    def test_cyrillic_typed_selection_converts_to_latin(self, ru_en_table):
        assert convert_text("привет", ru_en_table) == "ghbdtn"

    def test_no_dictionary_or_word_validity_check_is_applied(self, ru_en_table):
        # "bad" is a real English word; its mechanical conversion is not a
        # real Russian word. AC 3 requires conversion to happen anyway.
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

    # --- Story 1.3: mixed-segment conversion (AC 1, 2, 3) ---

    def test_mixed_selection_converts_each_segment_by_its_own_script(self, ru_en_table):
        # AC 1 — "bad" (Latin) and "привет" (Cyrillic) each convert
        # independently, not the whole string flipped one way.
        assert convert_text("bad привет", ru_en_table) == "ифв ghbdtn"

    def test_latin_fragment_adjacent_to_cyrillic_is_mangled_not_preserved(self, ru_en_table):
        # AC 2 — "bad" looks like a deliberately-typed English word, but
        # there is no whitelist: adjacent to Cyrillic text, it still
        # converts along with the rest.
        assert convert_text("привет bad", ru_en_table) == "ghbdtn ифв"

    def test_three_segments_first_and_third_share_script(self, ru_en_table):
        assert convert_text("привет bad тевирп", ru_en_table) == "ghbdtn ифв ntdbhg"


class TestSubstitutionTableIsImmutable:
    def test_substitution_table_fields_cannot_be_reassigned(self, ru_en_table):
        with pytest.raises(AttributeError):
            ru_en_table.name = "something-else"  # type: ignore[misc]
