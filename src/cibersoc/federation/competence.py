from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import StrEnum

from .assembly import Resolution, ResolutionState, Scope
from .refusals import AuthorityRefusedError, ConsensusError


class CompetenceStatus(StrEnum):
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    RECALLED = "RECALLED"


@dataclass(frozen=True)
class CompetenceMandate:
    mandate_id: str
    expert_id: str
    assembly_id: str
    field_of_competence: str
    task_id: str
    participant_ids: tuple[str, ...]
    start_cycle: int
    end_cycle: int
    status: CompetenceStatus
    basis_resolution_hash: str
    critiques: tuple[str, ...] = ()


@dataclass(frozen=True)
class TechnicalDirective:
    mandate_id: str
    expert_id: str
    task_id: str
    directive: str
    addressed_to: tuple[str, ...]


@dataclass
class CompetenceBook:
    max_term_cycles: int = 1
    _mandates: dict[str, CompetenceMandate] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.max_term_cycles < 1:
            raise ValueError("A competence mandate must last at least one cycle.")

    @property
    def mandates(self) -> tuple[CompetenceMandate, ...]:
        return tuple(self._mandates[key] for key in sorted(self._mandates))

    def entrust(
        self,
        resolution: Resolution,
        expert_id: str,
        field_of_competence: str,
        task_id: str,
        participant_ids: tuple[str, ...],
        cycle: int,
        term_cycles: int = 1,
    ) -> CompetenceMandate:
        if resolution.state is not ResolutionState.ADOPTED:
            raise ConsensusError(
                "Competence is entrusted only under a resolution adopted by full consensus, without exemptions."
            )
        if resolution.scope is not Scope.COMPETENCE:
            raise ConsensusError("The resolution is not a competence instrument.")
        if expert_id not in dict(resolution.stances):
            raise ConsensusError(f"Expert '{expert_id}' is not a member of the entrusting assembly.")
        if not 1 <= term_cycles <= self.max_term_cycles:
            raise ConsensusError(
                f"Competence term must be between 1 and {self.max_term_cycles} cycles (got {term_cycles})."
            )
        if not participant_ids:
            raise ConsensusError("A competence mandate must name the participants of its task.")
        for existing in self._mandates.values():
            if existing.task_id == task_id and existing.status is CompetenceStatus.ACTIVE:
                raise ConsensusError(f"Task '{task_id}' already has an active technical direction.")
        mandate = CompetenceMandate(
            mandate_id=f"{resolution.resolution_hash[:12]}-{task_id}",
            expert_id=expert_id,
            assembly_id=resolution.assembly_id,
            field_of_competence=field_of_competence,
            task_id=task_id,
            participant_ids=tuple(participant_ids),
            start_cycle=cycle,
            end_cycle=cycle + term_cycles - 1,
            status=CompetenceStatus.ACTIVE,
            basis_resolution_hash=resolution.resolution_hash,
        )
        self._mandates[mandate.mandate_id] = mandate
        return mandate

    def direct(self, mandate_id: str, directive: str, addressed_to: tuple[str, ...]) -> TechnicalDirective:
        mandate = self._require_active(mandate_id)
        outside = tuple(member for member in addressed_to if member not in mandate.participant_ids)
        if outside:
            raise AuthorityRefusedError(
                "refusal.competence_overreach",
                {"expert": mandate.expert_id, "task": mandate.task_id, "outside": ", ".join(outside)},
            )
        return TechnicalDirective(
            mandate_id=mandate.mandate_id,
            expert_id=mandate.expert_id,
            task_id=mandate.task_id,
            directive=directive,
            addressed_to=tuple(addressed_to),
        )

    def critique(self, mandate_id: str, critique_text: str) -> CompetenceMandate:
        mandate = self._require_active(mandate_id)
        updated = replace(mandate, critiques=mandate.critiques + (critique_text,))
        self._mandates[mandate_id] = updated
        return updated

    def recall(self, mandate_id: str, requesting_assembly_id: str, cycle: int) -> CompetenceMandate:
        mandate = self._require_active(mandate_id)
        if requesting_assembly_id != mandate.assembly_id:
            raise ConsensusError(
                f"Only the assembly '{mandate.assembly_id}' that entrusted this competence can recall it."
            )
        revoked = replace(mandate, status=CompetenceStatus.RECALLED, end_cycle=cycle)
        self._mandates[mandate_id] = revoked
        return revoked

    def complete_due(self, cycle: int) -> tuple[CompetenceMandate, ...]:
        finished: list[CompetenceMandate] = []
        for mandate_id in sorted(self._mandates):
            mandate = self._mandates[mandate_id]
            if mandate.status is CompetenceStatus.ACTIVE and mandate.end_cycle < cycle:
                completed = replace(mandate, status=CompetenceStatus.COMPLETED)
                self._mandates[mandate_id] = completed
                finished.append(completed)
        return tuple(finished)

    def _require_active(self, mandate_id: str) -> CompetenceMandate:
        if mandate_id not in self._mandates:
            raise ConsensusError(f"Unknown competence mandate '{mandate_id}'.")
        mandate = self._mandates[mandate_id]
        if mandate.status is not CompetenceStatus.ACTIVE:
            raise ConsensusError(f"Competence mandate '{mandate_id}' is no longer active ({mandate.status}).")
        return mandate
