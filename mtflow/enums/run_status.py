from __future__ import annotations

from enum import StrEnum


class EndStatus(StrEnum):
    FAILED = 'FAILED'
    COMPLETED = 'COMPLETED'
    CANCELLED = 'CANCELLED'


class RunStatus(StrEnum):
    RUNNING = 'RUNNING'
    FAILED = EndStatus.FAILED
    COMPLETED = EndStatus.COMPLETED
    CANCELLED = EndStatus.CANCELLED

    def is_running(self) -> bool:
        return self == RunStatus.RUNNING

    def is_finished(self) -> bool:
        return self in EndStatus
