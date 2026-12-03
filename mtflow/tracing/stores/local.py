from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pfeed.io.sql_io import SqlIO

    from mtflow._pfeed_source.tracing.feed import MTFlowTracingFeed
    from mtflow.tracing.integrations.logfire.exporter import Trace

from mtflow.tracing.integrations.trackio import log_to_trackio
from mtflow.tracing.stores.base import BaseTracingStore
from mtflow.tracing.trace import (
    MTFlowMetricPoint,
    MTFlowSpan,
    MTFlowTrace,
)


class LocalTracingStore(BaseTracingStore):

    def __init__(self, io: SqlIO | None = None):
        self._io = io  # None means use the default SQLite file, opened on first use
        self._feed: MTFlowTracingFeed | None = None

    @property
    def io(self) -> SqlIO:
        if self._io is None:
            import pfeed as pe

            from mtflow import get_config

            # NOTE: resolved lazily, so mtflow.configure(data_path=...) takes effect
            # as long as it's called before the first trace is saved
            # TODO: confirm pe.SQLiteIO's signature when pfeed's io is ready
            self._io = pe.SQLiteIO(str(get_config().data_path / self.DEFAULT_DB_FILENAME))
        return self._io

    @property
    def feed(self) -> MTFlowTracingFeed:
        if self._feed is None:
            import pfeed as pe

            self._feed = pe.MTFlow(io=self.io).tracing_feed
        return self._feed

    def log_traces(self, traces: list[Trace]) -> None:
        trace_rows = [_to_trace_row(trace) for trace in traces]
        span_rows = [
            MTFlowSpan(
                trace_id=span['trace_id'],
                span_id=span['id'],
                parent_span_id=span['parent_id'],
                span_name=span['name'],
                start_time_ns=span['start_time'],
                end_time_ns=span['end_time'],
                duration_ms=span['duration_ms'],
                status=span['status'],
                error=span['error'],
                attributes=span['metadata'],
            )
            for trace in traces
            for span in trace['spans']
        ]
        self.feed.save_traces(trace_rows, span_rows)
        log_to_trackio(traces)  # TEMPORARY Trackio UI bridge, see mtflow.tracing.integrations.trackio

    def log_metrics(self, points: list[dict[str, Any]]) -> None:
        metric_points = [
            MTFlowMetricPoint(
                metric_name=point['name'],
                unit=point['unit'] or None,
                time_ns=point['time'],
                attributes=point['attributes'],
                value=point.get('value'),
                count=point.get('count'),
                sum=point.get('sum'),
                min=point.get('min'),
                max=point.get('max'),
            )
            for point in points
        ]
        self.feed.save_metric_points(metric_points)


def _to_trace_row(trace: Trace) -> MTFlowTrace:
    '''A trace's row, with its top-level span's name, times and status; a trace that never finished has none.'''
    spans = trace['spans']
    top_span = next((span for span in spans if span['parent_id'] is None), None)
    if top_span is None:
        return MTFlowTrace(
            trace_id=trace['trace_id'],
            run_id=trace['run_id'],
            is_complete=trace['is_complete'],
            start_time_ns=min(span['start_time'] for span in spans),
        )
    return MTFlowTrace(
        trace_id=trace['trace_id'],
        trace_name=top_span['name'],
        run_id=trace['run_id'],
        is_complete=trace['is_complete'],
        start_time_ns=top_span['start_time'],
        end_time_ns=top_span['end_time'],
        duration_ms=top_span['duration_ms'],
        status=top_span['status'],
        error=top_span['error'],
    )
