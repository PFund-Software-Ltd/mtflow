from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar, Literal

if TYPE_CHECKING:
    from enum import StrEnum

    from pfeed.base.feed import BaseFeed
    from pfeed.io.sql_io import SqlIO

from pfeed.enums import DataAccessType, DataProviderType
from pfeed.source import BaseSource, SourceMetadata

from mtflow._pfeed_source.data_category import MTFlowDataCategory
from mtflow._pfeed_source.tracing.feed import MTFlowTracingFeed
from mtflow._pfeed_source.tracking.feed import MTFlowTrackingFeed


class MTFlow[PipelineT: bool = Literal[False]](BaseSource[PipelineT]):
    Feeds: ClassVar[dict[StrEnum, type[BaseFeed]]] = {  # ty: ignore[incompatible-attribute-override]
        MTFlowDataCategory.TRACKING_DATA: MTFlowTrackingFeed,
        MTFlowDataCategory.TRACING_DATA: MTFlowTracingFeed,
    }
    metadata: ClassVar[SourceMetadata] = SourceMetadata(
        name='MTFLOW',
        url='https://mtflow.pfund.ai',
        data_categories={
            MTFlowDataCategory.TRACKING_DATA: {},
            MTFlowDataCategory.TRACING_DATA: {},
        },
        # the data is produced by mtflow itself
        provider_type=DataProviderType.VENUE,
        access_type=DataAccessType.FREE,
    )

    tracking_feed: MTFlowTrackingFeed[PipelineT]
    tracing_feed: MTFlowTracingFeed[PipelineT]

    def __init__(
        self,
        *,
        io: SqlIO,
        pipeline_mode: bool = False,
        num_workers: int | None = None,
    ):
        '''
        Args:
            io: the database every feed of the source reads and writes,
                for feeds in different databases, use one source per io,
                e.g. pe.MTFlow(io=io1).tracking_feed, pe.MTFlow(io=io2).tracing_feed
        '''
        # NOTE: unlike pfeed's sources, where io is only given at load(), mtflow's feeds read and write
        # one database in every call; set before super().__init__(), which creates the feeds
        self._io = io
        super().__init__(pipeline_mode=pipeline_mode, num_workers=num_workers)

    @property
    def io(self) -> SqlIO:
        return self._io
