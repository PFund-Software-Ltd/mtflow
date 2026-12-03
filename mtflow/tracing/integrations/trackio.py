'''TEMPORARY: borrows Trackio's UI to show the traces of runs, under each run's Trackio run.

To drop it: delete this module and its two call sites, LocalTracingStore.log_traces() and MTFlowClient.end_run(),
and make LocalTrackingStore._trackio_runs per store again; plain tracing (process level) doesn't depend on it.

Unlike plain tracing, this bridge is tied to runs: a Trackio run takes traces only while it's open.
A trace started outside any run is never sent to Trackio, see enable_tracing().
Spans recorded by Logfire's LLM integrations (e.g. instrument_openai(), instrument_pydantic_ai()) follow
OTel's GenAI semantic conventions, which decide each span's Trackio kind and the trace's messages.
'''
from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from trackio import Trace as TrackioTrace

    from mtflow.tracing.integrations.logfire.exporter import Trace

import datetime
import json
import logging
from collections import defaultdict

from mtflow.config import get_config

# OTel GenAI semantic convention attributes, as written by Logfire's LLM integrations
OPERATION_NAME = 'gen_ai.operation.name'
REQUEST_MODEL = 'gen_ai.request.model'
RESPONSE_MODEL = 'gen_ai.response.model'
INPUT_TOKENS = 'gen_ai.usage.input_tokens'
OUTPUT_TOKENS = 'gen_ai.usage.output_tokens'
INPUT_MESSAGES = 'gen_ai.input.messages'
OUTPUT_MESSAGES = 'gen_ai.output.messages'
TOOL_CALL_ARGUMENTS = 'gen_ai.tool.call.arguments'
TOOL_CALL_RESULT = 'gen_ai.tool.call.result'
GENERATION_OPERATIONS = ('chat', 'text_completion', 'generate_content')
TOOL_OPERATIONS = ('execute_tool',)


def log_to_trackio(traces: list[Trace]) -> None:
    '''Logs each trace started in a run to the run's Trackio run, called after the traces are saved.

    Traces of a run started without Trackio, or already finished, are skipped, they're still in the tracing store.
    NOTE: never raises, the traces are already saved, a Trackio failure must not fail saving them.
    '''
    try:
        _log_to_trackio(traces)
    except Exception:
        logging.getLogger('mtflow').exception(f'mtflow failed to log {len(traces)} traces to Trackio')


def flush_to_trackio() -> None:
    '''Logs the traces still queued by OTel's batch processor to their Trackio runs now, a no-op if tracing is off.

    Called by end_run() before it finishes the run's Trackio run, which takes no traces after that.
    '''
    if get_config().is_tracing():
        import logfire

        logfire.force_flush()


def _log_to_trackio(traces: list[Trace]) -> None:
    from mtflow.tracking.stores.local import LocalTrackingStore

    by_run: defaultdict[str, list[Trace]] = defaultdict(list)
    for trace in traces:
        if trace['run_id'] is not None:
            by_run[trace['run_id']].append(trace)

    for run_id, run_traces in by_run.items():
        trackio_run = LocalTrackingStore.get_trackio_run(run_id)
        if trackio_run is None:
            continue
        # keyed by the top-level span's name, shown as "Logged as" in the dashboard;
        # the short trace id keeps two traces of the same name in one batch apart;
        # NOTE: its end, Logfire's trace ids start with a timestamp, so their starts repeat within a batch
        trackio_run.log({
            f"{trace['spans'][-1]['name']}:{trace['trace_id'][-8:]}": to_trackio_trace(trace)
            for trace in run_traces
        })


def to_trackio_trace(trace: Trace) -> TrackioTrace:
    '''A trace as a trackio.Trace: its spans always, its messages only if it called an LLM.'''
    # NOTE: imported here, never at module level: trackio reads TRACKIO_DIR once at import,
    # it must first be imported by init_trackio_run(), see mtflow.tracking.integrations.trackio
    from trackio import Trace as TrackioTrace

    spans = [_to_trackio_span(span) for span in trace['spans']]
    return TrackioTrace(messages=_to_trackio_messages(trace), spans=spans)


def _to_trackio_span(span: dict[str, Any]) -> dict[str, Any]:
    attributes = dict(span['metadata'])
    trackio_span: dict[str, Any] = {
        'id': span['id'],
        'parent_id': span['parent_id'],
        'name': span['name'],
        'kind': _span_kind(attributes),
        'start_time': _to_iso(span['start_time']),
        'end_time': _to_iso(span['end_time']),
        'status': 'error' if span['status'] == 'error' else 'success',
    }
    if span['error']:
        trackio_span['error'] = span['error']
    if trackio_span['kind'] == 'generation':
        if model := attributes.get(RESPONSE_MODEL) or attributes.get(REQUEST_MODEL):
            trackio_span['model'] = model
        usage = {
            key: attributes[attribute]
            for key, attribute in (('input_tokens', INPUT_TOKENS), ('output_tokens', OUTPUT_TOKENS))
            if attribute in attributes
        }
        if usage:
            trackio_span['usage'] = usage
        # messages belong to the trace, not its spans, see _to_trackio_messages()
        attributes.pop(INPUT_MESSAGES, None)
        attributes.pop(OUTPUT_MESSAGES, None)
    elif trackio_span['kind'] == 'tool':
        # a tool call's arguments and result are messages too, the assistant's tool call and the tool's reply
        attributes.pop(TOOL_CALL_ARGUMENTS, None)
        attributes.pop(TOOL_CALL_RESULT, None)
    trackio_span['metadata'] = attributes
    return trackio_span


def _span_kind(attributes: dict[str, Any]) -> str:
    '''Trackio's kind of a span: generation (an LLM call), tool (a tool call) or span (anything else).'''
    operation = attributes.get(OPERATION_NAME)
    if operation in GENERATION_OPERATIONS:
        return 'generation'
    if operation in TOOL_OPERATIONS:
        return 'tool'
    return 'span'


def _to_trackio_messages(trace: Trace) -> list[dict[str, Any]]:
    '''The conversation of the trace's last LLM call, its input messages then its output,
    which in an agent loop already holds the whole conversation; empty if the trace called no LLM.'''
    generations = [
        span for span in trace['spans']
        if _span_kind(span['metadata']) == 'generation' and INPUT_MESSAGES in span['metadata']
    ]
    if not generations:
        return []
    last = max(generations, key=lambda span: span['end_time'])
    otel_messages = [
        *_load_json(last['metadata'][INPUT_MESSAGES]),
        *_load_json(last['metadata'].get(OUTPUT_MESSAGES, '[]')),
    ]
    return [message for otel_message in otel_messages for message in _to_openai_messages(otel_message)]


def _to_openai_messages(otel_message: dict[str, Any]) -> list[dict[str, Any]]:
    '''An OTel GenAI message ({role, parts}) as OpenAI-style messages, the format trackio.Trace takes;
    each tool call response becomes its own tool message.'''
    role = otel_message.get('role', 'user')
    texts: list[str] = []
    tool_calls: list[dict[str, Any]] = []
    tool_messages: list[dict[str, Any]] = []
    for part in otel_message.get('parts', []):
        part_type = part.get('type')
        if part_type == 'text':
            texts.append(part.get('content', ''))
        elif part_type == 'tool_call':
            arguments = part.get('arguments')
            tool_calls.append({
                'id': part.get('id'),
                'type': 'function',
                'function': {
                    'name': part.get('name'),
                    'arguments': arguments if isinstance(arguments, str) else json.dumps(arguments),
                },
            })
        elif part_type == 'tool_call_response':
            response = part.get('response')
            tool_messages.append({
                'role': 'tool',
                'tool_call_id': part.get('id'),
                'content': response if isinstance(response, str) else json.dumps(response),
            })
    messages: list[dict[str, Any]] = []
    if texts or tool_calls:
        message: dict[str, Any] = {'role': role, 'content': '\n'.join(texts)}
        if tool_calls:
            message['tool_calls'] = tool_calls
        messages.append(message)
    return [*messages, *tool_messages]


def _load_json(value: Any) -> Any:
    '''An attribute Logfire saved as a JSON string, as the value it was; anything else as it is.'''
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value


def _to_iso(time_ns: int) -> str:
    return datetime.datetime.fromtimestamp(time_ns / 1e9, tz=datetime.UTC).isoformat().replace('+00:00', 'Z')
