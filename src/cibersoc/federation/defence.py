from __future__ import annotations

from dataclasses import dataclass, field

from .assembly import Resolution, ResolutionState, Scope
from .refusals import ConsensusError


@dataclass(frozen=True)
class DefenceCommitment:
    commitment_id: str
    helper_unit_id: str
    destination_unit_id: str
    scope: Scope
    defender_ids: tuple[str, ...]
    basis_resolution_hash: str


@dataclass
class CommunalDefence:
    _volunteers_by_unit: dict[str, set[str]] = field(default_factory=dict)
    _commitments: list[DefenceCommitment] = field(default_factory=list)

    @property
    def commitments(self) -> tuple[DefenceCommitment, ...]:
        return tuple(self._commitments)

    def enrol(self, unit_id: str, citizen_id: str) -> None:
        self._volunteers_by_unit.setdefault(unit_id, set()).add(citizen_id)

    def withdraw(self, unit_id: str, citizen_id: str) -> None:
        self._volunteers_by_unit.get(unit_id, set()).discard(citizen_id)

    def volunteers_of(self, unit_id: str) -> tuple[str, ...]:
        return tuple(sorted(self._volunteers_by_unit.get(unit_id, set())))

    def commit(
        self,
        helper_unit_id: str,
        destination_unit_id: str,
        resolution: Resolution,
    ) -> DefenceCommitment:
        if resolution.scope not in (Scope.DEFENCE, Scope.MUTUAL_AID):
            raise ConsensusError("Only defence or mutual-aid resolutions can commit defenders.")
        if resolution.state is ResolutionState.RETURNED_FOR_AMENDMENT:
            raise ConsensusError("A resolution returned for amendment commits no one.")
        if resolution.scope is Scope.DEFENCE and helper_unit_id != destination_unit_id:
            raise ConsensusError("Communal defence protects the unit that deliberated it.")
        if resolution.scope is Scope.MUTUAL_AID and helper_unit_id == destination_unit_id:
            raise ConsensusError("Mutual aid is offered from one unit to another.")
        volunteers = set(self._volunteers_by_unit.get(helper_unit_id, set()))
        defenders = tuple(sorted(volunteers & set(resolution.bound_member_ids)))
        if not defenders:
            raise ConsensusError(
                f"No volunteer of '{helper_unit_id}' consented to the commitment; nobody is compelled."
            )
        commitment = DefenceCommitment(
            commitment_id=f"DEF-{resolution.resolution_hash[:12]}",
            helper_unit_id=helper_unit_id,
            destination_unit_id=destination_unit_id,
            scope=resolution.scope,
            defender_ids=defenders,
            basis_resolution_hash=resolution.resolution_hash,
        )
        self._commitments.append(commitment)
        return commitment
