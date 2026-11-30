from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from types import TracebackType

    from mtflow.tracking.run import MTFlowRun

from contextvars import ContextVar
from dataclasses import dataclass

from pfund_blocks.enums.env import Environment

from mtflow.client import MTFlowClient
from mtflow.config import configure, configure_logging, get_config
from mtflow.enums import RunStatus
from mtflow.tracking.stores.base import BaseTrackingStore


@dataclass(frozen=True)
class _CurrentContext:
    client: MTFlowClient
    run: MTFlowRun


_current_context: ContextVar[_CurrentContext | None] = ContextVar(
    'mtflow_context',
    default=None,
)


class _RunContext:
    """Context manager for a run started through the fluent API."""

    def __init__(self, context: _CurrentContext):
        self._context = context

    def __enter__(self) -> MTFlowRun:
        if _current_context.get() is not self._context:
            raise RuntimeError("This run is no longer active")
        return self._context.run

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> bool:
        context = _current_context.get()
        if context is None:
            return False
        if context is not self._context:
            raise RuntimeError(
                "The active run changed before its context exited"
            )

        if exc_type is KeyboardInterrupt:
            status = RunStatus.CANCELLED
        elif exc_type is not None:
            status = RunStatus.FAILED
        else:
            status = RunStatus.COMPLETED

        end_run(status)
        return False


def active_run() -> MTFlowRun | None:
    """Returns the run started by mtflow.start_run(), if any. Runs from client.start_run() are never returned here."""
    context = _current_context.get()
    return context.run if context is not None else None


def active_client() -> MTFlowClient | None:
    """Returns the client of the run started by mtflow.start_run(), if any."""
    context = _current_context.get()
    return context.client if context is not None else None


def start_run(
    *,
    env: Environment | str,
    project: str=BaseTrackingStore.DEFAULT_PROJECT_NAME,
    name: str | None=None,
    group: str | None=None,
    description: str='',
    **trackio_kwargs: Any,
) -> _RunContext:
    '''
    Args:
        project: project name, default will be used if not provided
        name: run name, default will be used if not provided
        group: optional group for organizing related runs
        description: description of the run
        client: client this run belongs to; a new client is created if omitted
    '''
    if _current_context.get() is not None:
        raise RuntimeError(
            "A run is already active; end it before starting another"
        )

    client = MTFlowClient(env=env)
    run = client.start_run(
        project=project,
        name=name,
        group=group,
        description=description,
        **trackio_kwargs,
    )
    context = _CurrentContext(client=client, run=run)
    _current_context.set(context)
    return _RunContext(context)


def end_run(status: RunStatus | str = RunStatus.COMPLETED) -> None:
    """Ends the active run and clears the fluent client/run pair."""
    context = _current_context.get()
    if context is None:
        raise RuntimeError("No active run")

    try:
        client, run = context.client, context.run
        client.end_run(run_id=run.id, status=status)
    finally:
        _current_context.set(None)


def log(metrics: dict[str, Any], step: int | None = None) -> None:
    """Logs metrics to the active run.

    Args:
        metrics: dictionary of metrics to log
        step: step number; if not provided, it is incremented automatically
    """
    context = _current_context.get()
    if context is None:
        raise RuntimeError("No active run")

    context.client.tracking.log(run_id=context.run.id, metrics=metrics, step=step)


def __getattr__(name: str):
    if name == "__version__":
        from importlib.metadata import version

        return version("mtflow")
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")


__all__ = (  # noqa: RUF022
    '__version__',
    'configure',
    'configure_logging',
    'get_config',
    'log',
    'active_client',
    'MTFlowClient',
    'active_run',
    'start_run',
    "end_run",
)

def __dir__():
    return sorted(__all__)
