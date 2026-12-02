from __future__ import annotations

from typing import TYPE_CHECKING, Any, LiteralString, overload

if TYPE_CHECKING:
    from collections.abc import Callable

    from mtflow.tracking.run import MTFlowRun

from contextvars import ContextVar

from pfund_blocks.enums.env import Environment

from mtflow.client import MTFlowClient
from mtflow.config import configure, configure_logging, get_config
from mtflow.enums import RunStatus
from mtflow.tracing.integrations.logfire.setup import enable_tracing
from mtflow.tracing.integrations.logfire.trace import _LogfireTrace
from mtflow.tracking.stores.base import BaseTrackingStore

# the fluent API's client, reused by every mtflow.start_run() of its env
_active_client: ContextVar[MTFlowClient | None] = ContextVar('mtflow_active_client', default=None)
# the last run started by mtflow.start_run(), active while it's running
_active_run: ContextVar[MTFlowRun | None] = ContextVar('mtflow_active_run', default=None)


def active_run() -> MTFlowRun | None:
    """Returns the running run started by mtflow.start_run(), if any. Runs from client.start_run() are never returned here."""
    run = _active_run.get()
    # a run ended by its with block or by its client is no longer active
    return run if run is not None and run.status.is_running() else None


def active_client() -> MTFlowClient | None:
    """Returns the client used by mtflow.start_run(), if any."""
    return _active_client.get()


def _get_client(env: Environment | str) -> MTFlowClient:
    '''Returns the active client if it has the env, otherwise replaces it with a new one.'''
    client = _active_client.get()
    if client is None or client.env != Environment(env.upper()):
        client = MTFlowClient(env=env)
        _active_client.set(client)
    return client


def start_run(
    *,
    env: Environment | str,
    project: str=BaseTrackingStore.DEFAULT_PROJECT_NAME,
    name: str | None=None,
    group: str | None=None,
    description: str='',
    metadata: dict[str, Any] | None=None,
    **trackio_kwargs: Any,
) -> MTFlowRun:
    '''Starts a run with the active client and makes it the active run, see MTFlowClient.start_run().

    Args:
        env: the run's env; the active client is reused if it has the same env, otherwise replaced
        project: project name, default will be used if not provided
        name: run name, default will be used if not provided
        group: optional group for organizing related runs
        description: description of the run
        metadata: extra data about the run, e.g. the data it ran on, recorded in mtflow.db, not sent to Trackio
    '''
    if active_run() is not None:
        raise RuntimeError(
            "A run is already active; end it before starting another"
        )

    client = _get_client(env)
    run = client.start_run(
        project=project,
        name=name,
        group=group,
        description=description,
        metadata=metadata,
        **trackio_kwargs,
    )
    _active_run.set(run)
    return run


def end_run(status: RunStatus | str = RunStatus.COMPLETED) -> None:
    """Ends the active run."""
    run, client = active_run(), _active_client.get()
    if run is None or client is None:
        raise RuntimeError("No active run")
    client.end_run(run_id=run.id, status=status)


def log(
    metrics: dict[str, Any] | None = None,
    step: int | None = None,
    *,
    analytics: dict[str, float] | None = None,
) -> None:
    """Logs to the active run, see BaseTrackingStore.log()."""
    run, client = active_run(), _active_client.get()
    if run is None or client is None:
        raise RuntimeError("No active run")
    client.tracking.log(run_id=run.id, metrics=metrics, step=step, analytics=analytics)


def search_runs(*, env: Environment | str, **where: Any) -> list[MTFlowRun]:
    """Returns the env's recorded runs matching the column values, see MTFlowClient.search_runs()."""
    return _get_client(env).search_runs(**where)


def show(
    block_thread: bool | None = None,
    open_browser: bool = True,
    **show_kwargs: Any,
) -> Any:
    """Launches the dashboard showing the active run, see BaseTrackingStore.show_run()."""
    run, client = active_run(), _active_client.get()
    if run is None or client is None:
        raise RuntimeError("No active run")
    return client.show(
        run_id=run.id,
        block_thread=block_thread,
        open_browser=open_browser,
        **show_kwargs,
    )


@overload
def trace[**P, R](func: Callable[P, R], /) -> Callable[P, R]: ...
@overload
def trace(name: LiteralString | None = None, /, *, record_return: bool = False, **attributes: Any) -> _LogfireTrace: ...
def trace(
    func_or_name: Callable[..., Any] | LiteralString | None = None,
    /,
    *,
    record_return: bool = False,
    **attributes: Any,
) -> Callable[..., Any] | _LogfireTrace:
    """Traces a function call or a block of code, nested under the current trace.
    Off until mtflow.enable_tracing(); while off, traced functions and blocks run as plain code.

    @mtflow.trace                                       # named after the function
    @mtflow.trace('trade {symbol}', record_return=True)  # {symbol} is filled from the function's arguments
    with mtflow.trace('check risk', qty=qty) as t:      # a block, with explicit attributes
        t.set_attribute('approved', True)

    Args:
        func_or_name: the function, for the bare @mtflow.trace; otherwise the trace's name (a template),
            required for a with-block, defaults to the function's name for a decorator.
        record_return: records the function's return value in the trace's 'return' attribute, decorator only.
        attributes: the trace's attributes, with-block only; a decorated function's come from its arguments.
    """
    if callable(func_or_name):
        return _LogfireTrace(record_return=record_return)(func_or_name)
    return _LogfireTrace(func_or_name, record_return=record_return, **attributes)


def __getattr__(name: str):
    if name == "__version__":
        from importlib.metadata import version

        return version("mtflow")
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")


__all__ = (  # noqa: RUF022
    '__version__',
    'configure',
    'configure_logging',
    'enable_tracing',
    'get_config',
    'log',
    'active_client',
    'MTFlowClient',
    'active_run',
    'start_run',
    "end_run",
    'search_runs',
    'show',
    'trace',
)

def __dir__():
    return sorted(__all__)
