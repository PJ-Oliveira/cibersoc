from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from .refusals import ConsensusError, refuse_command


class UnitKind(StrEnum):
    COMMUNE = "COMMUNE"
    PRODUCTIVE_ASSOCIATION = "PRODUCTIVE_ASSOCIATION"


@dataclass(frozen=True)
class AutonomousUnit:
    unit_id: str
    name: str
    kind: UnitKind
    member_ids: tuple[str, ...]


@dataclass
class FreeFederation:
    federation_id: str
    name: str
    adherent_ids: set[str] = field(default_factory=set)


class FederationNetwork:
    def __init__(self) -> None:
        self._units: dict[str, AutonomousUnit] = {}
        self._federations: dict[str, FreeFederation] = {}

    @property
    def units(self) -> tuple[AutonomousUnit, ...]:
        return tuple(self._units[key] for key in sorted(self._units))

    @property
    def federations(self) -> tuple[FreeFederation, ...]:
        return tuple(self._federations[key] for key in sorted(self._federations))

    def register_unit(self, unit: AutonomousUnit) -> None:
        if unit.unit_id in self._units or unit.unit_id in self._federations:
            raise ConsensusError(f"Identifier '{unit.unit_id}' is already registered.")
        if not unit.member_ids:
            raise ConsensusError(f"Base unit '{unit.unit_id}' requires at least one member.")
        if len(set(unit.member_ids)) != len(unit.member_ids):
            raise ConsensusError(f"Base unit '{unit.unit_id}' lists a member twice.")
        self._units[unit.unit_id] = unit

    def register_federation(self, federation_id: str, name: str) -> FreeFederation:
        if federation_id in self._units or federation_id in self._federations:
            raise ConsensusError(f"Identifier '{federation_id}' is already registered.")
        federation = FreeFederation(federation_id=federation_id, name=name)
        self._federations[federation_id] = federation
        return federation

    def unit(self, unit_id: str) -> AutonomousUnit:
        if unit_id not in self._units:
            raise ConsensusError(f"Unknown base unit '{unit_id}'.")
        return self._units[unit_id]

    def federation(self, federation_id: str) -> FreeFederation:
        if federation_id not in self._federations:
            raise ConsensusError(f"Unknown federation '{federation_id}'.")
        return self._federations[federation_id]

    def adhere(self, adherent_id: str, federation_id: str) -> None:
        federation = self.federation(federation_id)
        if adherent_id not in self._units and adherent_id not in self._federations:
            raise ConsensusError(f"Unknown adherent '{adherent_id}'.")
        if adherent_id == federation_id:
            raise ConsensusError("A federation cannot adhere to itself.")
        if self._reaches(federation_id, adherent_id):
            raise ConsensusError(
                f"Adhesion of '{adherent_id}' to '{federation_id}' would close a loop of federation."
            )
        federation.adherent_ids.add(adherent_id)

    def withdraw(self, adherent_id: str, federation_id: str) -> None:
        self.federation(federation_id).adherent_ids.discard(adherent_id)

    def command(self, federation_id: str, unit_id: str, directive: str) -> None:
        self.federation(federation_id)
        refuse_command(federation_id, f"'{directive}' upon '{unit_id}'")

    def adherents_of(self, federation_id: str) -> tuple[str, ...]:
        return tuple(sorted(self.federation(federation_id).adherent_ids))

    def federations_of(self, adherent_id: str) -> tuple[str, ...]:
        return tuple(
            sorted(
                federation.federation_id
                for federation in self._federations.values()
                if adherent_id in federation.adherent_ids
            )
        )

    def _reaches(self, source_id: str, target_id: str) -> bool:
        pending = [source_id]
        visited: set[str] = set()
        while pending:
            current = pending.pop()
            if current == target_id:
                return True
            if current in visited or current not in self._federations:
                continue
            visited.add(current)
            pending.extend(self._federations[current].adherent_ids)
        return False
