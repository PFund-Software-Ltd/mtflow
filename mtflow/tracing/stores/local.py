from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from pfeed.io.sql_io import SqlIO

import datetime

from pfund_blocks.enums.env import Environment

from mtflow.enums import RunStatus
from mtflow.tracing.stores.base import BaseTracingStore


class LocalTracingStore(BaseTracingStore):
    DEFAULT_DB_FILENAME = 'mtflow.duckdb'

    def __init__(self, io: SqlIO | None = None):
        import pfeed as pe

    #     # TODO: re-enable when pfeed's io is ready
        self._io = io or pe.DuckDBIO(str(config.data_path / self.DEFAULT_DB_FILENAME))
    #     self._io = io
