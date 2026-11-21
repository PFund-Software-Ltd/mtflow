from mtflow.tracing.stores.base import BaseTracingStore


class RemoteTracingStore(BaseTracingStore):
    def __init__(self, server_url: str):
        self._server_url = server_url
