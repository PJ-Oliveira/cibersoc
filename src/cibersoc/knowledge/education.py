from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

OPEN_MODULES: tuple[str, ...] = (
    "LOGIC",
    "COMPUTING",
    "LANGUAGES",
    "MATHEMATICS",
    "GEOGRAPHY",
)


@dataclass(frozen=True)
class LearningRecord:
    citizen_id: str
    module: str
    recorded_on: date


@dataclass
class OpenLearningRegister:
    _records: list[LearningRecord] = field(default_factory=list)

    @property
    def records(self) -> tuple[LearningRecord, ...]:
        return tuple(self._records)

    def record(self, citizen_id: str, module: str, recorded_on: date) -> LearningRecord:
        if module not in OPEN_MODULES:
            raise ValueError(f"Unknown learning module '{module}'.")
        if not citizen_id.strip():
            raise ValueError("Learner identifier cannot be empty.")
        entry = LearningRecord(citizen_id=citizen_id, module=module, recorded_on=recorded_on)
        self._records.append(entry)
        return entry
