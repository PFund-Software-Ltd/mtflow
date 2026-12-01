from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

    from pfund_blocks.enums.env import Environment
    from trackio.run import Run as TrackioRun

    from mtflow.tracking.run import MTFlowRun

import os
from contextvars import Context

# NOTE: Trackio names its db after the project (<project>.db) and lists projects by those file names;
# TRACKIO_DIR is already per (env, project) (see _configure_trackio_dir()), so every Trackio project is
# this fixed name and its db is always <data_path>/runs/{ENV}/{project}/trackio.db
TRACKIO_PROJECT = 'trackio'


def _configure_trackio_dir(env: Environment, project: str) -> Path:
    '''Sets TRACKIO_DIR to the (env, project)'s path and returns that path.'''
    from mtflow import get_config

    # matches pfund's storage layout: <data_path>/runs/{ENV}/{project}/
    project_path = get_config().data_path / "runs" / str(env) / project
    os.environ.setdefault("TRACKIO_DIR", str(project_path))
    return project_path


def _assert_trackio_dir(env: Environment, project: str, project_path: Path) -> None:
    '''Raises if Trackio's TRACKIO_DIR is not the (env, project)'s path.

    Trackio reads TRACKIO_DIR once at import and never again, so the first run or dashboard
    (or any earlier `import trackio`) locks env and project for the process.
    '''
    from trackio.utils import TRACKIO_DIR

    if TRACKIO_DIR != project_path:
        raise RuntimeError(
            f'Trackio is locked to {TRACKIO_DIR!s} for this process, '
            f'cannot use (env={env}, project={project!r}) in {project_path!s}; '
            'Trackio runs and dashboards in one process must share the same env and project'
        )


def init_trackio_run(run: MTFlowRun, **trackio_kwargs: Any) -> TrackioRun:
    project_path = _configure_trackio_dir(run.env, run.project)

    import trackio  # NOTE: Must remain after TRACKIO_DIR is configured.

    _assert_trackio_dir(run.env, run.project, project_path)

    # A fresh Context isolates Trackio's current_run ContextVar, so this init
    # doesn't finish another active Trackio run.
    # NOTE: never use Trackio's fluent trackio.xxx APIs, always go through the
    # returned run handle so the target run is explicit.
    # server_url, if not given, falls back to TRACKIO_SERVER_URL inside trackio.init
    return Context().run(
        trackio.init,
        project=TRACKIO_PROJECT,
        name=run.name,
        group=run.group,
        **trackio_kwargs,
    )


def has_trackio_run(run: MTFlowRun) -> bool:
    '''Returns True if the run's paired Trackio run is recorded in its (env, project)'s trackio.db.'''
    project_path = _configure_trackio_dir(run.env, run.project)

    # NOTE: Must remain after TRACKIO_DIR is configured.
    from trackio.sqlite_storage import SQLiteStorage

    _assert_trackio_dir(run.env, run.project, project_path)
    # a Trackio run is named after its mtflow run, see init_trackio_run()
    return run.name in SQLiteStorage.get_runs(TRACKIO_PROJECT)


def show_trackio(env: Environment, project: str, **show_kwargs: Any) -> Any:
    '''Launches Trackio's dashboard of the (env, project)'s runs, see trackio.show() for show_kwargs.'''
    project_path = _configure_trackio_dir(env, project)

    import trackio  # NOTE: Must remain after TRACKIO_DIR is configured.

    _assert_trackio_dir(env, project, project_path)
    return trackio.show(project=TRACKIO_PROJECT, **show_kwargs)
