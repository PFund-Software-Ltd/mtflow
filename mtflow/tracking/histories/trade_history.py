from __future__ import annotations

from typing import TYPE_CHECKING, TypeAlias
if TYPE_CHECKING:
    from pfund._backtest.typing import BacktestDataFrame
    from pfund.engines.backtest_engine import BacktesteeName
    BacktestResults: TypeAlias = dict[BacktesteeName, list[BacktestDataFrame]]

from pfund.enums import Environment
from mtflow.tracking.histories.base_history import BaseHistory


# TODO: sth similar to BacktestHistory but for sandbox/live trading? sth more than trade_history in traditional sense
class TradeHistory(BaseHistory):
    def __init__(self, env: Environment | str):
        super().__init__(env=env)