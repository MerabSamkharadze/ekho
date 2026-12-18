# Sources

Ekho takes audio only from sources that are meant to be downloaded. Before a source is added, its
terms and its robots.txt are checked and recorded here. A source whose terms are unclear is not added.

## How Ekho treats every source

- **Polite client:** a User-Agent that names the project and its repository (no personal data),
  per-host rate limits, `Retry-After` honored, conditional GET (ETag, Last-Modified), timeouts, size
  limits, and a host allowlist.
- **Local by default:** audio and transcripts stay on the machine that processed them, with a
  retention setting. They are never committed to this repository.
- **Short quotes, with a link:** the documentation and the demo show short snippets that link back to
  the original episode at the right second.
- **Evaluation data by reference:** labels are stored as episode GUID, start and end in milliseconds,
  and the label; the text is rebuilt locally from the source.
- **YouTube:** the official Data API for metadata only. Media is never downloaded.

## In use

### NEXT.On.ge: „შემდეგი პოდკასტი"

Checked 2026-12-16. A Georgian-language technology podcast with long interviews, often with people
from Georgian companies.

- **Feed:** `https://feed.podbean.com/nextonge/feed.xml` (hosted by Podbean; audio on
  `mcdn.podbean.com`). On the day of the check it listed 100 episodes, from 2021-06-24 to 2026-12-02.
- **Hosts:** `mcdn.podbean.com` redirects every download to a numbered storage host, such as
  `s411.podbean.com` on 2026-12-18, so Ekho allows the `podbean.com` domain with its subdomains
  (`EKHO_INGEST__ALLOWED_DOMAINS`) rather than single hosts.
- **robots.txt:** `on.ge` allows everything (`User-agent: *` / `Disallow:` empty). `feed.podbean.com`
  and `mcdn.podbean.com` disallow only site pages (search, profiles, directory downloads), not feeds
  or media.
- **Terms:** On.ge's [user agreement](https://on.ge/terms), section 5, says that its content, audio
  included, „განკუთვნილია თქვენი პერსონალური, არაკომერციული გამოყენებისთვის" (is intended for your
  personal, non-commercial use), and that its prohibition on reproducing, storing or publishing the
  content „არ ეხება კონტენტით სარგებლობას მხოლოდ პერსონალური, არაკომერციული გამოყენებისთვის" (does
  not apply to use solely for personal, non-commercial purposes). Its
  [reuse policy](https://on.ge/reuse) allows quotation „მინიმალური მოცულობით და ორიგინალ მასალაზე
  მოქმედი ბმულის მითითებით" (in minimal volume, with a working link to the original).
- **How Ekho uses it:** downloads episodes through the public feed as a podcast app does; processes
  them locally for this non-commercial, open-source project; publishes only short quotes with a link
  to the episode; keeps evaluation labels as references.

### The author's own recordings

Local files through `ekho ingest file`. Recordings that the author makes for tests are published in
this repository under the license stated next to them.

## Considered and not added

| Source | Checked | Why it is not added |
|---|---|---|
| „მეცნიერება ყველასათვის" (Juansher Jejelava, SoundCloud RSS) | 2026-12-16 | robots.txt has no rules, but the feed says only "All rights reserved" and no terms grant any use: unclear. Revisit after v0.1 by asking the author. |
| Radio Tavisupleba (RFE/RL Georgian service, podcast RSS) | 2026-12-16 | robots.txt allows `/podcast/?zoneId=…`, but the [terms](https://about.rferl.org/use-our-content/) say: "No broadcast, rebroadcast, or other use of streamed or on-demand audio … is permitted without the express, written authorization of RFE/RL, Inc.", and "The use of RFE/RL content to train artificial intelligence (AI) systems is prohibited." Not without written permission; revisit after v0.1. |
| Georgian Public Broadcaster podcasts (`1tvpodcast.ge`) | 2026-12-16 | The domain did not resolve at the time of the check. |
| „პირადი საქმე" (64 Project, RSS) | 2026-12-16 | Episodes include third-party news footage, whose rights are unclear. |

## Evaluation datasets (planned)

FLEURS Georgian (CC BY 4.0, with attribution) and Common Voice Georgian (CC0) for speech-recognition
accuracy. Their licenses are checked again, and recorded here, when the evaluation is built.
