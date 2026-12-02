# ty: ignore[incompatible-attribute-override]
from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar, Literal, override

if TYPE_CHECKING:
    from collections.abc import Callable

    from pfeed.base.sql_data_handler import SqlDataHandler

    from mtflow._pfeed_source.source import MTFlow

from abc import ABC

from pfeed.base.feed import BaseFeed
from pfeed.base.requests.base_request import BaseRequest
from pfeed.base.sql_data_model import SqlDataModel

from mtflow._pfeed_source.data_category import MTFlowDataCategory


# NOTE: a conscious break from pfeed's dataflow pattern, where a feed builds a dataflow
# (create_dataflow()) from a request, and the dataflow creates the data handler from the data model
# to read/write. mtflow's feeds have no request and no pipeline: writes are eager and transactional
# (e.g. a run's name allocation + insert) and must raise, so they use the handler directly.
# If later on they want to follow pfeed's dataflow pattern,
# SqlDataHandler will need to integrate with BaseDataHandler (created by dataflow) in pfeed
class MTFlowBaseFeed[DataModelT: SqlDataModel, PipelineT: bool = Literal[False]](
    BaseFeed[
        'MTFlow[PipelineT]',
        BaseRequest,
        # NOTE: a SqlDataModel, BaseFeed bounds it to BaseDataModel; the ignores go away once pfeed allows SQL data models
        DataModelT,  # ty: ignore[invalid-type-arguments]
        PipelineT,
    ],
    ABC,
):
    '''A feed of mtflow's own data, read and written eagerly through its SqlDataHandler.

    NOTE: the data models are SQL rows (pfeed's SqlDataModel), not pfeed's BaseDataModel,
    and the handler a SqlDataHandler, not pfeed's BaseDataHandler, so they are set on the feed:
    the rows stay plain, free of feed plumbing
    '''

    DataModel: ClassVar[type[SqlDataModel]]
    DataHandler: ClassVar[type[SqlDataHandler]]
    data_domain: ClassVar[MTFlowDataCategory]

    @override
    def __init__(
        self,
        data_source: MTFlow[PipelineT],
        pipeline_mode: bool = False,
        num_workers: int | None = None,
    ):
        # eager, one call per write, there is nothing to queue and run later
        if pipeline_mode:
            raise ValueError(
                f'{type(self).__name__} doesn\'t support pipeline mode, pipeline_mode must be False'
            )
        super().__init__(data_source, pipeline_mode=pipeline_mode, num_workers=num_workers)
        # one handler kept for the feed's life, so its tables are created once (see SqlDataHandler.transaction())
        self._handler = self.DataHandler(data_source.io)

    @override
    def _get_default_transformations(self, request: BaseRequest, /) -> list[Callable[..., Any]]:
        return []

    @override
    def run(self, use_prefect: bool = False, **prefect_kwargs: Any) -> Any:
        raise NotImplementedError('MTFlow Feed doesn\'t support pfeed\'s run() pattern')
