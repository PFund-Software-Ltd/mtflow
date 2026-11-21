from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from pfund_blocks.enums.env import Environment
    from mtflow.tracking.run import MTFlowRun

import datetime

from abc import ABC, abstractmethod


class BaseTrackingStore(ABC):
    @abstractmethod
    def create_run(
        self,
        *,
        run_id: str,
        env: Environment,
        project: str,
        name: str | None = None,
        group: str | None = None,
        description: str = '',
        start_time: datetime.datetime,
    ) -> MTFlowRun:
        '''Persist a new run and return it with `name` assigned.

        run_id is client-minted (uuid4), so a retried call is idempotent.
        name, when None, is allocated by the store: the next free run_NNN
        within (env, project), in the same transaction as the insert.
        '''
