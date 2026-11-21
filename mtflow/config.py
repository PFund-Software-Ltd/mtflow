from __future__ import annotations
from typing import Any

from pathlib import Path

from pfund_blocks.enums.env import Environment

from pfund_kit import logging as kit_logging
from pfund_kit.config import Configuration


__all__ = [
    'configure',
    'configure_logging',
    'get_config',
    'setup_logging',
]


project_name = 'mtflow'
_config: MTFlowConfig | None = None


def setup_logging(
    env: Environment | str | None = None,
    reset: bool = False,
    litestar_logging_config: dict[str, Any] | None = None,
) -> None:
    """Configure mtflow logging for an environment."""
    env = Environment[env.upper()] if isinstance(env, str) else env
    mtflow_config = get_config()
    # NOTE: override the logging config cache with litestar logging config
    # so that in pfund_kit's logging setup, it will use litestar logging config instead
    if litestar_logging_config is not None:
        mtflow_config._logging_config_cache = litestar_logging_config
    kit_logging.setup_logging(mtflow_config, env=env, reset=reset)


def get_config() -> MTFlowConfig:
    """Lazy singleton - only creates config when first called.
    Also loads the .env file.
    """
    global _config
    if _config is None:
        _config = MTFlowConfig()
    return _config


def get_logging_config() -> dict[str, Any]:
    return kit_logging.get_logging_config(get_config())


def configure(
    data_path: str | None = None,
    log_path: str | None = None,
    cache_path: str | None = None,
    num_workers: int | None = None,
    server_url: str | None = None,
    persist: bool = False,
) -> MTFlowConfig:
    '''
    Configures the global config object.
    Args:
        num_workers: Number of workers to use for the WS server, equivalent to --web-concurrency in litestar.
        server_url: Base URL of the mtflow server, e.g. "http://localhost:8000".
            Use the http:// scheme - the transports derive ws:// from it as needed.
            If empty, mtflow runs locally without a server.
        persist: If True, the config will be saved to the config file.
    '''
    config = get_config()
    config_dict = config.to_dict()

    # Apply updates for non-None values
    for k in config_dict:
        v = locals().get(k)
        if v is not None:
            if '_path' in k:
                v = Path(v)
            elif k == 'num_workers':
                v = max(int(v), 1)
            setattr(config, k, v)

    config.ensure_dirs()

    if persist:
        config.save()

    return config


def configure_logging(
    logging_config: dict[str, Any] | None = None, debug: bool = False
) -> dict[str, Any]:
    return kit_logging.configure_logging(
        get_config(), overrides=logging_config, debug=debug
    )


class MTFlowConfig(Configuration):
    def __init__(self):
        from pfund_kit.utils import load_env_file

        _ = load_env_file(verbose=False, override=False)
        super().__init__(project_name=project_name, source_file=__file__)

    def _initialize_from_data(self):
        self.num_workers = int(self._data.get('num_workers', 1))
        # NOTE: only the persisted value belongs here - MTFLOW_SERVER_URL is resolved
        # by the client (arg > env > config), so an env value never gets saved back
        # to the config file by configure(persist=True).
        self.server_url: str = self._data.get('server_url', None)

    def to_dict(self) -> dict[str, Any]:
        return {
            **super().to_dict(),
            'num_workers': self.num_workers,
            'server_url': self.server_url,
        }

    def prepare_docker_context(self):
        pass
