from __future__ import annotations
from typing import TYPE_CHECKING, Any
if TYPE_CHECKING:
    from pfund.engines.base_engine import BaseEngine

import logging
import datetime

from pfund.enums import Environment
from pfund_kit.style import cprint, TextStyle
from mtflow.enums import RunStatus
from mtflow.tracking.run import MTFlowRun


class BaseContext:
    def __init__(
        self, 
        engine: BaseEngine, 
        project: str, 
        description: str,
        templates: list[str] | None, 
    ):
        import pfeed as pe
        self._logger = logging.getLogger('mtflow')
        self._engine = engine
        self._project = project
        self._description = description
        self._templates = templates
        self._run: MTFlowRun | None = None
        self._pfund = pe.PFund()
        # TODO: add engine feed
        # self._engine_feed = self._pfund.engine_feed
        self._component_feed = self._pfund.component_feed
    
    @property
    def env(self) -> Environment:
        return self._engine.env
    
    @property
    def run(self) -> MTFlowRun:
        assert self._run is not None
        return self._run
    
    def _create_run(self) -> MTFlowRun:
        return MTFlowRun(
            env=self.env,
            engine_name=self._engine.name,
            project_name=self._project,
            description=self._description,
            # TODO: add component signatures
            # components=self._engine.components
        )

    def start(self):
        self._run = self._create_run()
        # TODO: log components, e.g. strategies/strategy.py, models/model.pkl, etc.
        self.log_artifacts(...)
    
    def is_running(self) -> bool:
        return self.run.status == RunStatus.RUNNING

    def log_artifacts(self, file_paths: str | list[str], artifact_path: str=''):
        if isinstance(file_paths, str):
            file_paths = [file_paths]
        if artifact_path:
            file_paths = [f'{artifact_path}/{fp}' for fp in file_paths]
        self.run.add_artifacts(file_paths)

    def log_metrics(self, metrics: dict[str, Any]):
        self.run.set_metrics(metrics)
    
    def _log_results(self):
        if not self._engine.results:
            self._logger.warning(f'{self.env} {self._engine.name} has no results to log')
            return
        # TODO: write result(s).parquet, metadata.parquet
        self._component_feed.load(...)
        self.log_artifacts(...)

    def stop(self):
        if not self.is_running():
            return
        self._log_results()
        self.run.set_end_time(datetime.datetime.now(tz=datetime.timezone.utc))
        assert self.run.end_time is not None
        elapsed_time = (self.run.end_time - self.run.start_time).total_seconds()
        cprint(
            f'{self.env} {self._engine.name} {self._project} completed in: {elapsed_time:.3f}(s)',
            style=TextStyle.BOLD
        )
        self.run.set_status(RunStatus.COMPLETED)

    # TODO
    def _run_templates(self):
        pass

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, exc_type: type[BaseException] | None, exc_val: BaseException | None, exc_tb: object | None) -> bool | None:
        if exc_type is KeyboardInterrupt:
            self.run.set_status(RunStatus.CANCELLED)
        elif exc_type is not None:
            self.run.set_status(RunStatus.FAILED)
        else:
            self.stop()  # sets COMPLETED
        return False
