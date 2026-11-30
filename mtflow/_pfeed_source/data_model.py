from __future__ import annotations

from typing import ClassVar

from pfeed.base.data_model import BaseDataModel

from mtflow._pfeed_source.data_handler import MTFlowTrackingDataHandler


class MTFlowTrackingDataModel(BaseDataModel):
    '''Identifies mtflow's tracking data, e.g. a run record.'''

    DataHandler: ClassVar[type[MTFlowTrackingDataHandler]] = MTFlowTrackingDataHandler  # ty: ignore[incompatible-mutable-override]

    # TODO: fields, e.g. env, project
