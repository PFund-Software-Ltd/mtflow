from abc import ABC, abstractmethod


class BaseTracingStore(ABC):
    DEFAULT_DB_FILENAME = 'mtflow.db'
