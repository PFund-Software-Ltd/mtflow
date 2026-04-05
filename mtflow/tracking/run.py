from typing import Any

import re
import datetime
from pathlib import Path

from pydantic import BaseModel, Field

from pfeed.enums import DataLayer
from pfund.enums import Environment
from mtflow.enums import RunStatus


class MTFlowRun(BaseModel):
    start_time: datetime.datetime = Field(default_factory=lambda: datetime.datetime.now(tz=datetime.timezone.utc))
    end_time: datetime.datetime | None = None
    run_id: str | None = None
    env: Environment
    engine_name: str
    project_name: str
    description: str = Field(default='', description='description of the run')
    status: RunStatus = Field(default=RunStatus.RUNNING)
    components: list[ComponentSignature]
    metrics: dict[str, Any] = Field(default_factory=dict, description='metrics of the run')
    artifacts: list[str] = Field(default_factory=list, description='list of artifact paths relative to the {run_id}/ directory')
    
    def model_post_init(self, __context: Any) -> None:
        super().model_post_init(__context)
        self.run_id = self._generate_run_id()
    
    def _generate_run_id(self) -> str:
        data_layer = DataLayer.CURATED
        data_domain = f"{self.env}_DATA"
        project_path = Path(str(data_layer)) / data_domain / self.engine_name / self.project_name
        existing: list[int] = [
            int(m.group(1))
            for d in project_path.iterdir()
            if d.is_dir() and (m := re.match(r'run_(\d+)', d.name))
        ] if project_path.exists() else []
        next_num = max(existing, default=0) + 1
        return f"run_{next_num:03d}"

    def set_status(self, status: RunStatus):
        self.status = status
    
    def set_end_time(self, end_time: datetime.datetime):
        self.end_time = end_time
    
    def set_metrics(self, metrics: dict[str, Any]):
        self.metrics = metrics

    def add_artifacts(self, artifacts: str | list[str]):
        if isinstance(artifacts, str):
            artifacts = [artifacts]
        self.artifacts.extend(artifacts)
