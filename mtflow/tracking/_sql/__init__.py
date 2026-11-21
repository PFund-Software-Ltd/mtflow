from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from mtflow.tracking._sql.base import TrackingSQL

# runtime import: the match-case below matches against Database members
from mtflow.enums import Database


def get_tracking_sql(database: Database) -> type[TrackingSQL]:
    match database:
        case Database.SQLITE:
            from mtflow.tracking._sql.sqlite import SQLiteTrackingSQL
            return SQLiteTrackingSQL
        case _:
            raise NotImplementedError(
                f'run metadata schema is not implemented for {database}'
            )
