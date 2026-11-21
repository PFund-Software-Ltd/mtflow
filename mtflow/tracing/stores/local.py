from mtflow.tracing.stores.base import BaseTracingStore
from mtflow.db import MTFlowDatabase


class LocalTracingStore(BaseTracingStore):
    def __init__(self, database: MTFlowDatabase):
        self._db = database
