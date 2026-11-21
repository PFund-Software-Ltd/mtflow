import datetime

import msgspec
from pydantic import BaseModel
from pfund_blocks.enums.env import Environment


class CreateRunRequest(BaseModel):
    '''Body of POST /{VERSION}/runs.

    Mirrors BaseTrackingStore.create_run's signature exactly. The client owns
    every field here; `name` is the one the store may fill in when None.
    '''
    run_id: str
    env: Environment
    project: str
    name: str | None = None
    group: str | None = None
    description: str = ''
    start_time: datetime.datetime


class MetricEntry(msgspec.Struct, frozen=True):
    '''One log_metrics call, captured for later sending.'''
    run_id: str
    step: int
    metrics: dict[str, float]
    timestamp: datetime.datetime
