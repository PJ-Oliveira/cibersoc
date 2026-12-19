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

    def modules_of(self, citizen_id: str) -> tuple[str, ...]:
        return tuple(sorted({entry.module for entry in self._records if entry.citizen_id == citizen_id}))

    def learners_of(self, module: str) -> tuple[str, ...]:
        return tuple(sorted({entry.citizen_id for entry in self._records if entry.module == module}))
