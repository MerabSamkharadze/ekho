"""Podcast feeds: the episodes they list with audio, and the one to process."""

import calendar
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import feedparser

from ekho.ingest import IngestError


class FeedError(IngestError):
    """A document that is not a feed, or a choice that names no episode in it."""


@dataclass(frozen=True, slots=True)
class Episode:
    """A feed item with audio."""

    guid: str
    title: str
    published: datetime
    audio_url: str


def parse_feed(document: bytes) -> list[Episode]:
    """Return the episodes with audio in an RSS or Atom ``document``, newest first."""
    parsed = feedparser.parse(document)
    if not parsed.version:
        msg = "the document is not an RSS or Atom feed"
        raise FeedError(msg)
    episodes = [episode for entry in parsed.entries if (episode := _episode(entry)) is not None]
    return sorted(episodes, key=lambda episode: episode.published, reverse=True)


def select_episode(episodes: Sequence[Episode], choice: str) -> Episode:
    """Return the episode with GUID ``choice``, or the ``choice``-th newest ("1": the newest)."""
    for episode in episodes:
        if episode.guid == choice:
            return episode
    if choice.isdecimal() and 1 <= int(choice) <= len(episodes):
        return episodes[int(choice) - 1]
    msg = f"no episode {choice!r}: give a GUID or a number from 1 to {len(episodes)}"
    raise FeedError(msg)


def _episode(entry: Any) -> Episode | None:  # feedparser's entries are untyped dictionaries
    """Turn a feed entry into an episode; ``None`` when it lacks a GUID, a date or audio."""
    audio = [
        link for link in entry.get("enclosures", []) if link.get("type", "").startswith("audio/")
    ]
    # feedparser gives every date as a time.struct_time in UTC.
    published = entry.get("published_parsed") or entry.get("updated_parsed")
    if not (entry.get("id") and published and audio):
        return None
    return Episode(
        guid=str(entry["id"]),
        title=str(entry.get("title", "")),
        published=datetime.fromtimestamp(calendar.timegm(published), tz=UTC),
        audio_url=str(audio[0]["href"]),
    )
