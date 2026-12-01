from __future__ import annotations
from typing import Any, Callable, TYPE_CHECKING

if TYPE_CHECKING:
    from optuna.study import Study

import logging
import functools
from pathlib import Path


__all__ = [
    'patch_optuna',
]


_MTFLOW_PATCHED = '__mtflow_patched__'
_DB_FILENAME = 'optuna.db'

_logger = logging.getLogger(__name__)


def _resolve_optuna_database_uri() -> str | None:
    '''Returns the optuna.db uri of the active run, or None to leave optuna in memory.

    Resolved per call rather than cached: create_study() is called once for a whole
    study, and in strategy backtesting that happens before the first engine.run(), so
    there is no earlier moment at which the uri could have been stored.
    '''
    import mtflow

    run = mtflow.active_run()
    if run is None:
        _logger.debug('no active mtflow run, leaving optuna storage in memory')
        return None
    if run.env is None:
        _logger.debug(
            'run %s has no env yet, leaving optuna storage in memory - env is part of '
            + 'the path, so it must reach the client before the study is created',
            run.id,
        )
        return None

    # FIXME: use create_run_path()? now inside PFundBaseDataModel

    # NOTE: mirrors BaseEngine._create_run_path one level up: optuna.db is per env+project,
    # a sibling of Trackio's <project>.db and above run_name/, per the layout documented in pfeed's
    # PFundComponentDataHandler. One db holds every study, keyed by unique study_name.
    project_path = (
        Path(mtflow.get_config().data_path)
        / 'runs'
        / f'env={run.env}'
        / run.project.lower()
    )
    # NOTE: sqlite does not create missing parent directories, it just fails to open.
    project_path.mkdir(parents=True, exist_ok=True)
    return f'sqlite:///{project_path / _DB_FILENAME}'


def _wrap_create_study(original: Callable[..., Study]) -> Callable[..., Study]:
    @functools.wraps(original)
    def create_study(*args: Any, storage: Any = None, **kwargs: Any) -> Study:
        # NOTE: an explicit storage always wins - mtflow only fills in the blank. optuna's
        # create_study is keyword-only, so storage can never arrive through *args and be
        # mistaken for unset.
        return original(*args, storage=storage or _resolve_optuna_database_uri(), **kwargs)

    setattr(create_study, _MTFLOW_PATCHED, True)
    return create_study


def patch_optuna() -> None:
    '''Points storage-less optuna studies at the active run's optuna.db.

    Call once, at mtflow import: user code that does `from optuna import create_study`
    binds the name when its module is imported, and only a patch installed before that
    is visible to it. The usual `optuna.create_study(...)` resolves at call time and is
    caught whenever the patch lands.

    Left alone deliberately: load_study/delete_study/copy_study, where storage is a
    required argument, so the caller has already chosen one.
    '''
    import optuna
    import optuna.study
    import optuna.study.study

    # NOTE: optuna/__init__.py and optuna/study/__init__.py each do
    # `from ... import create_study`, so one function is reachable under three module
    # attributes and user code may call any of them.
    for module in (optuna, optuna.study, optuna.study.study):
        original = module.create_study
        # idempotent: if the sentinel is already there, we are in the chain, whether the
        # binding is our wrapper or someone else's wrapper around it.
        if getattr(original, _MTFLOW_PATCHED, False):
            continue
        module.create_study = _wrap_create_study(original)
