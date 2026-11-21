from enum import StrEnum


class ComponentStage(StrEnum):
    SEEDED = 'SEEDED'  # seeded for experiments
    SELECTED = 'SELECTED'  # selected after experiments, before refinement (optional, e.g. hyperparameter tuning)
    STAGED = 'STAGED'  # staged for SANDBOX/PAPER environment
    SHIPPED = 'SHIPPED'  # shipped to LIVE environment
    SUPERSEDED = 'SUPERSEDED'  # superseded by new version
    SEALED = 'SEALED'  # sealed, retired due to e.g. alpha decay, etc.
