from __future__ import annotations

from pfund.enums import Environment
from mtflow.tracking.histories.base_history import BaseHistory


# TEMP
'''
- metadata 
    metadata.parquet looks sth like this:
    # templates (list[dict]): e.g. {'name': 'pfund_official/backtest_template', 'version': '0.0.1'}
    run_id	strategy_version	mtflow_version	artifact_path	sharpe	max_dd	templates	created_at
    run_001	0.1.0	3	artifacts/run_001/	1.2	-0.08	{"window": 20}	...
    run_002	0.1.0	3	artifacts/run_002/	1.5	-0.06	{"window": 50}	...
    - component signature (includes __version__)
CURATED/
    BACKTEST_DATA/
        {engine_name}/
            {experiment_name}/
                metadata.parquet
                run_001/
                    results/  (by chunks?)
                        result.parquet
                    strategies/
                        strategy.py
                    models/
                        ...
    LIVE_DATA/
        {engine_name}/
            {deployment_name}/
                metadata.parquet (includes paths to registered components)
                run_001/
                    ...similar to those in backtest, but no need to store components .py scripts.
'''
class BacktestHistory(BaseHistory):
    def __init__(self):
        super().__init__(env=Environment.BACKTEST)
    
    def load(self, backtest_name: str) -> dict[str, Any]:
        return self._feed.retrieve(...)
    
    def delete(self, backtest_name: str):
        pass
    
    def list(self) -> list[str]:
        pass
    
    def clear(self):
        pass