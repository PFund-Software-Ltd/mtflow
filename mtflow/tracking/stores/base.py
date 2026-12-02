from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar

if TYPE_CHECKING:
    from pathlib import Path

    from pfund_blocks.enums.env import Environment

    from mtflow.tracking.run import MTFlowRun
    from mtflow.typing import ArtifactName, RunId

from abc import ABC, abstractmethod

from mtflow.enums import RunStatus


class BaseTrackingStore(ABC):
    DEFAULT_PROJECT_NAME: ClassVar[str] = 'default_project'
    DEFAULT_DB_FILENAME: ClassVar[str] = 'mtflow.db'

    _runs: dict[RunId, MTFlowRun]

    @abstractmethod
    def start_run(
        self,
        *,
        env: Environment | str,
        project: str = DEFAULT_PROJECT_NAME,
        name: str | None = None,
        group: str | None = None,
        description: str = '',
        metadata: dict[str, Any] | None = None,
        **trackio_kwargs: Any,
    ) -> MTFlowRun:
        '''Creates a RUNNING run, also initializes a Trackio run if trackio_kwargs are given.'''
        ...

    def get_run(self, run_id: str) -> MTFlowRun:
        if run_id not in self._runs:
            raise KeyError(f'run {run_id!r} not found')
        return self._runs[run_id]

    @abstractmethod
    def end_run(
        self,
        *,
        run_id: str,
        status: RunStatus | str = RunStatus.COMPLETED,
    ) -> None:
        '''Ends a run with a finished status, COMPLETED by default.'''
        ...

    @abstractmethod
    def log(
        self,
        run_id: str,
        metrics: dict[str, Any] | None = None,
        step: int | None = None,
        *,
        analytics: dict[str, float] | None = None,
    ) -> None:
        '''Logs to a RUNNING run.

        Args:
            metrics: series for Trackio's dashboard, e.g. equity per bar, never saved in mtflow.db
            step: the metrics' step, auto-incremented if not given
            analytics: results of the run, e.g. {"sharpe": 1.2}, saved on the run's row when it ends
        '''
        ...

    @abstractmethod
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
        '''Records a file or dir as an artifact the RUNNING run made, in Trackio's dashboard.

        The files are referenced by their path, never copied. Does nothing if the run has no Trackio run.
        Logged right away: a dir's files are listed as they are now, files written into it later
        need another call, so log a file or dir once it's written.

        Args:
            name: the artifact's name, e.g. "models.lgbm.model"; logged again with other paths or another digest,
                in this run or a later one, it gets a new version, the run keeps the latest in run.artifacts
            type: the artifact's type, e.g. "model"
            path: the file or dir
            description: shown on the artifact's page
            metadata: shown on the version's page, must be JSON-serializable
            digest: a short fingerprint that identifies the files' content: the same digest means
                the same content, a different one means it changed.
                Trackio uses it to version the artifact: if the paths and digest are the same as the
                latest version's, it reuses that version, otherwise it creates a new one.
                None lets Trackio compute it, by hashing (sha256) every file, which reads them all.
                A given digest is used as is for every file, no file is read, e.g. pfund passes the
                hashes of what produced a component's model (its setup, source code and data), so a new
                version is created exactly when pfund would consider the old model stale.
        '''
        ...

    @abstractmethod
    def use_artifact(self, run_id: str, name: ArtifactName, run_name: str) -> None:
        '''Records that the RUNNING run used the artifact `name` logged by the run `run_name`, of the same env and project.

        Only links the runs in Trackio's dashboard, nothing is loaded.
        Does nothing if either run has no Trackio run, or `run_name` didn't log `name`.
        '''
        ...

    @abstractmethod
    def search_runs(self, **where: Any) -> list[MTFlowRun]:
        '''Returns the recorded runs matching the column values, e.g. search_runs(project='demo'), all if none given.'''
        ...

    @abstractmethod
    def show_run(
        self,
        run_id: str,
        block_thread: bool | None = None,
        open_browser: bool = True,
        **show_kwargs: Any,
    ) -> Any:
        '''Launches the dashboard showing the run (and the other runs of its env and project).

        Args:
            block_thread: if True, blocks until Ctrl+C, e.g. to browse finished runs;
                False returns at once, e.g. to log while watching, the dashboard stops when the process exits;
                None blocks only if the run is finished and not in a notebook
            open_browser: if True, opens the dashboard in a browser tab
        '''
        ...

    def close(self) -> None:
        '''Releases the store's resources, e.g. connections, no-op by default.'''
        return None
