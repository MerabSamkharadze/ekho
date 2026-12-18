"""HTTP for ingestion: allowed domains only, a timeout on every step, a size limit on every body.

``open_client`` returns an ``httpx.AsyncClient`` that refuses any request to a host outside the
allowed domains, redirects included, and names the project and its repository in its User-Agent.
"""

import re
from collections.abc import AsyncIterator
from importlib.metadata import metadata
from pathlib import PurePosixPath

import httpx
import structlog

from ekho.config import IngestSettings
from ekho.ingest import IngestError
from ekho.ingest.storage import AudioStore, StoredFile

log = structlog.get_logger(__name__)

# A file name suffix worth keeping from a URL, such as ".mp3".
_PLAIN_SUFFIX = re.compile(r"\.[a-z0-9]{1,5}")


class HostNotAllowedError(IngestError):
    """A request, or a redirect, would leave the allowed domains."""

    def __init__(self, host: str) -> None:
        """Name the refused host and the setting that would allow it."""
        super().__init__(f"{host} is not in EKHO_INGEST__ALLOWED_DOMAINS")


class ResponseTooLargeError(IngestError):
    """A response body is larger than its limit."""

    def __init__(self, url: httpx.URL, max_bytes: int) -> None:
        """Name the URL and the limit it exceeds."""
        super().__init__(f"{url} is larger than {max_bytes} bytes")


def _user_agent() -> str:
    """Name the project, its version and its repository, as a polite client does."""
    project = metadata("ekho")
    urls = dict(entry.split(", ", 1) for entry in project.get_all("Project-URL") or [])
    return f"ekho/{project['Version']} (+{urls['Repository']})"


USER_AGENT = _user_agent()


class AllowlistTransport(httpx.AsyncBaseTransport):
    """A transport that refuses every request to a host outside the allowed domains."""

    def __init__(self, allowed_domains: frozenset[str], wrapped: httpx.AsyncBaseTransport) -> None:
        """Send the allowed requests through ``wrapped``."""
        self._allowed_domains = allowed_domains
        self._wrapped = wrapped

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        """Refuse ``request`` unless its host is an allowed domain or a subdomain of one."""
        host = request.url.host
        if not any(
            host == domain or host.endswith(f".{domain}") for domain in self._allowed_domains
        ):
            raise HostNotAllowedError(host)
        return await self._wrapped.handle_async_request(request)

    async def aclose(self) -> None:
        """Close the wrapped transport."""
        await self._wrapped.aclose()


def open_client(
    settings: IngestSettings, transport: httpx.AsyncBaseTransport | None = None
) -> httpx.AsyncClient:
    """Return a client for ingestion; ``transport`` stands in for the network, as in tests."""
    network = transport or httpx.AsyncHTTPTransport()
    return httpx.AsyncClient(
        transport=AllowlistTransport(settings.allowed_domains, network),
        timeout=settings.timeout_seconds,
        follow_redirects=True,
        headers={"User-Agent": USER_AGENT},
    )


async def fetch(client: httpx.AsyncClient, url: str, max_bytes: int) -> bytes:
    """Return the body at ``url``, refusing it once it is larger than ``max_bytes``."""
    async with client.stream("GET", url) as response:
        response.raise_for_status()
        return b"".join([chunk async for chunk in _limited(response, max_bytes)])


async def download(
    client: httpx.AsyncClient, url: str, store: AudioStore, max_bytes: int
) -> StoredFile:
    """Stream the body at ``url`` into ``store``; refuse it once it exceeds ``max_bytes``."""
    async with client.stream("GET", url) as response:
        response.raise_for_status()
        suffix = PurePosixPath(response.url.path).suffix.lower()
        kept_suffix = suffix if _PLAIN_SUFFIX.fullmatch(suffix) else ""
        stored = await store.save(_limited(response, max_bytes), kept_suffix)
    log.info("downloaded", url=url, sha256=stored.sha256, size=stored.size)
    return stored


async def _limited(response: httpx.Response, max_bytes: int) -> AsyncIterator[bytes]:
    """Yield the body of ``response``, refusing it as soon as it is larger than ``max_bytes``."""
    declared = response.headers.get("Content-Length", "")
    if declared.isdecimal() and int(declared) > max_bytes:
        raise ResponseTooLargeError(response.url, max_bytes)
    received = 0
    async for chunk in response.aiter_bytes():
        received += len(chunk)
        if received > max_bytes:
            raise ResponseTooLargeError(response.url, max_bytes)
        yield chunk
