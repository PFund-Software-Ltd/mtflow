from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pfeed.io.duckdb_io import DuckDBIO
    from pfeed.io.sql_io import SqlIO

    from mtflow.tracing.stores.base import BaseTracingStore

import os

from pfund_blocks.enums.env import Environment

from mtflow.config import setup_logging
from mtflow.enums import RunStatus
from mtflow.tracking.run import MTFlowRun
from mtflow.tracking.stores.base import BaseTrackingStore


class MTFlowClient:
    DEFAULT_SERVER_URL = "http://localhost:8760"

    def __init__(
        self,
        env: Environment | str,
        server_url: str | None = DEFAULT_SERVER_URL,
        tracking_io: SqlIO | None = None,
        tracing_io: DuckDBIO | None = None,
    ) -> None:

        '''
        Args:
            server_url: base url of the mtflow server, e.g. "http://localhost:8760".
                If not provided, falls back to the MTFLOW_SERVER_URL env var, then to
                the persisted config. If it resolves to empty, mtflow runs locally
                without a server.
        '''
        # TODO: remote stores aren't supported yet
        if server_url != self.DEFAULT_SERVER_URL:
            raise NotImplementedError("custom server_url is not supported yet")

        self._server_url = self._resolve_server_url(server_url)
        self._check_no_io_with_server(tracking_io, tracing_io)
        self._tracking = self._create_tracking_store(tracking_io)
        # self._tracing = self._create_tracing_store(tracing_io)
        self._env = Environment(env.upper())
        setup_logging(env=self._env)

    @property
    def env(self) -> Environment:
        return self._env

    @property
    def server_url(self) -> str:
        '''Empty when running locally without a server.'''
        return self.server_url

    @property
    def tracking(self) -> BaseTrackingStore:
        return self._tracking

    @property
    def tracing(self) -> BaseTracingStore:
        return self._tracing

    def _resolve_server_url(self, server_url: str | None) -> str | None:
        if server_url is not None:
            return server_url or None
        return os.getenv('MTFLOW_SERVER_URL') or None

    def _check_no_io_with_server(
        self, tracking_io: SqlIO | None, tracing_io: DuckDBIO | None
    ) -> None:
        '''With a server_url the server owns all storage, so an io would be silently ignored.'''
        if not self._server_url:
            return
        ios = {'tracking_io': tracking_io, 'tracing_io': tracing_io}
        if given := [name for name, io in ios.items() if io is not None]:
            raise ValueError(
                f'{", ".join(given)} cannot be used with server_url: '
                'the mtflow server owns the storage'
            )

    def _create_tracking_store(self, io: SqlIO | None) -> BaseTrackingStore:
        '''The only place that decides local vs remote tracking.'''
        from mtflow.tracking.stores import LocalTrackingStore, RemoteTrackingStore

        if self._server_url:
            return RemoteTrackingStore(self._server_url)
        return LocalTrackingStore(io)

    def _create_tracing_store(self, io: DuckDBIO | None) -> BaseTracingStore:
        '''The only place that decides local vs remote tracing.'''
        from mtflow.tracing.stores import LocalTracingStore, RemoteTracingStore

        if self._server_url:
            return RemoteTracingStore(self._server_url)
        return LocalTracingStore(io)

    def start_run(
        self,
        *,
        project: str = BaseTrackingStore.DEFAULT_PROJECT_NAME,
        name: str | None = None,
        group: str | None = None,
        description: str = '',
        **trackio_kwargs: Any,
     ) -> MTFlowRun:
        return self.tracking.start_run(
            env=self._env,
            project=project,
            name=name,
            group=group,
            description=description,
            **trackio_kwargs,
        )

    def end_run(
        self,
        *,
        run_id: str,
        status: RunStatus | str = RunStatus.COMPLETED,
    ) -> None:
        return self.tracking.end_run(
            run_id=run_id,
            status=status
        )
