from __future__ import annotations

from dataclasses import dataclass

from ..lottery import (
    Citizen,
    CommitRevealEntropyBeacon,
    LotteryAuditProof,
    draw_by_lot,
)
from .assembly import Assembly, Proposal, Resolution, ResolutionState, Scope, Stance
from .refusals import ConsensusError


@dataclass(frozen=True)
class ArbitrationCase:
    case_id: str
    summary: str
    party_a_id: str
    party_b_id: str
    party_a_consent: bool
    party_b_consent: bool


@dataclass(frozen=True)
class ArbitralAward:
    case_id: str
    panel_ids: tuple[str, ...]
    award_text: str
    resolution_hash: str


@dataclass(frozen=True)
class PanelConvening:
    panel_ids: tuple[str, ...]
    proof: LotteryAuditProof


class ArbitrationPanel:
    def __init__(
        self,
        case: ArbitrationCase,
        panel_ids: tuple[str, ...],
        max_amendment_rounds: int = 3,
    ) -> None:
        if not (case.party_a_consent and case.party_b_consent):
            raise ConsensusError("Arbitration requires the prior written consent of both parties.")
        if case.party_a_id == case.party_b_id:
            raise ConsensusError("Arbitration needs two distinct parties.")
        if case.party_a_id in panel_ids or case.party_b_id in panel_ids:
            raise ConsensusError("A party cannot sit on its own arbitration panel.")
        self.case = case
        self.panel_ids = panel_ids
        self.proposal_id = f"AWARD|{case.case_id}"
        self._assembly = Assembly(
            assembly_id=f"PANEL|{case.case_id}",
            unit_id=case.case_id,
            member_ids=frozenset(panel_ids),
            max_amendment_rounds=max_amendment_rounds,
        )

    @staticmethod
    def convene(
        case: ArbitrationCase,
        volunteers: list[Citizen],
        party_member_ids: frozenset[str],
        seats: int,
        beacon: CommitRevealEntropyBeacon,
        cycle: int,
    ) -> tuple[tuple[str, ...], PanelConvening]:
        impartial = [citizen for citizen in volunteers if citizen.citizen_id not in party_member_ids]
        drawn, proof = draw_by_lot(f"ARBITRATION|{case.case_id}", cycle, impartial, seats, beacon)
        panel_ids = tuple(citizen.citizen_id for citizen in drawn)
        return panel_ids, PanelConvening(panel_ids=panel_ids, proof=proof)

    def propose_award(self, award_text: str) -> Proposal:
        return self._assembly.open_proposal(self.proposal_id, Scope.ARBITRAL_AWARD, award_text)

    def record(self, panel_member_id: str, stance: Stance) -> None:
        self._assembly.record_stance(self.proposal_id, panel_member_id, stance)

    def amend(self, amended_text: str) -> Proposal:
        return self._assembly.amend(self.proposal_id, amended_text)

    def conclude(self) -> tuple[Resolution, ArbitralAward | None]:
        resolution = self._assembly.resolve(self.proposal_id)
        if resolution.state is ResolutionState.ADOPTED:
            award = ArbitralAward(
                case_id=self.case.case_id,
                panel_ids=self.panel_ids,
                award_text=resolution.text,
                resolution_hash=resolution.resolution_hash,
            )
            return resolution, award
        return resolution, None
