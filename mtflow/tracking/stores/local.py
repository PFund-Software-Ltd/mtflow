from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from pfeed.io.sql_io import SqlIO

import datetime

from pfund_blocks.enums.env import Environment

from mtflow.enums import RunStatus
from mtflow.tracking.run import MTFlowRun
from mtflow.tracking.stores.base import BaseTrackingStore


class LocalTrackingStore(BaseTrackingStore):
    '''Owns the database. The only place a run row is written.'''
    DEFAULT_DB_FILENAME: ClassVar[str] = 'mtflow.db'

    def __init__(self, io: SqlIO | None = None):
        import pfeed as pe

        # TODO: re-enable when pfeed's io is ready
        # self._io = io or pe.SQLiteIO(str(config.data_path / self.DEFAULT_DB_FILENAME))
        self._io = io

        self._feed = pe.MTFlow().tracking_feed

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
        with self._db.transaction() as conn:
            # FIXME: DRAFT only
            if name is None:
                row = conn.execute(self._sql.MAX_RUN_NUMBER, (env.value, project)).fetchone()
                name = f'run_{(row[0] or 0) + 1:03d}'
            conn.execute(self._sql.INSERT_RUN, (
                run_id, env.value, project, name, group, description,
                RunStatus.PENDING.value, None, start_time.isoformat(), None, None,
            ))
        return MTFlowRun(
            id=run_id, env=env, project=project, name=name, group=group,
            description=description, status=RunStatus.PENDING, start_time=start_time,
        )

    # FIXME: DRAFT only
    def _allocate_run_name(self, *, env: Environment, project: str) -> str:
        '''Next free run_NNN within (env, project). Caller holds the transaction.'''
        row: tuple[int | None] | None = self._db.conn.execute(
            self._sql.MAX_RUN_NUMBER, (env.value, project)
        ).fetchone()
        highest: int = (row[0] if row is not None else None) or 0
        return f'run_{highest + 1:03d}'
