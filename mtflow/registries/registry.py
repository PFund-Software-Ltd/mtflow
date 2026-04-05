from __future__ import annotations
from typing import TYPE_CHECKING, TypeAlias
if TYPE_CHECKING:
    from pfund._typing import EngineName, ComponentName

from pfeed.enums.data_category import DataCategory
from pfund.enums.component_type import ComponentType
from mtflow.enums.component_stage import Stage


class Registry:
    def __init__(self, stage: Stage):
        self._stage = stage
