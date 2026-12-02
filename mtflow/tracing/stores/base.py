from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from mtflow.tracing.exporter import Trace

from abc import ABC, abstractmethod


class BaseTracingStore(ABC):
    DEFAULT_DB_FILENAME = 'mtflow.db'

    @abstractmethod
    def log_traces(self, traces: list[Trace]) -> None:
        '''Saves a batch of finished traces, see mtflow.tracing.exporter.TraceExporter.'''

    @abstractmethod
    def log_records(self, records: list[dict[str, Any]]) -> None:
        '''Saves a batch of OTel log records, see mtflow.tracing.exporter.to_log_record_dict().'''

    @abstractmethod
    def log_metrics(self, points: list[dict[str, Any]]) -> None:
        '''Saves Logfire metrics' data points, see mtflow.tracing.exporter.MetricsExporter.'''
