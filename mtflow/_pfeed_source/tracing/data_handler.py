from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from pfeed.io.sql_io import Connection, SqlTable, Where

from pfeed.base.sql_data_handler import SqlDataHandler

from mtflow.tracing.trace import (
    MTFlowMetricPoint,
    MTFlowSpan,
    MTFlowTrace,
)


class MTFlowTracingDataHandler(SqlDataHandler):
    '''Persists what Logfire records through a SqlIO: traces with their spans, and metrics.

    Rows are only inserted, a trace, span or metric point never changes once recorded.
    '''

    tables: ClassVar[tuple[SqlTable, ...]] = (
        MTFlowTrace.table,
        MTFlowSpan.table,
        MTFlowMetricPoint.table,
    )

    def save_traces(
        self,
        traces: list[MTFlowTrace],
        spans: list[MTFlowSpan],
        *,
        conn: Connection | None = None,
    ) -> None:
        '''Writes the traces and their spans in one transaction, none are written if one fails, e.g. a trace recorded twice.'''
        with self.transaction(conn) as tx_conn:
            # traces before spans, a span's trace must exist
            self._io.insert(MTFlowTrace.table, [trace.to_row() for trace in traces], conn=tx_conn)
            self._io.insert(MTFlowSpan.table, [span.to_row() for span in spans], conn=tx_conn)

    def save_metric_points(
        self, points: list[MTFlowMetricPoint], *, conn: Connection | None = None
    ) -> None:
        '''Writes the metric points in one transaction.'''
        with self.transaction(conn) as tx_conn:
            self._io.insert(MTFlowMetricPoint.table, [point.to_row() for point in points], conn=tx_conn)

    def read_traces(
        self, where: Where | None = None, *, conn: Connection | None = None
    ) -> list[MTFlowTrace]:
        '''Returns the recorded traces matching `where` (all if None), e.g. {'run_id': ...}, in no particular order.'''
        with self.transaction(conn) as tx_conn:
            frame = self._io.read(MTFlowTrace.table, where, conn=tx_conn)
        return MTFlowTrace.from_frame(frame)

    def read_spans(
        self, where: Where | None = None, *, conn: Connection | None = None
    ) -> list[MTFlowSpan]:
        '''Returns the recorded spans matching `where` (all if None), e.g. {'trace_id': ...}, in no particular order.'''
        with self.transaction(conn) as tx_conn:
            frame = self._io.read(MTFlowSpan.table, where, conn=tx_conn)
        return MTFlowSpan.from_frame(frame)

    def read_metric_points(
        self, where: Where | None = None, *, conn: Connection | None = None
    ) -> list[MTFlowMetricPoint]:
        '''Returns the recorded metric points matching `where` (all if None), in no particular order.'''
        with self.transaction(conn) as tx_conn:
            frame = self._io.read(MTFlowMetricPoint.table, where, conn=tx_conn)
        return MTFlowMetricPoint.from_frame(frame)
