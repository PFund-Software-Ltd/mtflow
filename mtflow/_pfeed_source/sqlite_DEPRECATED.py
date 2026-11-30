from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from typing import ClassVar


# FIXME: draft only
class SQLiteTrackingSQL(TrackingSQL):
    MIGRATIONS: ClassVar[dict[int, tuple[str, ...]]] = {
        1: (
            """
            CREATE TABLE runs (
                id TEXT PRIMARY KEY,
                env TEXT,
                project TEXT NOT NULL,
                name TEXT,
                group_name TEXT,
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL,
                step INTEGER,
                start_time TEXT NOT NULL,
                end_time TEXT,
                trackio_run_id TEXT
            )
            """,
            # Partial index: a run is unnamed until it is activated, and several
            # runs may sit unnamed at once, so NULLs must not collide.
            """
            CREATE UNIQUE INDEX runs_env_project_name
            ON runs(env, project, name)
            WHERE env IS NOT NULL AND name IS NOT NULL
            """,
        ),
        # Adding version 2 looks like this -- append, never edit the above:
        # 2: ("ALTER TABLE runs ADD COLUMN metadata TEXT NOT NULL DEFAULT '{}'",),
    }

    # No IF NOT EXISTS on the tables above but yes on this one: the version
    # table is what decides whether the tables exist, so it is the one thing
    # that has to be safe to run against a database at any version, including
    # a database created before this table existed.
    CREATE_SCHEMA_VERSION_TABLE: ClassVar[str] = """
    CREATE TABLE IF NOT EXISTS schema_version (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        version INTEGER NOT NULL
    )
    """

    SELECT_SCHEMA_VERSION: ClassVar[str] = """
    SELECT version FROM schema_version WHERE id = 1
    """

    INSERT_SCHEMA_VERSION: ClassVar[str] = """
    INSERT INTO schema_version (id, version) VALUES (1, ?)
    """

    UPDATE_SCHEMA_VERSION: ClassVar[str] = """
    UPDATE schema_version SET version = ? WHERE id = 1
    """

    INSERT_RUN: ClassVar[str] = """
    INSERT INTO runs (
        id, env, project, name, group_name, description,
        status, step, start_time, end_time, trackio_run_id
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    # CAST strips the zero padding so run_009 -> 9 and run_010 -> 10 compare
    # numerically. A plain MAX(name) would rank run_99 above run_100.
    MAX_RUN_NUMBER: ClassVar[str] = """
    SELECT MAX(CAST(SUBSTR(name, 5) AS INTEGER))
    FROM runs
    WHERE env = ? AND project = ? AND name GLOB 'run_[0-9]*'
    """

    SELECT_RUN: ClassVar[str] = """
    SELECT id, env, project, name, group_name, description,
            status, step, start_time, end_time
    FROM runs
    WHERE id = ?
    """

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
