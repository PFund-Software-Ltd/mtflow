from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import datetime

    from pfund_blocks.enums.env import Environment

import queue
from threading import Thread

from httpx2 import Client, Response
from msgspec import json

# TODO: stale, rewrite the remote store against BaseTrackingStore's run API
from mtflow._pfeed_source.schemas_DEPRECATED import CreateRunRequest, MetricEntry
from mtflow.tracking.run import MTFlowRun
from mtflow.tracking.stores.base import BaseTrackingStore
from mtflow.transport.const import API_VERSION


# TODO: draft only
class RemoteTrackingStore(BaseTrackingStore):
    '''Proxy in front of an mtflow server. Holds no run state and no database.

    Every method is one request. The server answers it with LocalTrackingStore,
    so the write itself is implemented exactly once.
    '''
    DEFAULT_TIMEOUT: float = 10.0

    def __init__(self, server_url: str, timeout: float | None = None) -> None:
        self._server_url: str = server_url.rstrip('/')
        self._http = Client(
            base_url=self._server_url,
            timeout=timeout if timeout is not None else self.DEFAULT_TIMEOUT,
        )
        self._outbox: queue.Queue[MetricEntry] = queue.Queue(maxsize=10_000)
        self._sender = Thread(target=self._drain, daemon=True)
        self._sender.start()
        self._encoder = json.Encoder()
        self._decoder = json.Decoder(MTFlowRun)

    @property
    def server_url(self) -> str:
        return self._server_url

    def create_run(
        self,
        *,
        run_id: str,
        env: Environment,
        project: str,
        name: str | None = None,
        group: str | None = None,
        description: str = '',
        start_time: datetime.datetime,
    ) -> MTFlowRun:
        request = CreateRunRequest(
            run_id=run_id,
            env=env,
            project=project,
            name=name,
            group=group,
            description=description,
            start_time=start_time,
        )
        response: Response = self._http.post(
            f'/{API_VERSION}/runs',
            content=request.model_dump_json(),
            headers={'content-type': 'application/json'},
        )
        response.raise_for_status()
        return MTFlowRun.model_validate_json(response.content)

    def log_metrics(self, run_id: str, metrics: dict[str, Any], step: int) -> None:
        self._outbox.put_nowait(MetricEntry(
            run_id=run_id,
            step=step,
            metrics=metrics,
            timestamp=datetime.datetime.now(tz=datetime.timezone.utc),
        ))

    def _drain(self) -> None:
        while True:
            batch = [self._outbox.get()]                 # blocks until there's one
            while len(batch) < 500:                      # then grab whatever else is waiting
                try:
                    batch.append(self._outbox.get_nowait())
                except queue.Empty:
                    break
            self._http.post(
                f'/{API_VERSION}/metrics',
                content=self._encoder.encode(batch),
                headers={'content-type': 'application/json'},
            )

    def close(self) -> None:
        self._http.close()
