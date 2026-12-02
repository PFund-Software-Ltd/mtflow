# ty: ignore[incompatible-attribute-override]
from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar, Literal, override

if TYPE_CHECKING:
    from collections.abc import Callable

    from mtflow._pfeed_source.source import MTFlow

from pfeed.base.feed import BaseFeed
from pfeed.base.requests.base_request import BaseRequest
from pfund_blocks.enums.env import Environment

from mtflow._pfeed_source.data_category import MTFlowDataCategory
from mtflow._pfeed_source.tracking.data_handler import MTFlowRunDataHandler
from mtflow.enums import RunStatus
from mtflow.tracking.run import MTFlowRun


# NOTE: a conscious break from pfeed's dataflow pattern, where a feed builds a dataflow
# (create_dataflow()) from a request, and the dataflow creates the data handler from the data model
# to read/write. Tracking has no request and no pipeline: writes are eager single rows, transactional
# (e.g. name allocation + insert) and must raise, so register_run()/save_run() use the handler directly.
# If later on it wants to follow pfeed's dataflow pattern,
# SqlDataHandler will need to integrate with BaseDataHandler (created by dataflow) in pfeed
class MTFlowTrackingFeed[PipelineT: bool = Literal[False]](
    BaseFeed[
        'MTFlow[PipelineT]',
        BaseRequest,
        # NOTE: a SqlDataModel, BaseFeed bounds it to BaseDataModel; the ignores go away once pfeed allows SQL data models
        MTFlowRun,  # ty: ignore[invalid-type-arguments]
        PipelineT,
    ]
):
    # NOTE: the tracked data models are SQL rows (pfeed's SqlDataModel), not pfeed's BaseDataModel,
    # and the handler a SqlDataHandler, not pfeed's BaseDataHandler, so they are set on the feed:
    # MTFlowRun stays a plain row, free of feed plumbing
    DataModel: ClassVar[type[MTFlowRun]] = MTFlowRun
    DataHandler: ClassVar[type[MTFlowRunDataHandler]] = MTFlowRunDataHandler
    data_domain: ClassVar[MTFlowDataCategory] = MTFlowDataCategory.TRACKING_DATA

    @override
    def __init__(
        self,
        data_source: MTFlow[PipelineT],
        pipeline_mode: bool = False,
        num_workers: int | None = None,
    ):
        # eager, one call per record, there is nothing to queue and run later
        if pipeline_mode:
            raise ValueError(
                f'{type(self).__name__} doesn\'t support pipeline mode, pipeline_mode must be False'
            )
        super().__init__(
            data_source, pipeline_mode=pipeline_mode, num_workers=num_workers
        )
        # one handler kept for the feed's life, so its tables are created once (see SqlDataHandler.transaction())
        self._handler = self.DataHandler(data_source.io)

    @classmethod
    def create_data_model(  # ty: ignore[incompatible-method-override]
        cls,
        env: Environment | str,
        project: str,
        name: str,
        group: str | None = None,
        description: str = '',
        metadata: dict[str, Any] | None = None,
    ) -> MTFlowRun:
        '''Creates a RUNNING run, in memory only, see register_run() to also record it.'''
        return cls.DataModel(
            env=env,
            project=project,
            run_name=name,
            group=group,
            description=description,
            metadata=metadata or {},
        )

    # the tracking feed's data model is a run
    create_run = create_data_model

    def register_run(
        self,
        env: Environment | str,
        project: str,
        *,
        name: str | None = None,
        group: str | None = None,
        description: str = '',
        metadata: dict[str, Any] | None = None,
    ) -> MTFlowRun:
        '''Registers a new RUNNING run, eagerly: creates it (see create_run()) and records it.

        Args:
            name: the run's name, unique in its (env, project).
                None allocates the next one, e.g. run_043 after run_042: the name is allocated and the run recorded
                in one transaction, so concurrent runs (e.g. other processes of an Optuna study) get different names.
        '''
        handler = self._handler
        with handler.transaction() as conn:
            if name is None:
                # validated as the run's env would be, the handler filters by it
                name = handler.next_run_name(Environment(env), project, conn=conn)
            run = self.create_run(
                env, project, name, group=group, description=description, metadata=metadata
            )
            handler.save_run(run, conn=conn)
        return run

    def save_run(self, run: MTFlowRun) -> None:
        '''Records the run's current state, eagerly, replacing the recorded one, e.g. when the run ends.

        Errors raise, nothing is recorded and swallowed like in a dataflow.

        Args:
            run: the run to record, its whole state is written.
        '''
        self._handler.save_run(run)

    # NOTE: a quick read in place of pfeed's retrieve(), which goes through a dataflow
    def read_runs(self, **where: Any) -> list[MTFlowRun]:
        '''Returns the recorded runs matching the column values, e.g. read_runs(project='demo'), all if none given.

        Read back as runs with no client, so they can't be ended or logged to.
        '''
        # enums are stored by value, so e.g. 'completed' must become RunStatus.COMPLETED to match
        if (env := where.get('env')) is not None:
            where['env'] = Environment(str(env).upper())
        if (status := where.get('status')) is not None:
            where['status'] = RunStatus(str(status).upper())
        return self._handler.read_runs(where)

    def _get_default_transformations(
        self, request: BaseRequest, /
    ) -> list[Callable[..., Any]]:
        return []

    @override
    def run(self, use_prefect: bool = False, **prefect_kwargs: Any) -> Any:
        raise NotImplementedError('MTFlow Feed doesn\'t support pfeed\'s run() pattern')
