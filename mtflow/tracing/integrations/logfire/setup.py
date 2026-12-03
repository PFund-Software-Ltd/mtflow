from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pfeed.io.sql_io import SqlIO

import dataclasses

from mtflow.config import get_config

__all__ = ['enable_tracing']


def enable_tracing(
    use_logfire_cloud: bool = False,
    print_to_console: bool = False,
    io: SqlIO | None = None,
    **logfire_kwargs: Any,
) -> None:
    '''
    Turns tracing on for every @mtflow.trace and with mtflow.trace(...) in this process, and sets up Logfire for it.
    Tracing is off by default, traced functions and blocks then run as plain code.
    Everything Logfire records (traces and metrics) is saved to mtflow's tracing store.
    UI: only a trace started in a run is also shown in Trackio's dashboard, under that run's Trackio run,
    i.e. a run started with trackio_kwargs, see mtflow.start_run().
    A trace started outside any run is only saved to the tracing store, mtflow has no UI for it by design,
    since Trackio is run based; use Logfire cloud (use_logfire_cloud=True) to view such traces.
    Args:
        use_logfire_cloud: also sends traces to Logfire cloud, which needs Logfire credentials
            (LOGFIRE_TOKEN, a .logfire/ project from `logfire-cli init`, or LOGFIRE_API_KEY), otherwise Logfire raises.
        print_to_console: prints traces to the console as they finish, e.g. for debugging.
        io: the database traces are saved to, None means the default mtflow.db;
            a client reads them back with the same io, see MTFlowClient(tracing_io=...).
        logfire_kwargs: passed to logfire.configure(), e.g. service_name, environment, scrubbing;
            except send_to_logfire and console, set by use_logfire_cloud and print_to_console.
    '''
    config = get_config()
    if config.is_tracing():
        raise RuntimeError('tracing is already enabled, enable_tracing() can only be called once')

    # the logfire.configure() kwargs set by this function's own arguments
    mtflow_kwargs: dict[str, Any] = {
        'send_to_logfire': use_logfire_cloud,  # Logfire's default is True, mtflow keeps traces local unless asked
        'console': None if print_to_console else False,  # None is Logfire's default console output
    }
    if taken := sorted(mtflow_kwargs.keys() & logfire_kwargs.keys()):
        raise TypeError(
            f'enable_tracing() sets {taken} itself, use use_logfire_cloud and print_to_console instead'
        )

    import logfire
    from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    from mtflow.tracing.integrations.logfire.exporter import (
        MetricsExporter,
        TraceExporter,
    )
    from mtflow.tracing.integrations.logfire.run_tagger import RunTagger
    from mtflow.tracing.stores import LocalTracingStore

    # NOTE: one store for the whole process, like mlflow's exporter; clients read from their own store
    # TODO: remote stores aren't supported yet, see MTFlowClient
    store = LocalTracingStore(io)

    # mtflow's hooks are added after the user's own, if any, never replacing them;
    # NOTE: OTel's batch processors and the metric reader queue what Logfire records and write it to the store
    # on their own threads, so the traced code never waits for the store, e.g. for SQLite's write lock
    # spans: @mtflow.trace, logfire.info(...), logfire.instrument_*()
    logfire_kwargs['additional_span_processors'] = [
        *(logfire_kwargs.get('additional_span_processors') or []),
        RunTagger(),
        BatchSpanProcessor(TraceExporter(log_traces=store.log_traces)),
    ]
    # metrics, e.g. logfire.metric_counter(...); metrics=False turns Logfire's metrics off, so there's nothing to save
    metrics = logfire_kwargs.get('metrics')
    if metrics is not False:
        metrics = metrics or logfire.MetricsOptions()
        metric_reader = PeriodicExportingMetricReader(MetricsExporter(log_metrics=store.log_metrics))
        logfire_kwargs['metrics'] = dataclasses.replace(
            metrics,
            additional_readers=[*metrics.additional_readers, metric_reader],
        )

    # NOTE: mtflow configures Logfire, users never call logfire.configure()
    logfire.configure(**mtflow_kwargs, **logfire_kwargs)
    # a with-block's trace records the user's line, not mtflow/tracing/integrations/logfire/trace.py;
    # only needed when mtflow isn't in site-packages, e.g. an editable install
    logfire.add_non_user_code_prefix(config.package_path)
    config._is_tracing = True
