# ty: ignore[incompatible-attribute-override,incompatible-mutable-override]
from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar, Literal, override

if TYPE_CHECKING:
    from collections.abc import Callable

    from mtflow._pfeed_source.source import MTFlow  # noqa: F401, used as a string forward reference in the class bases

from pfeed.base.feed import BaseFeed
from pfeed.base.requests.base_request import BaseRequest

from mtflow._pfeed_source.data_category import MTFlowDataCategory
from mtflow._pfeed_source.data_model import MTFlowTrackingDataModel


class MTFlowTrackingFeed[PipelineT: bool = Literal[False]](
    BaseFeed[
        'MTFlow[PipelineT]',
        BaseRequest,
        MTFlowTrackingDataModel,
        PipelineT,
    ]
):
    DataModel: ClassVar[type[MTFlowTrackingDataModel]] = MTFlowTrackingDataModel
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

    @classmethod
    def create_data_model(cls, *args: Any, **kwargs: Any) -> MTFlowTrackingDataModel:
        raise NotImplementedError(
            f'{cls.__name__}.create_data_model() is not implemented yet'
        )

    def _get_default_transformations(
        self, request: BaseRequest, /
    ) -> list[Callable[..., Any]]:
        return []

    @override
    def run(self, use_prefect: bool = False, **prefect_kwargs: Any) -> Any:
        raise NotImplementedError('MTFlow Feed doesn\'t support pfeed\'s run() pattern')
