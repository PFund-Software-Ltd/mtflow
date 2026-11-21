from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from typing import ClassVar

from abc import ABC


# FIXME: draft only
class TrackingSQL(ABC):
    '''Statements for the run metadata schema, one subclass per database.

    Statement text is never shared across dialects: placeholder style and
    string functions both differ. Subclasses supply every constant.
    '''

    # The schema contract, shared by every dialect: v3 means the same logical
    # schema whether sqlite or postgres is underneath. Bump it in the same
    # commit that adds the MIGRATIONS entry, and add that entry to every
    # subclass -- a dialect that lags cannot open a database the others wrote.
    SCHEMA_VERSION: ClassVar[int] = 1

    # version -> statements taking the schema from (version - 1) to version.
    # Append only, and never edit a shipped entry: databases in the wild have
    # already run it, so an edit reaches new installs only and the two diverge
    # with no way to tell them apart. Correct a mistake with a new version.
    MIGRATIONS: ClassVar[dict[int, tuple[str, ...]]]

    CREATE_SCHEMA_VERSION_TABLE: ClassVar[str]
    SELECT_SCHEMA_VERSION: ClassVar[str]
    INSERT_SCHEMA_VERSION: ClassVar[str]
    UPDATE_SCHEMA_VERSION: ClassVar[str]

    INSERT_RUN: ClassVar[str]
    MAX_RUN_NUMBER: ClassVar[str]
    SELECT_RUN: ClassVar[str]
