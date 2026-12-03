from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from opentelemetry.context import Context
    from opentelemetry.sdk.trace import Span

import logging

from opentelemetry.sdk.trace import SpanProcessor

RUN_ID_ATTRIBUTE = 'mtflow.run_id'


class RunTagger(SpanProcessor):
    '''Tags a top-level trace with the id of the active run, i.e. the run started by mtflow.start_run().

    Only the top-level trace is tagged, the traces nested in it belong to the same run.
    A trace started with no active run gets no run id, and is never shown in Trackio, see enable_tracing().
    NOTE: runs on the thread that starts the trace, so it sees that thread's active run.
    '''

    def on_start(self, span: Span, parent_context: Context | None = None) -> None:
        # NOTE: an OTel hook must never raise, see TraceExporter.on_end()
        try:
            self._on_start(span)
        except Exception:
            logging.getLogger('mtflow').exception('mtflow failed to tag a trace with its run')

    def _on_start(self, span: Span) -> None:
        if span.parent is not None:
            return
        from mtflow import active_run

        if run := active_run():
            span.set_attribute(RUN_ID_ATTRIBUTE, run.id)
