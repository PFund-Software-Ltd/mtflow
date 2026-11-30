from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pfeed.io.sql_io import SqlIO
    from trackio.run import Run as TrackioRun

    from mtflow.typing import RunId

from pfund_blocks.enums.env import Environment

from mtflow.enums import RunStatus
from mtflow.tracking.run import MTFlowRun
from mtflow.tracking.stores.base import BaseTrackingStore


class LocalTrackingStore(BaseTrackingStore):
    def __init__(self, io: SqlIO | None = None):
        import pfeed as pe

        self._io = io  # None means use the default SQLite file, opened on first use
        self._feed = pe.MTFlow().tracking_feed
        self._runs: dict[RunId, MTFlowRun] = {}
        self._trackio_runs: dict[RunId, TrackioRun] = {}

    @property
    def io(self) -> SqlIO:
        if self._io is None:
            import pfeed as pe

            from mtflow import get_config

            # NOTE: resolved lazily, so mtflow.configure(data_path=...) takes effect
            # as long as it's called before the first run is started
            # TODO: confirm pe.SQLiteIO's signature when pfeed's io is ready
            self._io = pe.SQLiteIO(str(get_config().data_path / self.DEFAULT_DB_FILENAME))
        return self._io

    def start_run(
        self,
        *,
        env: Environment | str,
        project: str = BaseTrackingStore.DEFAULT_PROJECT_NAME,
        name: str | None = None,
        group: str | None = None,
        description: str = '',
        **trackio_kwargs: Any,
    ) -> MTFlowRun:
        from mtflow.tracking.integrations.trackio import init_trackio_run

        run = MTFlowRun(
            env=env,
            project=project,
            name=name or self._derive_next_run_name(env=env, project=project),
            group=group,
            description=description,
        )
        if run.id not in self._runs:
            self._runs[run.id] = run
        else:
            raise RuntimeError(f'run id {run.id!r} already exists')

        if trackio_kwargs:
            trackio_run = init_trackio_run(run, **trackio_kwargs)
            self._trackio_runs[run.id] = trackio_run

        return run

    def _derive_next_run_name(self, *, env: Environment | str, project: str) -> str:
        '''Returns the next free run name within (env, project), e.g. run_001.

        The read of the highest run number and the insert of the new run must
        happen in one transaction, otherwise concurrent runs can get the same name.
        '''
        # TODO: derive from SQLite, e.g. MAX(run_number) WHERE env = ? AND project = ?
        # raise NotImplementedError
        # FIXME
        return "run_001"

    def end_run(
        self,
        *,
        run_id: str,
        status: RunStatus | str = RunStatus.COMPLETED,
    ) -> None:
        run = self.get_run(run_id)
        run.end(status)  # validates status before Trackio is touched
        # NOTE: Trackio's atexit cleanup can't see runs created in an isolated
        # Context, so they must be finished here or buffered metrics are lost.
        if trackio_run := self._trackio_runs.pop(run_id, None):
            trackio_run.finish()

    def close(self) -> None:
        '''Ends runs that were never ended as CANCELLED, which also finishes their Trackio runs.'''
        for run in self._runs.values():
            if run.status.is_running():
                self.end_run(run_id=run.id, status=RunStatus.CANCELLED)

    def log(
        self,
        *,
        run_id: str,
        metrics: dict[str, Any],
        step: int | None = None,
    ) -> None:
        run = self.get_run(run_id=run_id)
        if not run.status.is_running():
            raise RuntimeError(
                f'{run} is not running, cannot log'
            )

        trackio_run = self._trackio_runs.get(run_id)
        if trackio_run is None:
            raise RuntimeError(f'run {run_id!r} has no Trackio run')

        trackio_run.log(metrics, step=step)
