import hashlib
from collections.abc import AsyncIterator, Callable
from pathlib import Path

import httpx
import pytest

from ekho.config import IngestSettings
from ekho.ingest.http import (
    USER_AGENT,
    HostNotAllowedError,
    ResponseTooLargeError,
    download,
    fetch,
    open_client,
)
from ekho.ingest.storage import AudioStore

SETTINGS = IngestSettings(allowed_domains=frozenset({"podbean.com"}))
AUDIO_URL = "https://mcdn.podbean.com/mf/web/abc/episode.mp3"
LIMIT = 1024

type Handler = Callable[[httpx.Request], httpx.Response]


def client_for(handler: Handler) -> httpx.AsyncClient:
    """An ingestion client whose requests never leave the process: ``handler`` answers them."""
    return open_client(SETTINGS, transport=httpx.MockTransport(handler))


async def streamed(*parts: bytes) -> AsyncIterator[bytes]:
    """A body that declares no length, so only counting its bytes can limit it."""
    for part in parts:
        yield part


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/feed.xml",
        "https://notpodbean.com/feed.xml",  # ends like the domain but is not a subdomain of it
    ],
)
async def test_a_host_outside_the_allowed_domains_is_never_contacted(url: str) -> None:
    contacted: list[httpx.URL] = []

    def handler(request: httpx.Request) -> httpx.Response:
        contacted.append(request.url)
        return httpx.Response(200)

    async with client_for(handler) as client:
        with pytest.raises(HostNotAllowedError):
            await fetch(client, url, LIMIT)

    assert contacted == []


async def test_a_redirect_out_of_the_allowed_domains_is_refused() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"Location": "https://example.com/episode.mp3"})

    async with client_for(handler) as client:
        with pytest.raises(HostNotAllowedError, match=r"example\.com"):
            await fetch(client, AUDIO_URL, LIMIT)


async def test_a_redirect_to_a_storage_subdomain_is_followed() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "mcdn.podbean.com":
            return httpx.Response(302, headers={"Location": "https://s411.podbean.com/e.mp3"})
        return httpx.Response(200, content=b"audio")

    async with client_for(handler) as client:
        assert await fetch(client, AUDIO_URL, LIMIT) == b"audio"


async def test_every_request_names_the_project_and_its_repository() -> None:
    user_agents: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        user_agents.append(request.headers["User-Agent"])
        return httpx.Response(200)

    async with client_for(handler) as client:
        await fetch(client, AUDIO_URL, LIMIT)

    assert user_agents == [USER_AGENT]
    assert USER_AGENT.startswith("ekho/")
    assert USER_AGENT.endswith("(+https://github.com/MerabSamkharadze/ekho)")


async def test_the_client_times_out_as_the_settings_say() -> None:
    async with open_client(IngestSettings(timeout_seconds=5)) as client:
        assert client.timeout == httpx.Timeout(5)


async def test_a_body_that_declares_a_length_over_the_limit_is_refused() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"x" * (LIMIT + 1))

    async with client_for(handler) as client:
        with pytest.raises(ResponseTooLargeError):
            await fetch(client, AUDIO_URL, LIMIT)


async def test_a_body_that_grows_past_the_limit_is_refused() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=streamed(b"x" * LIMIT, b"x"))

    async with client_for(handler) as client:
        with pytest.raises(ResponseTooLargeError):
            await fetch(client, AUDIO_URL, LIMIT)


async def test_an_error_status_is_raised() -> None:
    async with client_for(lambda _request: httpx.Response(404)) as client:
        with pytest.raises(httpx.HTTPStatusError):
            await fetch(client, AUDIO_URL, LIMIT)


async def test_a_download_is_stored_under_its_digest(tmp_path: Path) -> None:
    audio = b"ID3 not really an mp3"

    async with client_for(lambda _request: httpx.Response(200, content=audio)) as client:
        stored = await download(client, AUDIO_URL, AudioStore(tmp_path), LIMIT)

    assert stored.path == tmp_path / f"{hashlib.sha256(audio).hexdigest()}.mp3"
    assert stored.path.read_bytes() == audio


async def test_a_url_without_a_plain_suffix_gives_a_file_without_one(tmp_path: Path) -> None:
    audio = b"ID3 not really an mp3"

    async with client_for(lambda _request: httpx.Response(200, content=audio)) as client:
        url = "https://mcdn.podbean.com/stream?episode=7"
        stored = await download(client, url, AudioStore(tmp_path), LIMIT)

    assert stored.path.name == hashlib.sha256(audio).hexdigest()


async def test_a_refused_download_leaves_no_file(tmp_path: Path) -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=streamed(b"x" * LIMIT, b"x"))

    async with client_for(handler) as client:
        with pytest.raises(ResponseTooLargeError):
            await download(client, AUDIO_URL, AudioStore(tmp_path), LIMIT)

    assert list(tmp_path.iterdir()) == []
