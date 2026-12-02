from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pfeed.io.sql_io import SqlIO

    from mtflow.tracing.stores.base import BaseTracingStore

from mtflow.tracing.stores.local import LocalTracingStore
from mtflow.tracing.stores.remote import RemoteTracingStore

__all__ = [
    "LocalTracingStore",
    "RemoteTracingStore",
    "create_tracing_store",
]


def create_tracing_store(server_url: str | None = None, io: SqlIO | None = None) -> BaseTracingStore:
    '''The only place that decides local vs remote tracing, used by MTFlowClient and enable_tracing().'''
    if server_url:
        return RemoteTracingStore(server_url)
    return LocalTracingStore(io)
