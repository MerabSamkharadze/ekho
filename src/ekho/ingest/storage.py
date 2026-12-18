"""Content-addressed storage: every file is named by the SHA-256 of its bytes.

Saving the same bytes twice keeps one file, and a save that fails part-way leaves nothing behind.
File system calls run in worker threads, so the event loop keeps serving the network meanwhile.
"""

import asyncio
import hashlib
import os
import tempfile
from collections.abc import AsyncIterable
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

# A file still being written; it takes its digest as its name once it is complete.
PARTIAL_SUFFIX = ".part"


@dataclass(frozen=True, slots=True)
class StoredFile:
    """A complete file in the store."""

    path: Path
    sha256: str
    size: int


class AudioStore:
    """Downloaded audio, kept as content-addressed files in one folder."""

    def __init__(self, root: Path) -> None:
        """Keep the files in ``root``, which the first save creates."""
        self.root = root

    async def save(self, chunks: AsyncIterable[bytes], suffix: str = "") -> StoredFile:
        """Write ``chunks`` to a file named by their SHA-256 and ``suffix``, and return it."""
        partial, partial_file = await asyncio.to_thread(self._open_partial)
        digest = hashlib.sha256()
        size = 0
        try:
            with partial_file:
                async for chunk in chunks:
                    digest.update(chunk)
                    size += len(chunk)
                    await asyncio.to_thread(partial_file.write, chunk)
        except BaseException:
            await asyncio.to_thread(partial.unlink)
            raise
        stored = self.root / f"{digest.hexdigest()}{suffix}"
        await asyncio.to_thread(_keep, partial, stored)
        return StoredFile(path=stored, sha256=digest.hexdigest(), size=size)

    def _open_partial(self) -> tuple[Path, BinaryIO]:
        """Create the folder when needed, and a new partial file in it."""
        self.root.mkdir(parents=True, exist_ok=True)
        descriptor, name = tempfile.mkstemp(dir=self.root, suffix=PARTIAL_SUFFIX)
        return Path(name), os.fdopen(descriptor, "wb")


def _keep(partial: Path, stored: Path) -> None:
    """Name the complete file by its digest, or drop it if the store has those bytes."""
    if stored.exists():
        partial.unlink()
    else:
        partial.replace(stored)
