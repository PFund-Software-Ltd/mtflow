from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from pathlib import Path

    from pfund_blocks.enums.env import Environment
    from trackio.run import Run as TrackioRun

    from mtflow.tracking.run import MTFlowRun

import os
import re
from contextvars import Context

# the dashboard's browser tab title, Trackio's is "Trackio Dashboard"
DASHBOARD_TITLE = 'mtflow Dashboard'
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


def _create_trackio_frontend() -> Path | None:
    '''Returns a folder serving Trackio's bundled frontend titled DASHBOARD_TITLE, None if it can't be made.

    Only index.html is rewritten, its assets (the JS/CSS) are symlinked to Trackio's,
    so the folder follows Trackio's upgrades; if the bundle's layout changes, Trackio's own frontend is used.
    '''
    from trackio.frontend_config import BUNDLED_FRONTEND_DIR

    from mtflow import get_config

    index_path = BUNDLED_FRONTEND_DIR / 'index.html'
    assets_path = BUNDLED_FRONTEND_DIR / 'assets'
    if not (index_path.is_file() and assets_path.is_dir()):
        return None
    frontend_dir = get_config().data_path / '.trackio_frontend'
    html = re.sub(
        r'<title>.*?</title>',
        f'<title>{DASHBOARD_TITLE}</title>',
        index_path.read_text(),
        count=1,
    )
    try:
        frontend_dir.mkdir(parents=True, exist_ok=True)
        # written only if changed: Trackio reloads open dashboards when a custom frontend's files change
        mtflow_index_path = frontend_dir / 'index.html'
        if not mtflow_index_path.is_file() or mtflow_index_path.read_text() != html:
            mtflow_index_path.write_text(html)
        assets_link = frontend_dir / 'assets'
        if not (assets_link.is_symlink() and assets_link.readlink() == assets_path):
            assets_link.unlink(missing_ok=True)
            assets_link.symlink_to(assets_path, target_is_directory=True)
    except OSError:  # e.g. symlinks not allowed on Windows without privileges
        return None
    return frontend_dir


def show_trackio(env: Environment, project: str, **show_kwargs: Any) -> Any:
    '''Launches Trackio's dashboard of the (env, project)'s runs, titled DASHBOARD_TITLE.

    See trackio.show() for show_kwargs; a frontend_dir given there (or by TRACKIO_FRONTEND_DIR) is used as is.
    '''
    project_path = _configure_trackio_dir(env, project)

    import trackio  # NOTE: Must remain after TRACKIO_DIR is configured.

    _assert_trackio_dir(env, project, project_path)
    if 'frontend_dir' not in show_kwargs and not os.getenv('TRACKIO_FRONTEND_DIR'):
        show_kwargs['frontend_dir'] = _create_trackio_frontend()
    return trackio.show(project=TRACKIO_PROJECT, **show_kwargs)
