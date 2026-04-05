from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mtflow.tracking.run import MTFlowRun

import logging
from abc import ABC, abstractmethod

from pfund.enums import Environment


class BaseHistory(ABC):
    def __init__(self, env: Environment | str):
        import pfeed as pe
        self._logger = logging.getLogger('mtflow')
        self._env = Environment[env.upper()]
        self._feed = pe.PFund().component_feed

    @abstractmethod
    def _save(self, run: MTFlowRun):
        pass

    # TODO: storage is run-based, but we can pivot to component-based view for analysis
    # e.g. user wants to compare component in run001 and in run100
    # pivot() is used to switch the view to component-based
    def pivot(self, component_name: str):
        pass
    