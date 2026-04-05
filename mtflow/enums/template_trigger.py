from enum import StrEnum


class TemplateTrigger(StrEnum):
    before = 'before'
    during = 'during'
    after = 'after'