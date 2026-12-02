from __future__ import annotations

from typing import Any, ClassVar, Literal

from pfeed.base.sql_data_model import SqlDataModel
from pfeed.io.sql_io import Index
from pydantic import Field

# NOTE: times are kept as OTel's ns since epoch (INTEGER columns), not timestamps,
# which would round them to microseconds;
# ids and names are named trace_id, span_name etc., not id and name, like MTFlowRun's run_id and run_name


class MTFlowTrace(SqlDataModel):
    '''A trace, i.e. one whole traced operation, e.g. one trade() call, also its row in the traces table.

    Its spans are MTFlowSpan rows with its trace_id; its top-level span gives its name, times and status.
    A trace that never finished (e.g. the process exited in the middle of it) has no top-level span,
    so it has no name, end time, duration or status.
    '''

    table_name: ClassVar[str] = 'traces'
    primary_key: ClassVar[tuple[str, ...]] = ('trace_id',)
    indexes: ClassVar[tuple[Index, ...]] = (
        # a run's traces, e.g. every trace of a backtest
        Index('traces_run_id', ('run_id',)),
    )

    trace_id: str = Field(description='32 hex chars, shared by every span of the trace')
    trace_name: str | None = Field(default=None, description='the top-level span\'s name')
    run_id: str | None = Field(
        default=None,
        description='the run active when the trace started (mtflow.run_id), None if there was none',
    )
    is_complete: bool = Field(
        default=True,
        description='False when the trace never finished, e.g. the process exited in the middle of it',
    )
    start_time_ns: int = Field(description='when the trace started, its earliest span\'s start if it never finished')
    end_time_ns: int | None = None
    duration_ms: float | None = None
    status: Literal['ok', 'error'] | None = Field(
        default=None,
        description='the top-level span\'s status, error if an exception escaped the trace, None if it never finished',
    )
    error: str | None = Field(default=None, description='the error message when status is error')


class MTFlowSpan(SqlDataModel):
    '''One timed step of a trace, also its row in the spans table, see mtflow.tracing.integrations.logfire.exporter.to_span_dict().'''

    table_name: ClassVar[str] = 'spans'
    primary_key: ClassVar[tuple[str, ...]] = ('trace_id', 'span_id')
    # deleting a trace deletes its spans
    constraints: ClassVar[tuple[str, ...]] = (
        'FOREIGN KEY ("trace_id") REFERENCES "traces" ("trace_id") ON DELETE CASCADE',
    )

    trace_id: str
    span_id: str = Field(description='16 hex chars')
    parent_span_id: str | None = Field(default=None, description='None for the top-level span')
    span_name: str
    start_time_ns: int
    end_time_ns: int
    duration_ms: float
    status: Literal['ok', 'error'] = Field(
        description='error if an exception escaped the span, i.e. it was raised in it or in a child span and not caught'
    )
    error: str | None = Field(default=None, description='the error message when status is error')
    attributes: dict[str, Any] = Field(default_factory=dict)


class MTFlowMetricPoint(SqlDataModel):
    '''A data point of a Logfire metric, also its row in the metrics table, see mtflow.tracing.integrations.logfire.exporter.MetricsExporter.

    A counter's or gauge's point has a value, a histogram's has count, sum, min and max.
    NOTE: metrics are process-wide, not part of any trace;
    counters are exported as deltas, so a counter's total is the sum of its points' values.
    '''

    table_name: ClassVar[str] = 'metrics'
    indexes: ClassVar[tuple[Index, ...]] = (
        Index('metrics_metric_name_time_ns', ('metric_name', 'time_ns')),
    )

    metric_name: str
    unit: str | None = None
    time_ns: int
    attributes: dict[str, Any] = Field(default_factory=dict)
    value: float | None = None
    count: int | None = None
    sum: float | None = None
    min: float | None = None
    max: float | None = None
