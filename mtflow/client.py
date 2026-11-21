from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar

if TYPE_CHECKING:
    from trackio.run import Run as TrackioRun

    from mtflow.tracking.run import MTFlowRun
    from mtflow.tracking.stores.base import BaseTrackingStore

    type RunId = str

import datetime
import os

from pfund.enums import ComponentType
from pfund_blocks.enums.env import Environment
from pfund_kit.utils.temporal import get_utc_now

from mtflow.config import setup_logging
from mtflow.enums import Database, RunStatus

# DEPRECATED: to be removed
# def _get_next_run_number(self, target: MTFlowRun) -> int:
#     """Return the next number in the target environment and project.

#     This identity-map lookup is the temporary local implementation. Replace
#     it with an atomic Trackio-backed allocation once Trackio persistence is
#     connected.
#     """
#     existing: list[int] = []
#     for run in self._runs.values():
#         if (
#             run.id == target.id
#             or run.env != target.env
#             or run.project != target.project
#             or run.name is None
#         ):
#             continue
#         match = re.fullmatch(r'run_(\d+)', run.name)
#         if match:
#             existing.append(int(match.group(1)))
#     return max(existing, default=0) + 1


class MTFlowClient:
    DEFAULT_PROJECT_NAME: ClassVar[str] = 'default_project'

    def __init__(
        self,
        env: Environment | str | None = None,
        database: Database | str=Database.SQLITE,
        server_url: str | None = None,
        database_uri: str | None = None,
    ) -> None:

        '''
        Args:
            server_url: base url of the mtflow server, e.g. "http://localhost:8000".
                If not provided, falls back to the MTFLOW_SERVER_URL env var, then to
                the persisted config. If it resolves to empty, mtflow runs locally
                without a server.
            database: database used to persist mtflow data. Falls back to the
                configured database.
            database_uri: URI of the mtflow database. Falls back to the
                MTFLOW_DATABASE_URI env var, then to the configured URI.
        '''
        from mtflow import get_config
        from mtflow.tracking.stores import create_tracking_store

        config = get_config()
        setup_logging()
        self._server_url: str | None = (
            server_url
            if server_url is not None
            else os.getenv('MTFLOW_SERVER_URL', None) or config.server_url
        )
        self._database_uri: str = (
            database_uri or
            os.getenv('MTFLOW_DATABASE_URI', '') or
            str(config.data_path / 'mtflow.db')
        )
        self._tracking = create_tracking_store(
            server_url=self._server_url,
            database=Database[database.upper()],
            database_uri=self._database_uri,
        )
        self._runs: dict[RunId, MTFlowRun] = {}
        self._trackio_runs: dict[RunId, TrackioRun] = {}
        self._pending_trackio_kwargs: dict[RunId, dict[str, Any]] = {}
        self._env: Environment | None = None
        if env:
            self.set_env(env)

    @property
    def env(self) -> Environment:
        if self._env is None:
            raise RuntimeError('env is not set')
        return self._env

    @property
    def server_url(self) -> str:
        '''Empty when running locally without a server.'''
        return self.server_url

    @property
    def database_uri(self) -> str:
        return self.database_uri

    @property
    def tracking(self) -> BaseTrackingStore:
        return self._tracking

    @property
    def runs(self) -> dict[str, MTFlowRun]:
        return self._runs

    @property
    def trackio_runs(self) -> dict[str, TrackioRun]:
        return self._trackio_runs

    @staticmethod
    def _create_registry_path(
        *,
        data_path: FilePath,
        component_type: ComponentType,
        component_id: str,
        version: str
    ) -> FilePath:
        return data_path / "registry" / component_type.value / component_id / version

    def set_env(self, env: Environment | str):
        if self._env is not None:
            raise RuntimeError(f"Environment is already set to {self._env}")
        self._env = Environment[env.upper()]
        setup_logging(env=self._env)
        for run in self.get_runs():
            self.activate_run(run.id, env=self._env)

    def initialize_run(
        self,
        *,
        project: str = DEFAULT_PROJECT_NAME,
        name: str | None = None,
        group: str | None = None,
        description: str = '',
        **trackio_kwargs: Any,
    ) -> MTFlowRun:
        '''Creates a PENDING run.

        trackio_kwargs are held until the run is activated, since Trackio's run is
        only created then (activation is what supplies the env).
        '''
        run = MTFlowRun(
            project=project,
            name=name,
            group=group,
            description=description,
            status=RunStatus.PENDING,
        )
        if run.id not in self._runs:
            self._runs[run.id] = run
        else:
            raise RuntimeError(f'run id {run.id!r} already exists')
        if trackio_kwargs:
            self._pending_trackio_kwargs[run.id] = trackio_kwargs
        return run

    def activate_run(self, run_id: str, *, env: Environment) -> MTFlowRun:
        from mtflow.tracking.integrations.trackio import init_trackio_run

        run = self.get_run(run_id)
        if run.status is not RunStatus.PENDING:
            raise RuntimeError(
                f'run {run_id!r} cannot be activated from status {run.status}'
            )
        run.set_env(env)
        trackio_kwargs = self._pending_trackio_kwargs.pop(run_id, {})
        trackio_run = init_trackio_run(run, **trackio_kwargs)
        self._trackio_runs[run.id] = trackio_run
        if run.name is None:
            run.name = f'run_{self._get_next_run_number(run):03d}'
        run.set_status(RunStatus.RUNNING)
        return run

    def get_run(self, run_id: str) -> MTFlowRun:
        run = self._runs.get(run_id)
        if run is None:
            raise KeyError(f'run id {run_id!r} does not exist')
        return run

    def get_runs(self) -> list[MTFlowRun]:
        return list(self._runs.values())

    def start_run(
        self,
        *,
        project: str = '',
        name: str | None = None,
        group: str | None = None,
        description: str = '',
        **trackio_kwargs: Any,
    ) -> MTFlowRun:
        run = self.initialize_run(
            project=project,
            name=name,
            group=group,
            description=description,
            **trackio_kwargs,
        )
        if self._env is not None:
            self.activate_run(run.id, env=self._env)
        return run

    def update_run(
        self,
        run_id: str,
        *,
        status: RunStatus | None = None,
        end_time: datetime.datetime | None = None,
    ) -> None:
        # TODO: persist the update before mutating the cached run.
        run = self._runs.get(run_id)
        if run is None:
            return
        if status is not None:
            run.set_status(status)
        if end_time is not None:
            run.set_end_time(end_time)

    def end_run(
        self,
        run_id: str,
        *,
        status: RunStatus | str = RunStatus.COMPLETED,
    ) -> None:
        status = RunStatus[status.upper()] if isinstance(status, str) else status
        if status not in {
            RunStatus.COMPLETED,
            RunStatus.FAILED,
            RunStatus.CANCELLED,
        }:
            raise ValueError(f"{status} is not a terminal run status")

        self.update_run(
            run_id,
            status=status,
            end_time=get_utc_now(),
        )

    def log(
        self,
        run_id: str,
        metrics: dict[str, Any],
        step: int | None = None,
    ) -> None:
        run = self.get_run(run_id)
        if run.status is not RunStatus.RUNNING:
            raise RuntimeError(
                f'cannot log to run {run_id!r} with status {run.status}'
            )

        trackio_run = self._trackio_runs.get(run_id)
        if trackio_run is None:
            raise RuntimeError(f'run {run_id!r} has no Trackio run')

        step = run.increment_step(step)
        trackio_run.log(metrics, step=step)
