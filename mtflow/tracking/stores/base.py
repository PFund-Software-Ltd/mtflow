from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar

if TYPE_CHECKING:
    from pfund_blocks.enums.env import Environment

    from mtflow.tracking.run import MTFlowRun
    from mtflow.typing import RunId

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
        *,
        run_id: str,
        metrics: dict[str, Any] | None = None,
        step: int | None = None,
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
    def search_runs(self, **where: Any) -> list[MTFlowRun]:
        '''Returns the recorded runs matching the column values, e.g. search_runs(project='demo'), all if none given.'''
        ...

    @abstractmethod
    def show_run(
        self,
        *,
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
