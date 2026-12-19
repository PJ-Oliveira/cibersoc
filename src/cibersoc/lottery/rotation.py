from __future__ import annotations

from typing import Sequence

from .draw import Citizen


class RotationRegister:
    def __init__(self, cooldown_cycles: int = 1) -> None:
        if cooldown_cycles < 1:
            raise ValueError(
                "Rotation cooldown must span at least one cycle so that no citizen holds a mandate on consecutive draws."
            )
        self.cooldown_cycles = cooldown_cycles
        self._locked_until_cycle: dict[str, int] = {}
        self._serving_ids: set[str] = set()

    @property
    def serving_ids(self) -> frozenset[str]:
        return frozenset(self._serving_ids)

    @property
    def cooldown_registry(self) -> dict[str, int]:
        return dict(self._locked_until_cycle)

    def begin_service(self, citizen_ids: Sequence[str]) -> None:
        self._serving_ids.update(citizen_ids)

    def end_service(self, citizen_ids: Sequence[str], completed_cycle: int) -> None:
        for citizen_id in citizen_ids:
            self._serving_ids.discard(citizen_id)
            locked_until = completed_cycle + self.cooldown_cycles
            prior_lock = self._locked_until_cycle.get(citizen_id, -1)
            self._locked_until_cycle[citizen_id] = max(prior_lock, locked_until)

    def is_drawable(self, citizen_id: str, cycle: int) -> bool:
        if citizen_id in self._serving_ids:
            return False
        locked_until = self._locked_until_cycle.get(citizen_id)
        return locked_until is None or cycle > locked_until

    def drawable_pool(self, citizens: Sequence[Citizen], cycle: int) -> list[Citizen]:
        return [citizen for citizen in citizens if self.is_drawable(citizen.citizen_id, cycle)]
