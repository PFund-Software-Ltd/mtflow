from __future__ import annotations

import uuid
import datetime

from pydantic import BaseModel, Field
from pfund_blocks.enums.env import Environment

from mtflow.enums import RunStatus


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


class MTFlowRun(BaseModel):
    start_time: datetime.datetime = Field(default_factory=lambda: datetime.datetime.now(tz=datetime.timezone.utc))
    end_time: datetime.datetime | None = None
    env: Environment | None = Field(default=None)
    id: str = Field(
        default_factory=lambda: uuid.uuid4().hex,
        description='globally unique, opaque handle for this run',
    )
    project: str
    name: str | None = Field(default=None, description='name of the run, if not assigned, use derived number to create one, e.g. run_001')
    group: str | None = Field(default=None)
    description: str = Field(default='', description='description of the run')
    status: RunStatus = Field(default=RunStatus.PENDING)
    step: int | None = Field(
        default=None,
        description='latest metric step logged for this run; None means no metrics have been logged',
    )

    def set_env(self, env: Environment | str) -> None:
        if self.env is not None:
            raise RuntimeError(f'env is already set to {self.env}')
        self.env = Environment[env.upper()]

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

    def set_status(self, status: RunStatus | str):
        self.status = RunStatus[status.upper()]

    def set_end_time(self, end_time: datetime.datetime):
        self.end_time = end_time

    def increment_step(self, step: int | None = None) -> int:
        if step is None:
            step = 0 if self.step is None else self.step + 1
        if self.step is None or step > self.step:
            self.step = step
        return step
