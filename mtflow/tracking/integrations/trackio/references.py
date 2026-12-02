'''A file:// reference handler for Trackio that takes each reference's digest from mtflow instead of hashing the files.

NOTE: imports trackio at module level, so it must only be imported after TRACKIO_DIR is configured,
see mtflow.tracking.integrations.trackio.
'''

from __future__ import annotations

from typing import TYPE_CHECKING, override

if TYPE_CHECKING:
    from collections.abc import Generator

from contextlib import contextmanager
from pathlib import Path

from trackio.references import (
    FileHandler,
    ResolvedReference,
    local_path_from_file_uri,
    register_reference_handler,
)
from trackio.typehints import ETag


class DigestFileHandler(FileHandler):
    '''Resolves the file:// paths given a digest by digest(), every other URI is left to Trackio's own handlers.

    A dir is still expanded into one reference per file by Trackio's FileHandler, but no file is read:
    every file gets the given digest, so the digest alone (with the paths) decides whether
    Trackio reuses the artifact's latest version or creates a new one.
    '''

    def __init__(self) -> None:
        self._digests: dict[Path, str] = {}

    @contextmanager
    def digest(self, path: Path, digest: str) -> Generator[None]:
        '''Within the block, references to `path` (a file or dir) resolve with `digest`.'''
        path = path.resolve()
        self._digests[path] = digest
        try:
            yield
        finally:
            self._digests.pop(path, None)

    @override
    def matches(self, scheme: str, uri: str) -> bool:
        return scheme == 'file' and local_path_from_file_uri(uri).resolve() in self._digests

    @override
    def resolve(self, uri: str, checksum: bool, max_objects: int) -> list[ResolvedReference]:
        digest = ETag(self._digests[local_path_from_file_uri(uri).resolve()])
        # checksum=False: lists the files with their sizes without reading them
        entries = super().resolve(uri, checksum=False, max_objects=max_objects)
        return [entry._replace(digest=digest) for entry in entries]


# registered once, ahead of Trackio's built-in handlers, when this module is first imported
DIGEST_FILE_HANDLER = DigestFileHandler()
register_reference_handler(DIGEST_FILE_HANDLER)
