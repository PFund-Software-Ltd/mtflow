from enum import StrEnum

# TODO: pfeed.enums.DataStorage was removed in pfeed's IO refactor
# from pfeed.enums import DataStorage


class Database(StrEnum):
    # TODO: was DataStorage.SQLITE
    # SQLITE = DataStorage.SQLITE
    SQLITE = 'SQLITE'
