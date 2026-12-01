from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from pfeed.io.sql_io import Connection, SqlTable, Where

import re

from pfeed.base.sql_data_handler import SqlDataHandler
from pfund_blocks.enums.env import Environment

from mtflow.enums import RunStatus
from mtflow.tracking.run import MTFlowRun


class MTFlowRunDataHandler(SqlDataHandler):
    '''Persists mtflow's runs through a SqlIO, one row per run (see MTFlowRun).'''

    tables: ClassVar[tuple[SqlTable, ...]] = (MTFlowRun.table,)
    # names allocated by next_run_name(), e.g. run_001; a run named otherwise by the user doesn't count
    RUN_NAME_PREFIX: ClassVar[str] = 'run_'
    _RUN_NAME_PATTERN: ClassVar[re.Pattern[str]] = re.compile(rf'{RUN_NAME_PREFIX}(\d+)')

    def save_run(self, run: MTFlowRun, *, conn: Connection | None = None) -> None:
        '''Writes the run's row, replacing the row of the same run id, e.g. when the run ends.

        Raises the driver's integrity error if another run of the (env, project) has the same name.
        '''
        with self.transaction(conn) as tx_conn:
            self._io.upsert(MTFlowRun.table, [run.to_row()], conn=tx_conn)

    def read_runs(
        self, where: Where | None = None, *, conn: Connection | None = None
    ) -> list[MTFlowRun]:
        '''Returns the recorded runs matching `where` (all if None), e.g. {'project': 'demo'}, in no particular order.'''
        where = dict(where or {})
        # enums are stored by value, so e.g. 'completed' must become RunStatus.COMPLETED to match
        if (env := where.get('env')) is not None:
            where['env'] = Environment(str(env).upper())
        if (status := where.get('status')) is not None:
            where['status'] = RunStatus(str(status).upper())
        with self.transaction(conn) as tx_conn:
            frame = self._io.read(MTFlowRun.table, where, conn=tx_conn)
        return MTFlowRun.from_frame(frame)

    def next_run_name(
        self, env: Environment, project: str, *, conn: Connection | None = None
    ) -> str:
        '''Returns the name after the highest allocated one in the (env, project), e.g. run_043 after run_042.

        Only reserved if the new run is saved in the same transaction (pass the same conn),
        otherwise a concurrent writer can be given the same name.
        '''
        with self.transaction(conn) as tx_conn:
            # filtered in Python, not with a dialect-specific pattern match (e.g. SQLite's GLOB) in SQL
            names = self._io.read(
                MTFlowRun.table,
                where={'env': env, 'project': project},
                columns=['name'],
                conn=tx_conn,
            )['name']
        numbers = [
            int(match.group(1))
            for name in names
            if (match := self._RUN_NAME_PATTERN.fullmatch(name))
        ]
        return f'{self.RUN_NAME_PREFIX}{max(numbers, default=0) + 1:03d}'
