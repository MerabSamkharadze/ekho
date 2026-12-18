import pytest

from ekho.nlp.mentions import Mention, find_mentions

TBC = "თიბისი"
TBC_BANK = "თიბისი ბანკი"
BANK_OF_GEORGIA = "საქართველოს ბანკი"
LIBERTY = "ლიბერთი"


def test_an_alias_is_found_as_a_whole_word() -> None:
    assert find_mentions("დღეს თიბისი ახალ სერვისს წარადგენს", [TBC]) == [Mention(5, 11, TBC)]


@pytest.mark.parametrize(
    ("text", "end"),
    [
        ("თიბისიმ მოგება გაზარდა", 7),
        ("თიბისის აქციები გაძვირდა", 7),
        ("თიბისიში ანგარიში გავხსენი", 8),
        ("თიბისისთვის ეს კარგი წელი იყო", 11),
    ],
)
def test_a_case_ending_or_postposition_is_part_of_the_mention(text: str, end: int) -> None:
    assert find_mentions(text, [TBC]) == [Mention(0, end, TBC)]


def test_a_multi_word_alias_covers_both_words() -> None:
    text = "საქართველოს ბანკის ახალი აპლიკაცია"

    assert find_mentions(text, [BANK_OF_GEORGIA]) == [Mention(0, 18, BANK_OF_GEORGIA)]


@pytest.mark.parametrize(
    "text",
    [
        "საქართველოს ბანკებმა მოგება გაზარდეს",  # Georgia's banks: a plural, not the bank
        "საქართველოს ეროვნულმა ბანკმა განაკვეთი შეინარჩუნა",  # the National Bank, not the bank
    ],
)
def test_a_lookalike_is_not_a_mention(text: str) -> None:
    assert find_mentions(text, [BANK_OF_GEORGIA]) == []


def test_an_alias_inside_a_longer_word_is_not_a_mention() -> None:
    # Basisbank is another bank: "ბანკი" is inside the word, not at its start.
    assert find_mentions("ბაზისბანკის ფილიალი", ["ბანკი"]) == []


def test_the_longer_alias_wins_where_two_overlap() -> None:
    aliases = [TBC, TBC_BANK]

    assert find_mentions("თიბისი ბანკის ფილიალი", aliases) == [Mention(0, 13, TBC_BANK)]
    assert find_mentions("თიბისი ბანკმა", aliases) == [Mention(0, 6, TBC)]


def test_every_occurrence_is_found_in_text_order() -> None:
    text = "თიბისი და ლიბერთი, შემდეგ ისევ თიბისი"

    assert find_mentions(text, [LIBERTY, TBC]) == [
        Mention(0, 6, TBC),
        Mention(10, 17, LIBERTY),
        Mention(31, 37, TBC),
    ]


def test_letter_case_does_not_matter() -> None:
    assert find_mentions("ახალი TBC ფილიალი", ["tbc"]) == [Mention(6, 9, "tbc")]


def test_an_alias_is_plain_text_not_a_pattern() -> None:
    alias = "ს.ს. ლიბერთი"  # ს.ს.: the Georgian abbreviation for a joint-stock company

    assert find_mentions("სასა ლიბერთი", [alias]) == []
    assert find_mentions("ს.ს. ლიბერთის ანგარიში", [alias]) == [Mention(0, 13, alias)]


@pytest.mark.parametrize(("text", "aliases"), [("", [TBC]), (TBC, [])])
def test_no_text_or_no_aliases_gives_no_mentions(text: str, aliases: list[str]) -> None:
    assert find_mentions(text, aliases) == []


@pytest.mark.xfail(reason="Phase 4: a consonant stem drops its final ი (ბანკი → ბანკმა)")
def test_an_inflected_stem_is_still_a_mention() -> None:
    expected = [Mention(0, 18, BANK_OF_GEORGIA)]

    assert find_mentions("საქართველოს ბანკმა", [BANK_OF_GEORGIA]) == expected
