from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from litestar.datastructures import State
    from mtflow.transport.ws_server import WebSocket

import logging.config
import os

from litestar import Litestar, post, websocket
from litestar.channels import ChannelsPlugin
from litestar.channels.backends.memory import MemoryChannelsBackend
from litestar.exceptions import WebSocketDisconnect

# FIXME: litestar v3 removed litestar.logging (LoggingConfig, app.logger, request.logger) in
# https://github.com/litestar-org/litestar/pull/4615, logging config is now the app's job:
# - delete LoggingConfig below, logging_config=... in Litestar(), and the dictConfig override,
#   then call setup_logging() directly
# - exceptions are no longer logged by litestar (log_exceptions is gone), see after_exception hook
# - request/access logging: read litestar.middleware.logging.LoggingMiddleware (now takes a logger
#   name/instance/factory, and has a plain vs structured logging flag)
# from litestar.logging import LoggingConfig
#
# REVIEW: for python >= 3.12, litestar has a new way to handle this, they might drop this handler in the future
# queue_listener_handler:
#   class: 'litestar.logging.standard.QueueListenerHandler'
#   level: 'DEBUG'
#   formatter: 'console'
#   filters: ['trimmedpath']
from litestar.status_codes import HTTP_201_CREATED

# from redis.asyncio.client import Redis
# from litestar.channels.backends.redis import RedisChannelsPubSubBackend
from mtflow.config import get_logging_config, setup_logging
from mtflow.tracking.run import MTFlowRun
# TODO: stale, rewrite the run endpoints against BaseTrackingStore's run API
from mtflow._pfeed_source.schemas_DEPRECATED import CreateRunRequest
from mtflow.transport.const import API_VERSION
from mtflow.transport.ws_server import WebSocketServer

# NOTE: logging.config.dictConfig will be called by litestar, override it
# the flow is: pass in litestar_logging_config to litestar, which will call logging.config.dictConfig
# and then pass litestar_logging_config back to our custom setup_logging function
logging.config.dictConfig = (
    lambda _litestar_logging_config: setup_logging(
        litestar_logging_config=_litestar_logging_config,
    ))
mtflow_logging_config = get_logging_config()
litestar_logging_config = LoggingConfig(
    loggers=mtflow_logging_config['loggers'],
    handlers=mtflow_logging_config['handlers'],
    formatters=mtflow_logging_config['formatters'],
    filters=mtflow_logging_config['filters'],
    log_exceptions="always",
    configure_root_logger=False,
)


async def on_startup(app: Litestar) -> None:
    from mtflow import get_config

    channels_plugin = app.plugins.get(ChannelsPlugin)
    ws_server = WebSocketServer(channels_plugin)
    app.state.ws_server = ws_server
    await ws_server.start()

    # NOTE: server_url=None on purpose. This process IS the source of truth,
    # never a proxy in front of another one, so it always gets the local store.
    app.state.tracking = create_tracking_store(
        server_url=None,
        database=Database[os.getenv('MTFLOW_DATABASE', Database.SQLITE).upper()],
        database_uri=(
            os.getenv('MTFLOW_DATABASE_URI', '')
            or str(get_config().data_path / 'mtflow.db')
        ),
    )


async def on_shutdown(app: Litestar) -> None:
    ws_server = app.state.ws_server
    await ws_server.stop()
    app.state.ws_server = None
    app.state.tracking.close()
    app.state.tracking = None


# NOTE: socket is per connection, i.e. different sockets for different users
@websocket(f"/{API_VERSION}")
async def handler(socket: WebSocket) -> None:
    logger = socket.app.logger  # logger "litestar"
    if logger is None:
        raise RuntimeError("litestar logger not found")
    state: State = socket.app.state
    ws_server: WebSocketServer = state.ws_server
    try:
        await ws_server.on_connected(socket)
        while True:
            try:
                await ws_server.recv(socket)
            except WebSocketDisconnect:
                logger.debug('websocket disconnected, breaking while loop:')
                break  # client gone or server stopping
            except Exception:
                logger.exception("handler exception:")
    except Exception:
        logger.exception('Unexpected handler exception:')
    finally:
        await ws_server.on_disconnected(socket)


# ---------------------------------------------------------------------------
# REST endpoints. They live on the same Litestar app (same host/port) as the WS
# handler above, so one server_url covers both.
#
# Handlers parse and delegate, nothing else: the store owns every write, so
# RemoteTrackingStore -> here -> LocalTrackingStore lands on the exact same
# method the local-mode client calls directly. No SQL below this line, ever.
#
# NOTE: sync def with sync_to_thread, not async def. LocalTrackingStore is
# synchronous sqlite; awaiting it from the event loop would stall every WS
# connection sharing that loop. Litestar runs sync handlers in a threadpool.
# ---------------------------------------------------------------------------
@post(f"/{API_VERSION}/runs", status_code=HTTP_201_CREATED, sync_to_thread=True)
def create_run(state: State, data: CreateRunRequest) -> MTFlowRun:
    return state.tracking.create_run(
        run_id=data.run_id,
        env=data.env,
        project=data.project,
        name=data.name,
        group=data.group,
        description=data.description,
        start_time=data.start_time,
    )


# ---------------------------------------------------------------------------
# DRAFT ONLY - not wired up yet, pending get_run/search_runs on the store.
# Reads are request/response, which the WS protocol can't express without
# correlation ids, so they stay on REST.
# ---------------------------------------------------------------------------
# @get(f"/{API_VERSION}/runs", sync_to_thread=True)
# def search_runs(state: State, project: str | None = None) -> list[MTFlowRun]:
#     return state.tracking.search_runs(project=project)
#
#
# @get(f"/{API_VERSION}/runs/{{run_id:str}}", sync_to_thread=True)
# def get_run(state: State, run_id: str) -> MTFlowRun:
#     return state.tracking.get_run(run_id)


app = Litestar(
    # TODO: add search_runs, get_run once the store implements them
    route_handlers=[handler, create_run],
    on_startup=[on_startup],
    on_shutdown=[on_shutdown],
    logging_config=litestar_logging_config,
    plugins=[
        ChannelsPlugin(
            # channels=...,
            backend=MemoryChannelsBackend(history=20),
            # TODO: support redis backend
            # backend=RedisChannelsPubSubBackend(
            #     redis=Redis(
            #         host=os.getenv('REDIS_HOST', 'localhost'),
            #         port=int(os.getenv('REDIS_PORT', 6379)),
            #         db=0
            #     )
            # ),
            subscriber_max_backlog=1000,
            # dropping the oldest message in the backlog when a new one is added while the backlog is full
            subscriber_backlog_strategy="dropleft",
            # NOTE: too many combinations of channels, allow arbitrary channels at litestar level
            # validate them at ws_server level
            arbitrary_channels_allowed=True,
        )
    ],
)
