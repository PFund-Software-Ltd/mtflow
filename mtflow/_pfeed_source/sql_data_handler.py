from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

if TYPE_CHECKING:
    from collections.abc import Generator

    from pfeed.io.sql_io import Connection, SqlIO, SQLTable

from contextlib import contextmanager


# TODO: candidate for pfeed (e.g. pfeed.base.sql_data_handler), so pfund and alphafund can reuse it.
# It doesn't subclass pfeed's BaseDataHandler, which is a dataset handler (DatasetKey, partitions, frames),
# just as SqlIO doesn't subclass BaseIO; it borrows its concept: domain logic between data models and an IO.
class SQLDataHandler:
    """Domain logic between SQL data models (rows, see pfeed's SqlDataModel) and a SqlIO.

    Bound to the IO only, not to one data model: like a table, it manages many rows,
    e.g. it allocates a new row's key before the row exists.
    Owns the tables (their schema); the IO owns the database and how rows are stored in it.
    """

    # every table the handler reads or writes, parents before children (see SqlIO.create_tables())
    Tables: ClassVar[tuple[SQLTable, ...]]

    def __init__(self, io: SqlIO):
        self._io = io

    @property
    def io(self) -> SqlIO:
        return self._io

    @contextmanager
    def transaction(self, conn: Connection | None = None) -> Generator[Connection]:
        """Yields a connection in a transaction where the handler's tables exist.

        Several of the handler's methods given the yielded conn commit or roll back together.
        Tables are created in the same transaction as the writes, so a new database never holds half of them.
        """
        with self._io.transaction(conn) as tx_conn:
            self._io.create_tables(self.Tables, conn=tx_conn)
            yield tx_conn

    def __repr__(self) -> str:
        return f'{type(self).__name__}(io={self._io})'
