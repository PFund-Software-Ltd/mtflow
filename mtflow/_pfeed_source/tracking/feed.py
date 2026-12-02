# ty: ignore[incompatible-mutable-override]
from __future__ import annotations

from typing import Any, ClassVar, Literal

from pfund_blocks.enums.env import Environment

from mtflow._pfeed_source.base.feed import MTFlowBaseFeed
from mtflow._pfeed_source.data_category import MTFlowDataCategory
from mtflow._pfeed_source.tracking.data_handler import MTFlowTrackingDataHandler
from mtflow.enums import RunStatus
from mtflow.tracking.run import MTFlowRun


class MTFlowTrackingFeed[PipelineT: bool = Literal[False]](MTFlowBaseFeed[MTFlowRun, PipelineT]):
    DataModel: ClassVar[type[MTFlowRun]] = MTFlowRun
    DataHandler: ClassVar[type[MTFlowTrackingDataHandler]] = MTFlowTrackingDataHandler
    data_domain: ClassVar[MTFlowDataCategory] = MTFlowDataCategory.TRACKING_DATA
    _handler: MTFlowTrackingDataHandler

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
