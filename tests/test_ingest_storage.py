import hashlib
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from ekho.ingest.storage import AudioStore, StoredFile


async def chunks(*parts: bytes) -> AsyncIterator[bytes]:
    for part in parts:
        yield part


async def test_a_saved_file_is_named_by_the_sha256_of_its_bytes(tmp_path: Path) -> None:
    store = AudioStore(tmp_path / "audio")

    stored = await store.save(chunks(b"first ", b"second"), ".mp3")

    digest = hashlib.sha256(b"first second").hexdigest()
    assert stored == StoredFile(path=tmp_path / "audio" / f"{digest}.mp3", sha256=digest, size=12)
    assert stored.path.read_bytes() == b"first second"


async def test_the_same_bytes_are_stored_once(tmp_path: Path) -> None:
    store = AudioStore(tmp_path)

    first = await store.save(chunks(b"same"), ".mp3")
    second = await store.save(chunks(b"same"), ".mp3")

    assert second == first
    assert list(tmp_path.iterdir()) == [first.path]


async def test_a_save_that_fails_part_way_leaves_nothing_behind(tmp_path: Path) -> None:
    async def broken() -> AsyncIterator[bytes]:
        yield b"the first part of the audio"
        raise ConnectionError

    with pytest.raises(ConnectionError):
        await AudioStore(tmp_path).save(broken(), ".mp3")

    assert list(tmp_path.iterdir()) == []
