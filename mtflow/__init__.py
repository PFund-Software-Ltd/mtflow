from __future__ import annotations
from typing import TYPE_CHECKING, Callable, Any, cast
if TYPE_CHECKING:
    from collections.abc import Awaitable
    from mtflow.tracking.histories.backtest_history import BacktestHistory
    from pfund.engines.base_engine import BaseEngine
    from mtflow.transport.ws_client import WebSocketClient
    from mtflow.contexts.base_context import BaseContext
    
from importlib.metadata import version

from pfund.enums import Environment
from mtflow.config import get_config, configure, configure_logging


_context: BaseContext | None = None
_ws_client: WebSocketClient | None = None


def get_context() -> BaseContext:
    global _context
    if _context is None:
        raise ValueError("Context is not set")
    return _context


def get_ws_client(url: str = "", callback: Callable[[dict[str, Any]], Any | Awaitable[Any]] | None = None) -> WebSocketClient:
    '''
    Args:
        url: websocket server url to connect to, 
            if not provided, will use a default url based on environment variables:
                MTFLOW_SERVER_HOST and MTFLOW_SERVER_PORT
        callback: callback function to call when a message is received
    '''
    global _ws_client
    if _ws_client is None:
        _ws_client = WebSocketClient(url=url, callback=callback)
    return _ws_client


def get_history(env: Environment | str) -> BacktestHistory:
    env = Environment[env.upper()]
    if env == Environment.BACKTEST:
        from mtflow.tracking.histories.backtest_history import BacktestHistory
        return BacktestHistory()
    else:
        raise ValueError(f"Invalid environment: {env}")


def start_run(
    engine: BaseEngine,
    project: str='',
    description: str='',
    templates: list[str] | None = None,
) -> BaseContext:
    '''
    Args:
        engine: pfund's engine object
        project: project name
        description: description of the run
        templates: list of templates to run
    '''
    global _context
    env = Environment[engine.env.upper()]
    if env == Environment.BACKTEST:
        from pfund.engines.backtest_engine import BacktestEngine
        from mtflow.contexts.backtest_context import BacktestContext
        _context = BacktestContext(
            engine=cast(BacktestEngine, engine), 
            project=project, 
            description=description, 
            templates=templates, 
        )
    # TODO: add live context
    # elif env == Environment.LIVE:
    #     from mtflow.contexts.live_context import LiveContext
    #     _context = LiveContext(engine=engine)
    else:
        raise ValueError(f"Invalid environment: {env}")
    _context.start()
    return _context


def log_metrics(metrics: dict[str, Any]):
    ctx = get_context()
    ctx.log_metrics(metrics)


def __getattr__(name: str):
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")


__version__ = version("mtflow")
__all__ = [
    '__version__',
    'get_config',
    'configure',
    'configure_logging',
    'start_run',
    'get_context',
    'log_metrics',
    'get_history',
    'get_ws_client',
]


def __dir__():
    return sorted(__all__)
