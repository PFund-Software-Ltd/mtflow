from __future__ import annotations

from typing import TYPE_CHECKING, Any, TypedDict

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

    from opentelemetry.sdk._logs import ReadableLogRecord
    from opentelemetry.sdk.metrics.export import MetricsData
    from opentelemetry.sdk.trace import ReadableSpan

import logging
from collections import defaultdict

from opentelemetry.sdk._logs.export import LogRecordExporter, LogRecordExportResult
from opentelemetry.sdk.metrics import (
    Counter,
    Histogram,
    ObservableCounter,
    ObservableGauge,
    ObservableUpDownCounter,
    UpDownCounter,
)
from opentelemetry.sdk.metrics.export import (
    AggregationTemporality,
    MetricExporter,
    MetricExportResult,
)
from opentelemetry.sdk.trace.export import SpanExporter, SpanExportResult
from opentelemetry.trace import StatusCode

from mtflow.tracing.integrations.logfire.run_tagger import RUN_ID_ATTRIBUTE

_logger = logging.getLogger('mtflow')


class Trace(TypedDict):
    '''A trace handed to the tracing store, see TraceExporter.'''

    trace_id: str
    # the run active when the trace started, None if there was none, see RunTagger
    run_id: str | None
    # False when the trace never finished, e.g. the process exited in the middle of it
    is_complete: bool
    # inner spans first, the top-level span last (when the trace is complete)
    spans: list[dict[str, Any]]


# the tracing store's methods the exporters write through, see BaseTracingStore
type LogTraces = Callable[[list[Trace]], None]
type LogRecords = Callable[[list[dict[str, Any]]], None]
type LogMetrics = Callable[[list[dict[str, Any]]], None]


def _hex_id(id_: int, length: int = 16) -> str:
    return format(id_, f'0{length}x')


def to_span_dict(span: ReadableSpan) -> dict[str, Any]:
    '''A finished span as a plain dict, keyed like a span of trackio.Trace, plus trace_id.'''
    context = span.get_span_context()
    assert context is not None, 'a finished span always has a context'
    start_ns, end_ns = span.start_time or 0, span.end_time or 0
    is_error = span.status.status_code is StatusCode.ERROR
    return {
        'trace_id': _hex_id(context.trace_id, 32),
        'id': _hex_id(context.span_id),
        'parent_id': _hex_id(span.parent.span_id) if span.parent is not None else None,
        'name': span.name,
        'start_time': start_ns,  # ns since epoch
        'end_time': end_ns,
        'duration_ms': (end_ns - start_ns) / 1e6,
        'status': 'error' if is_error else 'ok',
        'error': span.status.description if is_error else None,
        'metadata': dict(span.attributes or {}),
    }


def to_log_record_dict(log_record: ReadableLogRecord) -> dict[str, Any]:
    '''An OTel log record as a plain dict, see LogRecordsExporter,
    linked to the span it was emitted in by trace_id and span_id, both None outside any trace.'''
    record = log_record.log_record
    return {
        'trace_id': _hex_id(record.trace_id, 32) if record.trace_id else None,
        'span_id': _hex_id(record.span_id) if record.span_id else None,
        'time': record.timestamp or record.observed_timestamp,  # ns since epoch
        'event_name': record.event_name,
        'severity': record.severity_text,
        'body': record.body,
        'attributes': dict(record.attributes or {}),
    }


class TraceExporter(SpanExporter):
    '''Hands whole traces to log_traces, one call per batch of finished spans.

    Wrapped in OTel's BatchSpanProcessor, which queues finished spans and calls export() on its own thread,
    so the traced code never waits for the store, see enable_tracing().
    A trace's spans may arrive over several batches, they're held until its top-level span arrives,
    which is always the last one, since a trace's spans finish inner first.
    NOTE: no lock needed, BatchSpanProcessor never calls export() and shutdown() at the same time.
    '''

    def __init__(self, log_traces: LogTraces):
        self._log_traces = log_traces
        # the spans of traces whose top-level span hasn't arrived yet, by trace_id
        self._pending: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)

    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        traces: list[Trace] = []
        for span in spans:
            span_dict = to_span_dict(span)
            trace_id = span_dict['trace_id']
            self._pending[trace_id].append(span_dict)
            if span_dict['parent_id'] is None:
                traces.append({
                    'trace_id': trace_id,
                    'run_id': span_dict['metadata'].get(RUN_ID_ATTRIBUTE),
                    'is_complete': True,
                    'spans': self._pending.pop(trace_id),
                })
        return self._send(traces)

    def shutdown(self) -> None:
        # traces that never finished, e.g. the process exits in the middle of one, are saved as they are;
        # without their top-level span, their run is unknown
        traces: list[Trace] = [
            {'trace_id': trace_id, 'run_id': None, 'is_complete': False, 'spans': spans}
            for trace_id, spans in self._pending.items()
        ]
        self._pending.clear()
        self._send(traces)

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        return True

    def _send(self, traces: list[Trace]) -> SpanExportResult:
        if not traces:
            return SpanExportResult.SUCCESS
        try:
            self._log_traces(traces)
        except Exception:
            _logger.exception(f'mtflow failed to log {len(traces)} traces')
            return SpanExportResult.FAILURE
        return SpanExportResult.SUCCESS


class LogRecordsExporter(LogRecordExporter):
    '''Hands OTel log records to log_records, one call per batch.

    Wrapped in OTel's BatchLogRecordProcessor, which works like BatchSpanProcessor, see TraceExporter.
    NOTE: log records travel apart from spans, they're linked to their trace by trace_id when read back.
    NOTE: unused, kept as a reminder: enable_tracing() doesn't wire it and mtflow.db has no log records table.
    Through Logfire, only logfire.instrument_monty() emits OTel log records; logfire.span(), logfire.info()
    and the LLM integrations (e.g. instrument_pydantic_ai(), instrument_openai()) all record spans.
    '''

    def __init__(self, log_records: LogRecords):
        self._log_records = log_records

    def export(self, batch: Sequence[ReadableLogRecord]) -> LogRecordExportResult:
        if not batch:
            return LogRecordExportResult.SUCCESS
        try:
            self._log_records([to_log_record_dict(log_record) for log_record in batch])
        except Exception:
            _logger.exception(f'mtflow failed to log {len(batch)} log records')
            return LogRecordExportResult.FAILURE
        return LogRecordExportResult.SUCCESS

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        return True

    def shutdown(self) -> None:
        pass


class MetricsExporter(MetricExporter):
    '''Hands Logfire metrics (e.g. logfire.metric_counter) to log_metrics, every time its reader exports them.

    Wrapped in OTel's PeriodicExportingMetricReader, which calls export() on its own thread.
    NOTE: metrics are process-wide totals, so they have no run.
    '''

    def __init__(self, log_metrics: LogMetrics):
        # each export has only what changed since the last one, not running totals, so nothing is logged twice
        super().__init__(preferred_temporality={
            instrument: AggregationTemporality.DELTA
            for instrument in (Counter, UpDownCounter, Histogram, ObservableCounter, ObservableUpDownCounter, ObservableGauge)
        })
        self._log_metrics = log_metrics

    def export(self, metrics_data: MetricsData, timeout_millis: float = 10_000, **kwargs: Any) -> MetricExportResult:
        points: list[dict[str, Any]] = []
        for resource_metrics in metrics_data.resource_metrics:
            for scope_metrics in resource_metrics.scope_metrics:
                for metric in scope_metrics.metrics:
                    for point in metric.data.data_points:
                        point_dict = {
                            'name': metric.name,
                            'unit': metric.unit,
                            'time': point.time_unix_nano,  # ns since epoch
                            'attributes': dict(point.attributes or {}),
                        }
                        if hasattr(point, 'value'):  # counters and gauges
                            point_dict['value'] = point.value
                        else:  # histograms
                            point_dict.update(
                                {k: getattr(point, k) for k in ('count', 'sum', 'min', 'max') if hasattr(point, k)}
                            )
                        points.append(point_dict)
        if not points:
            return MetricExportResult.SUCCESS
        try:
            self._log_metrics(points)
        except Exception:
            _logger.exception('mtflow failed to log metrics')
            return MetricExportResult.FAILURE
        return MetricExportResult.SUCCESS

    def force_flush(self, timeout_millis: float = 10_000) -> bool:
        return True

    def shutdown(self, timeout_millis: float = 30_000, **kwargs: Any) -> None:
        pass
