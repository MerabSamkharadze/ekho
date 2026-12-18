"""Find where an entity's aliases occur in a transcript.

This is Phase 1's naive matcher. Phase 4 makes matching inflection-aware and tolerant of
recognition errors. ``tests/test_nlp_mentions.py`` is its specification.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Mention:
    """One occurrence of an alias: ``text[start:end]`` is the word or words as written."""

    start: int
    end: int
    alias: str


def find_mentions(text: str, aliases: Sequence[str]) -> list[Mention]:
    """Return the mentions of any of ``aliases`` in ``text``, in the order they occur.

    An alias matches where a word starts with it, so a case ending or a postposition may
    follow: "თიბისიმ" and "თიბისისთვის" are mentions of "თიბისი", and a mention covers the
    whole word. Letter case does not matter, an alias is plain text rather than a pattern, and
    where two aliases overlap, the longer one wins.

    Args:
        text: The transcript text to search.
        aliases: The names of one entity, in Georgian or Latin script.

    Returns:
        One ``Mention`` per occurrence, ordered by ``start``. Mentions never overlap.
    """
    if not aliases:
        return []
    # Where several aliases fit at one position, the regex takes the first alternative that
    # matches, so the longer aliases come first: "თიბისი ბანკი" wins over "თიბისი".
    longest_first = sorted(aliases, key=len, reverse=True)
    by_group = {f"alias{index}": alias for index, alias in enumerate(longest_first)}
    alternatives = "|".join(f"(?P<{group}>{re.escape(alias)})" for group, alias in by_group.items())
    # \b keeps an alias from matching inside a longer word, and \w* takes the rest of the word,
    # such as a case ending. In Python, \b and \w count Georgian letters as word characters.
    pattern = re.compile(rf"\b(?:{alternatives})\w*", re.IGNORECASE)
    return [
        Mention(match.start(), match.end(), _matched_alias(match, by_group))
        for match in pattern.finditer(text)
    ]


def _matched_alias(match: re.Match[str], by_group: Mapping[str, str]) -> str:
    """Return the alias whose group took part in ``match``."""
    return next(alias for group, alias in by_group.items() if match.group(group) is not None)
