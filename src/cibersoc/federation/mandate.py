from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from ..lottery import (
    CommitRevealEntropyBeacon,
    Citizen,
    LotteryAuditProof,
    RotationRegister,
    draw_by_lot,
)
from .assembly import Resolution, ResolutionState, Scope
from .refusals import ConsensusError


class MandateStatus(StrEnum):
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    REVOKED = "REVOKED"


@dataclass(frozen=True)
class DelegateMandate:
    mandate_id: str
    delegate_id: str
    assembly_id: str
    scope: Scope
    instructions: tuple[str, ...]
    start_cycle: int
    end_cycle: int
    status: MandateStatus
    basis_resolution_hash: str


@dataclass(frozen=True)
class MandateIssue:
    mandates: tuple[DelegateMandate, ...]
    proof: LotteryAuditProof


@dataclass
class DelegationBook:
    rotation: RotationRegister
    max_term_cycles: int = 1
    _mandates: dict[str, DelegateMandate] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.max_term_cycles < 1:
            raise ValueError("A delegate mandate must last at least one cycle.")

    @property
    def mandates(self) -> tuple[DelegateMandate, ...]:
        return tuple(self._mandates[key] for key in sorted(self._mandates))

    def mandates_of(self, assembly_id: str) -> tuple[DelegateMandate, ...]:
        return tuple(mandate for mandate in self.mandates if mandate.assembly_id == assembly_id)

    def issue_from_resolution(
        self,
        resolution: Resolution,
        volunteers: list[Citizen],
        seats: int,
        beacon: CommitRevealEntropyBeacon,
        cycle: int,
        term_cycles: int = 1,
    ) -> MandateIssue:
        if resolution.state is not ResolutionState.ADOPTED:
            raise ConsensusError(
                "Delegates may only be drawn under instructions adopted by full consensus, "
                "without exemptions."
            )
        if resolution.scope is not Scope.MANDATE:
            raise ConsensusError("The resolution is not a mandate instrument.")
        if not 1 <= term_cycles <= self.max_term_cycles:
            raise ConsensusError(
                f"Mandate term must be between 1 and {self.max_term_cycles} cycles (got {term_cycles})."
            )
        eligible = self.rotation.drawable_pool(volunteers, cycle)
        drawn, proof = draw_by_lot(
            f"MANDATE|{resolution.assembly_id}|{resolution.proposal_id}",
            cycle,
            eligible,
            seats,
            beacon,
        )
        instructions = tuple(line.strip() for line in resolution.text.splitlines() if line.strip())
        issued: list[DelegateMandate] = []
        for citizen in drawn:
            mandate_id = f"{resolution.resolution_hash[:12]}-{citizen.citizen_id}"
            mandate = DelegateMandate(
                mandate_id=mandate_id,
                delegate_id=citizen.citizen_id,
                assembly_id=resolution.assembly_id,
                scope=resolution.scope,
                instructions=instructions,
                start_cycle=cycle,
                end_cycle=cycle + term_cycles - 1,
                status=MandateStatus.ACTIVE,
                basis_resolution_hash=resolution.resolution_hash,
            )
            self._mandates[mandate_id] = mandate
            issued.append(mandate)
        self.rotation.begin_service([mandate.delegate_id for mandate in issued])
        return MandateIssue(mandates=tuple(issued), proof=proof)

    def recall(self, mandate_id: str, requesting_assembly_id: str, cycle: int) -> DelegateMandate:
        mandate = self._require_active(mandate_id)
        if requesting_assembly_id != mandate.assembly_id:
            raise ConsensusError(
                f"Only the assembly '{mandate.assembly_id}' that sent this delegate can recall the mandate."
            )
        revoked = _replace_status(mandate, MandateStatus.REVOKED)
        self._mandates[mandate_id] = revoked
        self.rotation.end_service([mandate.delegate_id], cycle)
        return revoked

    def complete_due(self, cycle: int) -> tuple[DelegateMandate, ...]:
        finished: list[DelegateMandate] = []
        for mandate_id in sorted(self._mandates):
            mandate = self._mandates[mandate_id]
            if mandate.status is MandateStatus.ACTIVE and mandate.end_cycle < cycle:
                completed = _replace_status(mandate, MandateStatus.COMPLETED)
                self._mandates[mandate_id] = completed
                self.rotation.end_service([mandate.delegate_id], mandate.end_cycle)
                finished.append(completed)
        return tuple(finished)

    def _require_active(self, mandate_id: str) -> DelegateMandate:
        if mandate_id not in self._mandates:
            raise ConsensusError(f"Unknown mandate '{mandate_id}'.")
        mandate = self._mandates[mandate_id]
        if mandate.status is not MandateStatus.ACTIVE:
            raise ConsensusError(f"Mandate '{mandate_id}' is no longer active ({mandate.status}).")
        return mandate


def _replace_status(mandate: DelegateMandate, status: MandateStatus) -> DelegateMandate:
    return DelegateMandate(
        mandate_id=mandate.mandate_id,
        delegate_id=mandate.delegate_id,
        assembly_id=mandate.assembly_id,
        scope=mandate.scope,
        instructions=mandate.instructions,
        start_cycle=mandate.start_cycle,
        end_cycle=mandate.end_cycle,
        status=status,
        basis_resolution_hash=mandate.basis_resolution_hash,
    )
