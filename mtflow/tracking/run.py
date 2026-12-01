from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar, Self

if TYPE_CHECKING:
    from types import TracebackType

    from mtflow.client import MTFlowClient

import uuid

from pfeed.base.sql_data_model import SqlDataModel
from pfeed.io.sql_io import Index
from pfund_blocks.enums.env import Environment
from pfund_kit.utils.temporal import get_utc_now
from pydantic import AwareDatetime, Field, PrivateAttr

from mtflow.enums import EndStatus, RunStatus

ADJECTIVES = [
    "buoyant", "vigilant", "covered", "leveraged", "liquid", "volatile", "golden", "compounding",
    "long", "short", "hawkish", "dovish", "systematic", "convex", "tactical", "quant",
    "momentum", "contrarian", "arbitraged", "diversified", "calculated", "frothy", "climbing", "surging",
    "soaring", "steady", "resilient", "prudent", "shrewd", "nimble", "bold", "disciplined",
    "thriving", "roaring", "ascending", "accretive", "lucrative", "robust", "agile", "decisive",
    "opportunistic", "defensive", "aggressive", "cautious", "optimistic", "savvy", "astute", "scalable",
    "parabolic", "exponential", "overbought", "oversold", "choppy", "notional", "fungible", "secured",
    "discounted", "zealous", "dynamic", "relentless", "tenacious", "methodical", "frugal", "thrifty",
]

NOUNS = [
    "bull", "bear", "ticker", "candle", "pip", "margin", "ledger", "vault",
    "futures", "spread", "hedge", "yield", "rally", "breakout", "trader", "edge",
    "portfolio", "position", "signal", "alpha", "basis", "carry", "strike", "lot",
    "stack", "book", "desk", "floor", "wick", "trend", "moon", "whale",
    "option", "swap", "bond", "equity", "dividend", "coupon", "pivot", "gap",
    "order", "quote", "bid", "ask", "exchange", "broker", "fund", "asset",
    "holding", "chart", "channel", "dip", "crash", "boom", "bubble", "tranche",
    "maker", "slippage", "drawdown", "payout", "profit", "swing", "scalp", "treasury",
]


class MTFlowRun(SqlDataModel):
    '''A run, also its row in the runs table: every field is a column, in this order.

    State that isn't a column (e.g. a live handle) must be a PrivateAttr.
    '''

    table_name: ClassVar[str] = 'runs'
    primary_key: ClassVar[tuple[str, ...]] = ('id',)
    indexes: ClassVar[tuple[Index, ...]] = (
        # a run's name is unique within its (env, project), e.g. run_001
        Index('runs_env_project_name', ('env', 'project', 'name'), unique=True),
    )

    id: str = Field(
        default_factory=lambda: uuid.uuid4().hex,
        description='globally unique, opaque handle for this run',
    )
    env: Environment
    project: str
    name: str = Field(description='name of the run, e.g. run_001')
    group: str | None = Field(default=None)
    description: str = Field(default='', description='description of the run')
    status: RunStatus = Field(default=RunStatus.RUNNING)
    start_time: AwareDatetime = Field(default_factory=get_utc_now)
    end_time: AwareDatetime | None = None
    analytics: dict[str, float] = Field(
        default_factory=dict,
        description='results of the run, e.g. {"sharpe": 1.2}, logged with log(analytics=...), recorded when the run ends',
    )

    # the client that started the run and ends it, set by MTFlowClient.start_run(); None for a run only in memory
    _client: MTFlowClient | None = PrivateAttr(default=None)

    @staticmethod
    def _generate_display_name(run_num: int) -> str:
        """Map a run's number to a readable name like "buoyant-bull-0".

        The (adjective, noun) pair walks the full ``len(ADJECTIVES) * len(NOUNS)``
        grid before repeating; the trailing index keeps every name unique even past
        that point. Uniqueness is the caller's responsibility: pass a per-experiment
        monotonic index (e.g. the count of existing runs) and names never collide.

        Returns:
            A name of the form "<adjective>-<noun>-<index>".
        """
        if run_num < 0:
            raise ValueError(f"run_num must be non-negative, got {run_num}")
        adjective = ADJECTIVES[run_num % len(ADJECTIVES)]
        noun = NOUNS[(run_num // len(ADJECTIVES)) % len(NOUNS)]
        return f"{adjective}-{noun}-{run_num}"

    def end(self, status: RunStatus | str = RunStatus.COMPLETED) -> None:
        '''Ends the run through its client, which records it and finishes its Trackio run.'''
        if self._client is None:
            raise RuntimeError(f'{self} has no client to end it, start it with MTFlowClient.start_run()')
        self._client.end_run(run_id=self.id, status=status)

    def _end(self, status: RunStatus | str) -> None:
        '''Marks the run ended, in memory only, the tracking store records it.'''
        if self.status.is_finished():
            raise ValueError(f"{self} is already finished")
        status = RunStatus(status.upper())
        if status not in EndStatus:
            raise ValueError(
                f"{status} is not an end status, use one of {[str(s) for s in EndStatus]}"
            )
        self.status = RunStatus(status.upper())
        self.end_time = get_utc_now()

    def log(
        self,
        metrics: dict[str, Any] | None = None,
        step: int | None = None,
        *,
        analytics: dict[str, float] | None = None,
    ) -> None:
        '''Logs to this run through its client, see BaseTrackingStore.log().'''
        if self._client is None:
            raise RuntimeError(f'{self} has no client to log to, start it with MTFlowClient.start_run()')
        self._client.tracking.log(run_id=self.id, metrics=metrics, step=step, analytics=analytics)

    def __enter__(self) -> Self:
        if self._client is None:
            raise RuntimeError(f'{self} has no client to end it, start it with MTFlowClient.start_run()')
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> bool:
        '''Ends the run through its client, unless it was already ended in the block.'''
        if self._client is None or self.status.is_finished():
            return False
        if exc_type is KeyboardInterrupt:
            status = RunStatus.CANCELLED
        elif exc_type is not None:
            status = RunStatus.FAILED
        else:
            status = RunStatus.COMPLETED
        self.end(status)
        return False

    def __str__(self) -> str:
        return f"Run '{self.name}' (project={self.project}, env={self.env}, status={self.status})"
