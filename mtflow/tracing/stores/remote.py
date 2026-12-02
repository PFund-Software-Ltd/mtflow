from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from mtflow.tracing.exporter import Trace

from mtflow.tracing.stores.base import BaseTracingStore


class RemoteTracingStore(BaseTracingStore):
    def __init__(self, server_url: str):
        self._server_url = server_url

    def log_traces(self, traces: list[Trace]) -> None:
        raise NotImplementedError  # TODO

    def log_records(self, records: list[dict[str, Any]]) -> None:
        raise NotImplementedError  # TODO

    def log_metrics(self, points: list[dict[str, Any]]) -> None:
        raise NotImplementedError  # TODO
