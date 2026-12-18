from datetime import UTC, datetime

import pytest

from ekho.ingest.feed import Episode, FeedError, parse_feed, select_episode

# A made-up show in the shape of a Podbean feed: items out of date order, one without audio.
FEED = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>A test show</title>
    <item>
      <title>Second episode</title>
      <guid isPermaLink="false">show-2</guid>
      <pubDate>Wed, 02 Dec 2026 18:47:22 +0300</pubDate>
      <enclosure url="https://mcdn.podbean.com/mf/web/b/2.mp3" type="audio/mpeg" length="2000"/>
    </item>
    <item>
      <title>A note without audio</title>
      <guid isPermaLink="false">show-note</guid>
      <pubDate>Thu, 03 Dec 2026 10:00:00 +0300</pubDate>
    </item>
    <item>
      <title>Third episode</title>
      <guid isPermaLink="false">show-3</guid>
      <pubDate>Fri, 11 Dec 2026 09:00:00 +0000</pubDate>
      <enclosure url="https://mcdn.podbean.com/mf/web/c/3.mp3" type="audio/mpeg" length="3000"/>
    </item>
    <item>
      <title>First episode</title>
      <guid isPermaLink="false">show-1</guid>
      <pubDate>Mon, 30 Nov 2026 08:00:00 +0000</pubDate>
      <enclosure url="https://mcdn.podbean.com/mf/web/a/1.mp3" type="audio/mpeg" length="1000"/>
    </item>
  </channel>
</rss>
"""


def test_episodes_with_audio_are_listed_newest_first() -> None:
    assert [episode.guid for episode in parse_feed(FEED)] == ["show-3", "show-2", "show-1"]


def test_an_episode_has_its_audio_url_and_its_time_in_utc() -> None:
    assert parse_feed(FEED)[1] == Episode(
        guid="show-2",
        title="Second episode",
        published=datetime(2026, 12, 2, 15, 47, 22, tzinfo=UTC),
        audio_url="https://mcdn.podbean.com/mf/web/b/2.mp3",
    )


@pytest.mark.parametrize(
    ("choice", "guid"), [("1", "show-3"), ("3", "show-1"), ("show-2", "show-2")]
)
def test_an_episode_is_chosen_by_position_or_by_guid(choice: str, guid: str) -> None:
    assert select_episode(parse_feed(FEED), choice).guid == guid


@pytest.mark.parametrize("choice", ["0", "4", "-1", "show-9"])
def test_a_choice_that_names_no_episode_says_what_would(choice: str) -> None:
    with pytest.raises(FeedError, match="from 1 to 3"):
        select_episode(parse_feed(FEED), choice)


@pytest.mark.parametrize("document", [b"<html><body>Not found</body></html>", b"not xml at all"])
def test_a_document_that_is_not_a_feed_is_an_error(document: bytes) -> None:
    with pytest.raises(FeedError):
        parse_feed(document)
