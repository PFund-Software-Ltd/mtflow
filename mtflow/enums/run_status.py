from enum import StrEnum


class RunStatus(StrEnum):
    RUNNING = 'RUNNING'
    FAILED = 'FAILED'
    COMPLETED = 'COMPLETED'
    CANCELLED = 'CANCELLED'