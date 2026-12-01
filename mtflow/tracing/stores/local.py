from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from pfeed.io.sql_io import SqlIO

import datetime

from pfund_blocks.enums.env import Environment

from mtflow.enums import RunStatus
from mtflow.tracing.stores.base import BaseTracingStore


class LocalTracingStore(BaseTracingStore):

    def __init__(self, io: SqlIO | None = None):
        import pfeed as pe

        self._io = io  # None means use the default SQLite file, opened on first use

    @property
    def io(self) -> SqlIO:
        if self._io is None:
            import pfeed as pe

            from mtflow import get_config

            # NOTE: resolved lazily, so mtflow.configure(data_path=...) takes effect
            # as long as it's called before the first run is started
            # TODO: confirm pe.SQLiteIO's signature when pfeed's io is ready
            self._io = pe.SQLiteIO(str(get_config().data_path / self.DEFAULT_DB_FILENAME))
        return self._io
