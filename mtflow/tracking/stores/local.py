from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar

if TYPE_CHECKING:
    from pfeed.io.sql_io import SqlIO
    from trackio.run import Run as TrackioRun

    from mtflow._pfeed_source.tracking.feed import MTFlowTrackingFeed
    from mtflow.typing import ArtifactName, ArtifactVersion, RunId

from pathlib import Path

from pfund_blocks.enums.env import Environment

from mtflow.enums import RunStatus
from mtflow.tracking.run import MTFlowRun
from mtflow.tracking.stores.base import BaseTrackingStore


class LocalTrackingStore(BaseTrackingStore):
    # every open Trackio run in the process, by run id, shared by all stores,
    # so the tracing store can log a run's traces to it;
    # TEMPORARY: class level only for the Trackio UI bridge, see mtflow.tracing.integrations.trackio
    _trackio_runs: ClassVar[dict[RunId, TrackioRun]] = {}

    def __init__(self, io: SqlIO | None = None):
        self._io = io  # None means use the default SQLite file, opened on first use
        self._feed: MTFlowTrackingFeed | None = None
        self._runs: dict[RunId, MTFlowRun] = {}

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

    @property
    def feed(self) -> MTFlowTrackingFeed:
        # NOTE: created lazily, after the io it's bound to
        if self._feed is None:
            import pfeed as pe

            self._feed = pe.MTFlow(io=self.io).tracking_feed
        return self._feed

    def start_run(
        self,
        *,
        env: Environment | str,
        project: str = BaseTrackingStore.DEFAULT_PROJECT_NAME,
        name: str | None = None,
        group: str | None = None,
        description: str = '',
        metadata: dict[str, Any] | None = None,
        **trackio_kwargs: Any,
    ) -> MTFlowRun:
        from mtflow.tracking.integrations.trackio import init_trackio_run

        # with name=None, the next name is allocated and the run recorded in one transaction
        run = self.feed.register_run(
            env,
            project,
            name=name,
            group=group,
            description=description,
            metadata=metadata,
        )
        # registered after it's recorded, so a run that failed to be recorded is never tracked;
        # a duplicate run id is rejected by the table's primary key
        self._runs[run.id] = run

        if trackio_kwargs:
            trackio_run = init_trackio_run(run, **trackio_kwargs)
            self._trackio_runs[run.id] = trackio_run

        return run

    @classmethod
    def get_trackio_run(cls, run_id: RunId) -> TrackioRun | None:
        '''The run's Trackio run, None if the run was started without Trackio or has ended.
        TEMPORARY: only for the Trackio UI bridge, see mtflow.tracing.integrations.trackio'''
        return cls._trackio_runs.get(run_id)

    def end_run(
        self,
        *,
        run_id: str,
        status: RunStatus | str = RunStatus.COMPLETED,
    ) -> None:
        run = self.get_run(run_id)
        run._end(status)  # validates status before Trackio is touched
        # NOTE: Trackio's atexit cleanup can't see runs created in an isolated
        # Context, so they must be finished here or buffered metrics are lost;
        # finished before the run is saved, so a failed save doesn't lose them too
        if trackio_run := self._trackio_runs.pop(run_id, None):
            trackio_run.finish()
        self.feed.save_run(run)

    def close(self) -> None:
        '''Ends runs that were never ended as CANCELLED, which also finishes their Trackio runs.'''
        for run in self._runs.values():
            if run.status.is_running():
                self.end_run(run_id=run.id, status=RunStatus.CANCELLED)

    def log(
        self,
        run_id: str,
        metrics: dict[str, Any] | None = None,
        step: int | None = None,
        *,
        analytics: dict[str, float] | None = None,
    ) -> None:
        run = self.get_run(run_id=run_id)
        if not run.status.is_running():
            raise RuntimeError(
                f'{run} is not running, cannot log'
            )
        if analytics:
            # in memory only, end_run() saves them with the run
            run.analytics.update(analytics)
        if metrics:
            trackio_run = self._trackio_runs.get(run_id)
            if trackio_run is None:
                raise RuntimeError(f'{run} has no Trackio run to log metrics to')
            trackio_run.log(metrics, step=step)

    def log_artifact(
        self,
        run_id: str,
        name: ArtifactName,
        type: str,
        path: str | Path,
        *,
        description: str = '',
        metadata: dict[str, Any] | None = None,
        digest: str | None = None,
    ) -> None:
        from mtflow.tracking.integrations.trackio import log_trackio_artifact

        run = self.get_run(run_id=run_id)
        if not run.status.is_running():
            raise RuntimeError(f'{run} is not running, cannot log an artifact')
        # NOTE: artifacts are only tracked in Trackio for now, so without a Trackio run there is nothing to record
        trackio_run = self._trackio_runs.get(run_id)
        if trackio_run is None:
            return
        version = log_trackio_artifact(
            trackio_run,
            name=name,
            type=type,
            path=Path(path),
            description=description,
            metadata=metadata,
            digest=digest,
        )
        # in memory only, end_run() saves them with the run; use_artifact() of a later run looks it up there
        run.artifacts[name] = version

    def use_artifact(self, run_id: str, name: ArtifactName, run_name: str) -> None:
        from mtflow.tracking.integrations.trackio import use_trackio_artifact

        run = self.get_run(run_id=run_id)
        if not run.status.is_running():
            raise RuntimeError(f'{run} is not running, cannot use an artifact')
        trackio_run = self._trackio_runs.get(run_id)
        if trackio_run is None:
            return
        version = self._get_artifact_version(run, name, run_name)
        if version is None:
            return
        use_trackio_artifact(trackio_run, f'{name}:{version}')

    def _get_artifact_version(
        self, run: MTFlowRun, name: ArtifactName, run_name: str
    ) -> ArtifactVersion | None:
        '''The Trackio version of the artifact `name` logged by the run `run_name` of `run`'s (env, project), None if none.'''
        run_name = run_name.lower()  # stored lowered, see MTFlowRun._lower_names()
        # a run of this store first: a running one has its artifacts in memory only, see log_artifact()
        producers = [
            r for r in self._runs.values()
            if (r.env, r.project, r.name) == (run.env, run.project, run_name)
        ] or self.feed.read_runs(env=run.env, project=run.project, run_name=run_name)
        if not producers:
            return None
        return producers[0].artifacts.get(name)

    def search_runs(self, **where: Any) -> list[MTFlowRun]:
        return self.feed.read_runs(**where)

    def show_run(
        self,
        run_id: str,
        block_thread: bool | None = None,
        open_browser: bool = True,
        **show_kwargs: Any,
    ) -> Any:
        from mtflow.tracking.integrations.trackio import has_trackio_run, show_trackio

        if run_id in self._runs:
            run = self.get_run(run_id)
        else:
            # NOTE: a run started by another process (e.g. yesterday's) is read back from the database;
            # only show_run() does this, end_run() and log() only act on runs started by this store
            runs = self.feed.read_runs(run_id=run_id)
            if not runs:
                raise KeyError(f'run {run_id!r} not found')
            run = runs[0]
        run._show()
        # NOTE: mtflow has no dashboard of its own yet (see run._show()), so Trackio's is the dashboard,
        # which only has runs paired with a Trackio run; see show_trackio() for show_kwargs
        # a running Trackio run is held in memory, a finished one (ended here or elsewhere) is looked up in its <project>.db
        if run_id not in self._trackio_runs and not has_trackio_run(run):
            raise RuntimeError(
                f'{run} has no Trackio run to show, start it with Trackio kwargs, e.g. config={{...}}'
            )
        if block_thread is None and run.status.is_running():
            # NOTE: a running run still has metrics to log, blocking would stop it;
            # otherwise None is left to Trackio, which blocks in a script but not in a notebook
            block_thread = False
        return show_trackio(
            run.env,
            run.project,
            block_thread=block_thread,
            open_browser=open_browser,
            **show_kwargs,
        )
