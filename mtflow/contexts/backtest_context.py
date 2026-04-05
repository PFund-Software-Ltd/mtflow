from __future__ import annotations
from typing import TYPE_CHECKING, TypeAlias
if TYPE_CHECKING:
    from pfund.engines.backtest_engine import BacktestEngine, BacktesteeName
    from pfund._backtest.typing import BacktestDataFrame
    BacktestResults: TypeAlias = dict[BacktesteeName, list[BacktestDataFrame]]

from mtflow.contexts.base_context import BaseContext
    

class BacktestContext(BaseContext):
    def __init__(
        self, 
        engine: BacktestEngine, 
        project: str='experiment', 
        description: str='', 
        templates: list[str] | None = None, 
    ):
        super().__init__(engine=engine, project=project, description=description, templates=templates)
    
    def stop(self):
        super().stop()
        # run analysis templates after backtesting
        self._run_templates()
        