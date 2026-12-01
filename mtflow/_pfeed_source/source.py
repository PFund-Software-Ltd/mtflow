from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, Literal

if TYPE_CHECKING:
    from enum import StrEnum

    from pfeed.base.feed import BaseFeed

from pfeed.enums import DataAccessType, DataProviderType
from pfeed.source import BaseSource, SourceMetadata

from mtflow._pfeed_source.data_category import MTFlowDataCategory
from mtflow._pfeed_source.tracking.feed import MTFlowTrackingFeed


class MTFlow[PipelineT: bool = Literal[False]](BaseSource[PipelineT]):
    Feeds: ClassVar[dict[StrEnum, type[BaseFeed]]] = {  # ty: ignore[incompatible-attribute-override]
        MTFlowDataCategory.TRACKING_DATA: MTFlowTrackingFeed,
    }
    metadata: ClassVar[SourceMetadata] = SourceMetadata(
        name='MTFLOW',
        url='https://mtflow.pfund.ai',
        data_categories={
            MTFlowDataCategory.TRACKING_DATA: {},
        },
        # the data is produced by mtflow itself
        provider_type=DataProviderType.VENUE,
        access_type=DataAccessType.FREE,
    )

    tracking_feed: MTFlowTrackingFeed[PipelineT]
