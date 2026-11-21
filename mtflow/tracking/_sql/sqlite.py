from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from typing import ClassVar

from mtflow.tracking._sql.base import TrackingSQL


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
