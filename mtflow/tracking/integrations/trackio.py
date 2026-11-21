from __future__ import annotations
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from trackio.run import Run as TrackioRun
    from mtflow.tracking.run import MTFlowRun

import os
from contextvars import Context


def _configure_trackio_dir(run: MTFlowRun) -> None:
    from mtflow import get_config

    # FIXME: use create_run_path()? now inside PFundBaseDataModel

    # placeholders only, won't be used
    project_name = ''
    run_name = ''
    assert run.env is not None
    run_path = (
        get_config().data_path /
        "runs" /
        f"env={run.env}" /
        project_name.lower() /
        run_name.lower()
    )
    trackio_dir = run_path.parent.parent
    os.environ.setdefault("TRACKIO_DIR", str(trackio_dir))


def init_trackio_run(run: MTFlowRun, **trackio_kwargs: Any) -> TrackioRun:
    _configure_trackio_dir(run)

    import trackio  # NOTE: Must remain after TRACKIO_DIR is configured.

    trackio_kwargs.pop('project', None)
    trackio_kwargs.pop('name', None)
    trackio_kwargs.pop('group', None)
    server_url = (
        trackio_kwargs.pop('server_url', None)
        or os.getenv('TRACKIO_SERVER_URL', '')
        or None
    )
    # Isolate Trackio's current_run ContextVar so initializing this run does
    # not finish another active Trackio run; we retain the returned run handle.
    # NOTE: Do not use Trackio's fluent trackio.xxx APIs; operate on the
    # stored Trackio run handle so the intended run is always explicit.
    return Context().run(
        trackio.init,
        project=run.project,
        name=run.name,
        group=run.group,
        server_url=server_url,
        **trackio_kwargs,
    )
