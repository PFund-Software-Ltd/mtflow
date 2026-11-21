from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from mtflow.tracking._sql.base import TrackingSQL

import datetime

from pfund_blocks.enums.env import Environment

from mtflow.enums import RunStatus
from mtflow.tracking.run import MTFlowRun
from mtflow.db import MTFlowDatabase
from mtflow.tracking.stores.base import BaseTrackingStore


class LocalTrackingStore(BaseTrackingStore):
    '''Owns the database. The only place a run row is written.'''

    def __init__(self, database: MTFlowDatabase):
        from mtflow.tracking._sql import get_tracking_sql

        self._db = database
        self._sql: type[TrackingSQL] = get_tracking_sql(database.storage)
        self._migrate()

    def _migrate(self) -> None:
        '''Bring the database up to self._sql.SCHEMA_VERSION.

        Creating the schema is just migrating from version 0, so a fresh file
        and an upgrade take the same path and there is one definition of the
        tables rather than a CREATE that drifts from the ALTERs.

        Deliberately not CREATE TABLE IF NOT EXISTS: that no-ops against a
        database whose runs table exists but is a version behind, and the
        mismatch only surfaces later as `no such column` from some query deep
        in a call stack.
        '''
        sql = self._sql
        target: int = sql.SCHEMA_VERSION
        missing = [v for v in range(1, target + 1) if v not in sql.MIGRATIONS]
        if missing:
            raise RuntimeError(
                f'{sql.__name__} is missing migrations {missing} for schema '
                f'v{target}; every dialect must implement every version'
            )

        # One transaction over the whole upgrade: a migration that dies halfway
        # must not leave the database at a version that no code understands.
        with self._db.transaction() as conn:
            conn.execute(sql.CREATE_SCHEMA_VERSION_TABLE)
            row: tuple[int] | None = conn.execute(sql.SELECT_SCHEMA_VERSION).fetchone()
            current: int = row[0] if row is not None else 0
            if current > target:
                raise RuntimeError(
                    f'database {self._db.uri!r} is at schema v{current}, this '
                    f'mtflow understands v{target}. upgrade mtflow, or point '
                    f'database_uri at a different database.'
                )
            if current == target:
                return
            for version in range(current + 1, target + 1):
                for statement in sql.MIGRATIONS[version]:
                    conn.execute(statement)
            if row is None:
                conn.execute(sql.INSERT_SCHEMA_VERSION, (target,))
            else:
                conn.execute(sql.UPDATE_SCHEMA_VERSION, (target,))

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
