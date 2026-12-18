"""Find where an entity's aliases occur in a transcript.

This is Phase 1's naive matcher. Phase 4 makes matching inflection-aware and tolerant of
recognition errors. ``tests/test_nlp_mentions.py`` is its specification.
"""

from collections.abc import Sequence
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
    raise NotImplementedError
