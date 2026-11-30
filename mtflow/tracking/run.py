from __future__ import annotations

import uuid

from pfund_blocks.enums.env import Environment
from pfund_kit.utils.temporal import get_utc_now
from pydantic import AwareDatetime, BaseModel, Field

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


class MTFlowRun(BaseModel):
    start_time: AwareDatetime = Field(default_factory=get_utc_now)
    end_time: AwareDatetime | None = None
    env: Environment
    id: str = Field(
        default_factory=lambda: uuid.uuid4().hex,
        description='globally unique, opaque handle for this run',
    )
    project: str
    name: str = Field(description='name of the run, e.g. run_001')
    group: str | None = Field(default=None)
    description: str = Field(default='', description='description of the run')
    status: RunStatus = Field(default=RunStatus.RUNNING)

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
        if self.status.is_finished():
            raise ValueError(f"{self} is already finished")
        status = RunStatus(status.upper())
        if status not in EndStatus:
            raise ValueError(
                f"{status} is not an end status, use one of {[str(s) for s in EndStatus]}"
            )
        self.status = RunStatus(status.upper())
        self.end_time = get_utc_now()

    def __str__(self) -> str:
        return f"Run '{self.name}' (project={self.project}, env={self.env}, status={self.status})"
