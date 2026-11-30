from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

    from trackio.run import Run as TrackioRun

    from mtflow.tracking.run import MTFlowRun

import os
from contextvars import Context


def _configure_trackio_dir(run: MTFlowRun) -> Path:
    '''Sets TRACKIO_DIR to the run's project path and returns that path.'''
    from mtflow import get_config

    # matches pfund's storage layout: <data_path>/runs/{ENV}/{project}/
    project_path = get_config().data_path / "runs" / str(run.env) / run.project
    os.environ.setdefault("TRACKIO_DIR", str(project_path))
    return project_path


def _assert_trackio_dir(run: MTFlowRun, project_path: Path) -> None:
    '''Raises if Trackio's TRACKIO_DIR is not the run's project path.

    Trackio reads TRACKIO_DIR once at import and never again, so the first run
    (or any earlier `import trackio`) locks env and project for the process.
    '''
    from trackio.utils import TRACKIO_DIR

    if TRACKIO_DIR != project_path:
        raise RuntimeError(
            f'Trackio is locked to {TRACKIO_DIR!s} for this process, '
            f'cannot track run (env={run.env}, project={run.project!r}) in {project_path!s}; '
            'Trackio runs in one process must share the same env and project'
        )


def init_trackio_run(run: MTFlowRun, **trackio_kwargs: Any) -> TrackioRun:
    project_path = _configure_trackio_dir(run)

    import trackio  # NOTE: Must remain after TRACKIO_DIR is configured.

    _assert_trackio_dir(run, project_path)

    # A fresh Context isolates Trackio's current_run ContextVar, so this init
    # doesn't finish another active Trackio run.
    # NOTE: never use Trackio's fluent trackio.xxx APIs, always go through the
    # returned run handle so the target run is explicit.
    # server_url, if not given, falls back to TRACKIO_SERVER_URL inside trackio.init
    return Context().run(
        trackio.init,
        project=run.project,
        name=run.name,
        group=run.group,
        **trackio_kwargs,
    )
