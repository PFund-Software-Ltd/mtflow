from __future__ import annotations
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Generator
    from pfeed._io.database_io import DatabaseIO, DBConnection

import threading
from contextlib import contextmanager

# TODO: pfeed.storages and pfeed.enums.DataStorage were removed in pfeed's IO refactor
# from pfeed.storages.database_storage import DatabaseStorage
# from pfeed.enums import DataStorage

from mtflow.enums import Database


# Passed to the driver's connect(). Connection-level only, never schema.
_CONNECT_OPTIONS: dict[Database, dict[str, Any]] = {
    # The connection is opened on whichever thread built MTFlowDatabase but
    # used from others: litestar runs the sync REST handlers in a threadpool,
    # and the metrics sender has its own thread. Without this, every
    # cross-thread call raises ProgrammingError.
    Database.SQLITE: {'check_same_thread': False},
}


class MTFlowDatabase:
    def __init__(self, storage: Database, database_uri: str):
        self._storage: Database = storage
        self._uri = database_uri
        self._backend: DatabaseStorage = self._create_storage_backend(storage)
        self._conn = self.io.connect(database_uri)
        self._lock = threading.RLock()

    @property
    def uri(self) -> str:
        return self._uri

    @property
    def storage(self) -> Database:
        return self._storage

    @property
    def io(self) -> DatabaseIO:
        # DatabaseStorage.io lazily creates the backend's only supported IO.
        # Accessing the private _io attribute here returned None on a fresh
        # backend, making every MTFlowClient fail during construction.
        return self._backend.io

    @property
    def conn(self) -> DBConnection:
        '''Single statements only. Anything multi-statement goes through
        transaction(), otherwise threads interleave inside it.'''
        return self._conn

    @contextmanager
    def transaction(self) -> Generator[DBConnection]:
        '''Atomic unit of work: commits on success, rolls back on exception.

        check_same_thread=False only removes the check, it does not serialize
        anything. sqlite serializes individual statements for us, but nothing
        stops two threads interleaving *within* one transaction on a shared
        connection, where either one's commit publishes the other's half-
        written work. The lock is what prevents that.

        RLock because this nests: a store method holding it may call another
        that opens one. sqlite has no nested transactions, so the inner block
        joins the outer -- with a plain Lock it would deadlock instead.
        '''
        with self._lock:
            with self._conn:
                yield self._conn

    def _create_storage_backend(self, storage: Database) -> DatabaseStorage:
        from pfeed._io.io_config import IOConfig
        from pfeed.storages.storage_config import StorageConfig

        storage_config = StorageConfig(
            storage=storage,
            data_path=self._uri,
        )
        Storage = DataStorage[storage_config.storage].storage_class
        if not issubclass(Storage, DatabaseStorage):
            raise TypeError(
                f'{storage_config.storage} is not a database storage'
            )
        backend = Storage.from_storage_config(storage_config)
        # with_io mutates and returns self. Doing it here rather than letting
        # the .io property lazily build a default IOConfig is the only way to
        # get connect options through to the driver.
        backend.with_io(IOConfig(connect_options=_CONNECT_OPTIONS.get(storage, {})))
        return backend

    def close(self) -> None:
        self.io.disconnect()
