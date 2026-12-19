from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
import hashlib
from typing import Mapping

from .refusals import ConsensusError, refuse_ballot


class Stance(StrEnum):
    CONSENT = "CONSENT"
    RESERVATION = "RESERVATION"
    STAND_ASIDE = "STAND_ASIDE"
    OBJECTION = "OBJECTION"


class Scope(StrEnum):
    INTERNAL = "INTERNAL"
    MANDATE = "MANDATE"
    AGREEMENT = "AGREEMENT"
    DEFENCE = "DEFENCE"
    MUTUAL_AID = "MUTUAL_AID"
    ARBITRAL_AWARD = "ARBITRAL_AWARD"


class ResolutionState(StrEnum):
    ADOPTED = "ADOPTED"
    ADOPTED_WITH_EXEMPTIONS = "ADOPTED_WITH_EXEMPTIONS"
    RETURNED_FOR_AMENDMENT = "RETURNED_FOR_AMENDMENT"


BINDING_STANCES: frozenset[Stance] = frozenset({Stance.CONSENT, Stance.RESERVATION})


@dataclass(frozen=True)
class Resolution:
    proposal_id: str
    assembly_id: str
    scope: Scope
    state: ResolutionState
    amendment_round: int
    text: str
    stances: tuple[tuple[str, Stance], ...]
    bound_member_ids: tuple[str, ...]
    exempt_member_ids: tuple[str, ...]
    resolution_hash: str


@dataclass
class Proposal:
    proposal_id: str
    scope: Scope
    text: str
    amendment_round: int = 1
    stances: dict[str, Stance] = field(default_factory=dict)
    resolution: Resolution | None = None


class Assembly:
    def __init__(
        self,
        assembly_id: str,
        unit_id: str,
        member_ids: frozenset[str],
        max_amendment_rounds: int = 3,
    ) -> None:
        if not member_ids:
            raise ConsensusError("An assembly requires at least one member.")
        if max_amendment_rounds < 1:
            raise ConsensusError("An assembly requires at least one deliberation round.")
        self.assembly_id = assembly_id
        self.unit_id = unit_id
        self.member_ids = member_ids
        self.max_amendment_rounds = max_amendment_rounds
        self._proposals: dict[str, Proposal] = {}

    def count_votes(self, proposal_id: str) -> None:
        refuse_ballot(f"count_votes({proposal_id})")

    def proposal(self, proposal_id: str) -> Proposal:
        if proposal_id not in self._proposals:
            raise ConsensusError(f"Unknown proposal '{proposal_id}' in assembly '{self.assembly_id}'.")
        return self._proposals[proposal_id]

    def open_proposal(self, proposal_id: str, scope: Scope, text: str) -> Proposal:
        if proposal_id in self._proposals:
            raise ConsensusError(f"Proposal '{proposal_id}' is already open in '{self.assembly_id}'.")
        if not text.strip():
            raise ConsensusError("A proposal must state its text before deliberation.")
        proposal = Proposal(proposal_id=proposal_id, scope=scope, text=text.strip())
        self._proposals[proposal_id] = proposal
        return proposal

    def record_stance(self, proposal_id: str, member_id: str, stance: Stance) -> None:
        proposal = self.proposal(proposal_id)
        if member_id not in self.member_ids:
            raise ConsensusError(f"'{member_id}' is not a member of assembly '{self.assembly_id}'.")
        if proposal.resolution is not None:
            raise ConsensusError(f"Proposal '{proposal_id}' is already resolved.")
        proposal.stances[member_id] = stance

    def resolve(self, proposal_id: str) -> Resolution:
        proposal = self.proposal(proposal_id)
        if proposal.resolution is not None:
            return proposal.resolution
        missing_members = sorted(self.member_ids - set(proposal.stances))
        if missing_members:
            raise ConsensusError(
                f"Deliberation incomplete on '{proposal_id}': awaiting stances from {missing_members}."
            )
        objectors = sorted(
            member_id for member_id, stance in proposal.stances.items() if stance is Stance.OBJECTION
        )
        stance_record = tuple(sorted(proposal.stances.items()))
        if objectors and proposal.amendment_round < self.max_amendment_rounds:
            returned = self._build_resolution(
                proposal, ResolutionState.RETURNED_FOR_AMENDMENT, stance_record, bound=()
            )
            proposal.stances = {}
            return returned
        state = (
            ResolutionState.ADOPTED_WITH_EXEMPTIONS if objectors else ResolutionState.ADOPTED
        )
        bound = tuple(
            sorted(
                member_id
                for member_id, stance in stance_record
                if stance in BINDING_STANCES
            )
        )
        proposal.resolution = self._build_resolution(proposal, state, stance_record, bound)
        return proposal.resolution

    def _build_resolution(
        self,
        proposal: Proposal,
        state: ResolutionState,
        stance_record: tuple[tuple[str, Stance], ...],
        bound: tuple[str, ...],
    ) -> Resolution:
        exempt = tuple(sorted(set(self.member_ids) - set(bound)))
        resolution_hash = _digest_resolution(
            proposal.proposal_id,
            self.assembly_id,
            proposal.scope,
            state,
            proposal.amendment_round,
            proposal.text,
            stance_record,
        )
        return Resolution(
            proposal_id=proposal.proposal_id,
            assembly_id=self.assembly_id,
            scope=proposal.scope,
            state=state,
            amendment_round=proposal.amendment_round,
            text=proposal.text,
            stances=stance_record,
            bound_member_ids=bound,
            exempt_member_ids=exempt,
            resolution_hash=resolution_hash,
        )

    def amend(self, proposal_id: str, amended_text: str) -> Proposal:
        proposal = self.proposal(proposal_id)
        if proposal.resolution is not None:
            raise ConsensusError(f"Proposal '{proposal_id}' is already resolved and cannot be amended.")
        if proposal.stances:
            raise ConsensusError(
                f"Proposal '{proposal_id}' still carries stances; it must be returned for amendment first."
            )
        if not amended_text.strip():
            raise ConsensusError("An amendment must state the revised text.")
        if proposal.amendment_round >= self.max_amendment_rounds:
            raise ConsensusError(f"Proposal '{proposal_id}' has exhausted its amendment rounds.")
        proposal.text = amended_text.strip()
        proposal.amendment_round += 1
        return proposal

    def stances_snapshot(self, proposal_id: str) -> Mapping[str, Stance]:
        return dict(self.proposal(proposal_id).stances)


def _digest_resolution(
    proposal_id: str,
    assembly_id: str,
    scope: Scope,
    state: ResolutionState,
    amendment_round: int,
    text: str,
    stance_record: tuple[tuple[str, Stance], ...],
) -> str:
    serialised_stances = ",".join(f"{member}:{stance.value}" for member, stance in stance_record)
    payload = (
        f"CIBERSOC_RESOLUTION_V3|{proposal_id}|{assembly_id}|{scope.value}|{state.value}|"
        f"round={amendment_round}|{serialised_stances}|{text}"
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
