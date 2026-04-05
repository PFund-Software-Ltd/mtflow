from enum import StrEnum


class ComponentStage(StrEnum):
    STAGED = 'STAGED'
    DEPLOYED = 'DEPLOYED'
    RETIRED = 'RETIRED'