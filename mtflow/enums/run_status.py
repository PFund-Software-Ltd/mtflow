from enum import StrEnum


class RunStatus(StrEnum):
    PENDING = 'PENDING'
    RUNNING = 'RUNNING'
    FAILED = 'FAILED'
    COMPLETED = 'COMPLETED'
    CANCELLED = 'CANCELLED'
