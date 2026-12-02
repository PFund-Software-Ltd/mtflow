# ty: ignore[incompatible-mutable-override]
from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar, Literal

if TYPE_CHECKING:
    from mtflow.tracing.trace import MTFlowMetricPoint, MTFlowSpan

from mtflow._pfeed_source.base.feed import MTFlowBaseFeed
from mtflow._pfeed_source.data_category import MTFlowDataCategory
from mtflow._pfeed_source.tracing.data_handler import MTFlowTracingDataHandler
from mtflow.tracing.trace import MTFlowTrace


# NOTE: writes are batches handed over by mtflow's exporters on OTel's background threads, see enable_tracing()
class MTFlowTracingFeed[PipelineT: bool = Literal[False]](MTFlowBaseFeed[MTFlowTrace, PipelineT]):
    # NOTE: the feed's main data model is a trace; spans and metric points are its other tables,
    # all written by MTFlowTracingDataHandler
    DataModel: ClassVar[type[MTFlowTrace]] = MTFlowTrace
    DataHandler: ClassVar[type[MTFlowTracingDataHandler]] = MTFlowTracingDataHandler
    data_domain: ClassVar[MTFlowDataCategory] = MTFlowDataCategory.TRACING_DATA
    _handler: MTFlowTracingDataHandler

    @classmethod
    def create_data_model(cls, **fields: Any) -> MTFlowTrace:  # ty: ignore[incompatible-method-override]
        '''Creates a trace, in memory only, see save_traces() to record it.'''
        return cls.DataModel(**fields)

    # the tracing feed's data model is a trace
    create_trace = create_data_model

    def save_traces(self, traces: list[MTFlowTrace], spans: list[MTFlowSpan]) -> None:
        '''Records the traces and their spans, eagerly, in one transaction; errors raise.'''
        self._handler.save_traces(traces, spans)

    def save_metric_points(self, points: list[MTFlowMetricPoint]) -> None:
        '''Records the metric points, eagerly, in one transaction; errors raise.'''
        self._handler.save_metric_points(points)

    # NOTE: quick reads in place of pfeed's retrieve(), like MTFlowTrackingFeed.read_runs()
    def read_traces(self, **where: Any) -> list[MTFlowTrace]:
        '''Returns the recorded traces matching the column values, e.g. read_traces(run_id=...), all if none given.'''
        return self._handler.read_traces(where)

    def read_spans(self, **where: Any) -> list[MTFlowSpan]:
        '''Returns the recorded spans matching the column values, e.g. read_spans(trace_id=...), all if none given.'''
        return self._handler.read_spans(where)

    def read_metric_points(self, **where: Any) -> list[MTFlowMetricPoint]:
        '''Returns the recorded metric points matching the column values, e.g. read_metric_points(metric_name=...).'''
        return self._handler.read_metric_points(where)
