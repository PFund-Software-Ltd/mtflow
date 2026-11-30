from enum import StrEnum


class MTFlowDataCategory(StrEnum):
    '''Data categories of mtflow's data source, i.e. the keys of MTFlow.Feeds.'''

    TRACKING_DATA = 'TRACKING_DATA'
    # TODO: TRACING_DATA = 'TRACING_DATA'

    @property
    def feed_name(self) -> str:
        # e.g. MTFlowDataCategory.TRACKING_DATA -> tracking_feed
        return self.lower().replace('_data', '_feed')
