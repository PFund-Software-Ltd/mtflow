from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mtflow.enums import Database
    from mtflow.tracking.stores.base import BaseTrackingStore

from mtflow.tracking.stores.local import LocalTrackingStore
from mtflow.tracking.stores.remote import RemoteTrackingStore


def create_tracking_store(
    *,
    server_url: str | None,
    database: Database,
    database_uri: str,
) -> BaseTrackingStore:
    '''Pick the store implementation for this process.

    The server_url vs database_uri decision lives here and nowhere else: with a
    server_url this process is a proxy in front of one, without it this process
    IS the source of truth. The server itself calls this with server_url=None.
    '''
    from mtflow.db import MTFlowDatabase

    if server_url:
        return RemoteTrackingStore(server_url)
    return LocalTrackingStore(
        MTFlowDatabase(storage=database, database_uri=database_uri)
    )


__all__ = [
    "LocalTrackingStore",
    "RemoteTrackingStore",
    "create_tracking_store",
]
