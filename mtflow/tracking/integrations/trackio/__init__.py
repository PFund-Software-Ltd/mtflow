from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    from pathlib import Path

    from pfund_blocks.enums.env import Environment
    from trackio.run import Run as TrackioRun

    from mtflow.tracking.run import MTFlowRun
    from mtflow.typing import ArtifactName, ArtifactVersion

import os
from contextvars import Context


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
        project=run.project,
        name=run.name,
        group=run.group,
        **trackio_kwargs,
    )


def has_trackio_run(run: MTFlowRun) -> bool:
    '''Returns True if the run's paired Trackio run is recorded in its (env, project)'s <project>.db.'''
    project_path = _configure_trackio_dir(run.env, run.project)

    # NOTE: Must remain after TRACKIO_DIR is configured.
    from trackio.sqlite_storage import SQLiteStorage

    _assert_trackio_dir(run.env, run.project, project_path)
    # a Trackio run is named after its mtflow run, see init_trackio_run()
    return run.name in SQLiteStorage.get_runs(run.project)


def show_trackio(env: Environment, project: str, **show_kwargs: Any) -> Any:
    '''Launches Trackio's dashboard of the (env, project)'s runs, see trackio.show() for show_kwargs.'''
    project_path = _configure_trackio_dir(env, project)

    import trackio  # NOTE: Must remain after TRACKIO_DIR is configured.

    _assert_trackio_dir(env, project, project_path)
    return trackio.show(project=project, **show_kwargs)


def log_trackio_artifact(
    run: TrackioRun,
    *,
    name: ArtifactName,
    type: str,
    path: Path,
    description: str = '',
    metadata: dict[str, Any] | None = None,
    digest: str | None = None,
) -> ArtifactVersion:
    '''Logs the file or dir at `path` to the run as a reference and returns its version, e.g. "v2".

    A reference records the files' paths, not their bytes: the files stay where they are.
    With a digest, every file is fingerprinted with it instead of being hashed by Trackio,
    see DigestFileHandler.
    '''
    import trackio

    artifact = trackio.Artifact(
        name=name,
        type=type,
        description=description or None,
        metadata=metadata,
    )
    uri = path.resolve().as_uri()
    if digest is None:
        artifact.add_reference(uri)
    else:
        # NOTE: imports trackio, which is already imported with the Trackio run
        from mtflow.tracking.integrations.trackio.references import DIGEST_FILE_HANDLER

        with DIGEST_FILE_HANDLER.digest(path, digest):
            artifact.add_reference(uri)
    logged = run.log_artifact(artifact)
    return cast('ArtifactVersion', logged.version)


def use_trackio_artifact(run: TrackioRun, spec: str) -> None:
    '''Records the run as a user of the artifact `spec`, e.g. "models.lgbm.model:v2".

    Only the record is wanted, the artifact handle Trackio returns is dropped.
    '''
    run.use_artifact(spec)
