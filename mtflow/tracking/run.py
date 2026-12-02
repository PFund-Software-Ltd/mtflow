from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar, Self

if TYPE_CHECKING:
    from pathlib import Path
    from types import TracebackType

    from mtflow.client import MTFlowClient

import uuid

from pfeed.base.sql_data_model import SqlDataModel
from pfeed.io.sql_io import Index
from pfund_blocks.enums.env import Environment
from pfund_kit.utils.temporal import get_utc_now
from pydantic import AwareDatetime, Field, PrivateAttr, field_validator

from mtflow.enums import EndStatus, RunStatus
from mtflow.typing import ArtifactName, ArtifactVersion


class MTFlowRun(SqlDataModel):
    '''A run, also its row in the runs table: every field is a column, in this order.

    State that isn't a column (e.g. a live handle) must be a PrivateAttr.
    '''

    table_name: ClassVar[str] = 'runs'
    primary_key: ClassVar[tuple[str, ...]] = ('run_id',)
    indexes: ClassVar[tuple[Index, ...]] = (
        # a run's name is unique within its (env, project), e.g. run_001
        Index('runs_env_project_run_name', ('env', 'project', 'run_name'), unique=True),
    )

    # NOTE: the fields are named run_id and run_name, not id and name, because they're also the columns,
    # where a bare id or name is vague, e.g. in a join; code uses the id and name properties below
    run_id: str = Field(
        default_factory=lambda: uuid.uuid4().hex,
        description='globally unique, opaque handle for this run',
    )
    env: Environment
    project: str
    run_name: str = Field(description='name of the run, e.g. run_001')
    group: str | None = Field(default=None)
    description: str = Field(default='', description='description of the run')
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description='extra data about the run, e.g. {"products": ["BTC_USDT_PERP"], "python_version": "3.13"}, recorded when the run starts',
    )
    status: RunStatus = Field(default=RunStatus.RUNNING)
    start_time: AwareDatetime = Field(default_factory=get_utc_now)
    end_time: AwareDatetime | None = None
    analytics: dict[str, float] = Field(
        default_factory=dict,
        description='results of the run, e.g. {"sharpe": 1.2}, logged with log(analytics=...), recorded when the run ends',
    )
    artifacts: dict[ArtifactName, ArtifactVersion] = Field(
        default_factory=dict,
        description='Trackio version of each artifact the run logged, the latest if logged more than once, e.g. {"models.lgbm.model": "v2"}, '
        'logged with log_artifact(), recorded when the run ends',
    )

    # the client that started the run and ends it, set by MTFlowClient.start_run(); None for a run only in memory
    _client: MTFlowClient | None = PrivateAttr(default=None)

    @field_validator('project', 'run_name', mode='before')
    @classmethod
    def _lower_names(cls, value: str) -> str:
        return value.lower()

    @property
    def id(self) -> str:
        '''The run's id, stored in the run_id column.'''
        return self.run_id

    @property
    def name(self) -> str:
        '''The run's name, stored in the run_name column, e.g. run_001.'''
        return self.run_name

    @property
    def client(self) -> MTFlowClient:
        '''The client that started the run, raises if it has none, e.g. a run only in memory.'''
        if self._client is None:
            raise RuntimeError(f'{self} has no client, start it with MTFlowClient.start_run()')
        return self._client

    def show(
        self,
        *,
        block_thread: bool | None = None,
        open_browser: bool = True,
        **show_kwargs: Any,
    ) -> Any:
        '''Launches the dashboard showing the run through its client's tracking store, see BaseTrackingStore.show_run().

        Args:
            block_thread: if True, blocks until Ctrl+C; False returns at once, e.g. to keep logging,
                the dashboard stops when the process exits; None blocks only if the run is finished and not in a notebook
            open_browser: if True, opens the dashboard in a browser tab
        '''
        return self.client.tracking.show_run(
            run_id=self.id,
            block_thread=block_thread,
            open_browser=open_browser,
            **show_kwargs,
        )

    def end(self, status: RunStatus | str = RunStatus.COMPLETED) -> None:
        '''Ends the run through its client, which records it and finishes its Trackio run.'''
        self.client.end_run(run_id=self.id, status=status)

    def _end(self, status: RunStatus | str) -> None:
        '''Marks the run ended, in memory only, the tracking store records it.'''
        if self.status.is_finished():
            raise ValueError(f"{self} is already finished")
        status = RunStatus(status.upper())
        if status not in EndStatus:
            raise ValueError(
                f"{status} is not an end status, use one of {[str(s) for s in EndStatus]}"
            )
        self.status = RunStatus(status.upper())
        self.end_time = get_utc_now()

    def _show(self) -> None:
        '''Shows the run in mtflow's own dashboard, called by the tracking store's show_run().'''
        # NOTE: the place to launch mtflow's own dashboard in the future; does nothing for now,
        # the tracking store shows the run's paired Trackio run in Trackio's dashboard

    def log(
        self,
        metrics: dict[str, Any] | None = None,
        step: int | None = None,
        *,
        analytics: dict[str, float] | None = None,
    ) -> None:
        '''Logs to this run through its client, see BaseTrackingStore.log().'''
        self.client.tracking.log(run_id=self.id, metrics=metrics, step=step, analytics=analytics)

    def log_artifact(
        self,
        name: ArtifactName,
        type: str,
        path: str | Path,
        *,
        description: str = '',
        metadata: dict[str, Any] | None = None,
        digest: str | None = None,
    ) -> None:
        '''Records a file or dir as an artifact this run made, see BaseTrackingStore.log_artifact().'''
        self.client.tracking.log_artifact(
            self.id,
            name,
            type,
            path,
            description=description,
            metadata=metadata,
            digest=digest,
        )

    def use_artifact(self, name: ArtifactName, run_name: str) -> None:
        '''Records that this run used the artifact `name` logged by the run `run_name`, see BaseTrackingStore.use_artifact().'''
        self.client.tracking.use_artifact(self.id, name, run_name)

    def __enter__(self) -> Self:
        _ = self.client  # raises if the run has no client to end it on exit
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> bool:
        '''Ends the run through its client, unless it was already ended in the block.'''
        if self._client is None or self.status.is_finished():
            return False
        if exc_type is KeyboardInterrupt:
            status = RunStatus.CANCELLED
        elif exc_type is not None:
            status = RunStatus.FAILED
        else:
            status = RunStatus.COMPLETED
        self.end(status)
        return False

    def __str__(self) -> str:
        return f"Run '{self.name}' (project={self.project}, env={self.env}, status={self.status})"
