from __future__ import annotations

from typing import Mapping

from .assembly import Assembly, Proposal, Resolution, Scope
from .network import FederationNetwork
from .refusals import ConsensusError


def base_units_under(network: FederationNetwork, federation_id: str) -> tuple[str, ...]:
    reached: set[str] = set()
    pending = [federation_id]
    visited_federations: set[str] = set()
    while pending:
        current = pending.pop()
        if current in visited_federations:
            continue
        visited_federations.add(current)
        for adherent_id in network.adherents_of(current):
            if adherent_id in visited_federations:
                continue
            if adherent_id in {federation.federation_id for federation in network.federations}:
                pending.append(adherent_id)
            else:
                reached.add(adherent_id)
    return tuple(sorted(reached))


def propose_agreement(
    network: FederationNetwork,
    assemblies_by_unit: Mapping[str, Assembly],
    federation_id: str,
    proposal_id: str,
    text: str,
) -> dict[str, Proposal]:
    opened: dict[str, Proposal] = {}
    for unit_id in base_units_under(network, federation_id):
        if unit_id not in assemblies_by_unit:
            raise ConsensusError(f"Base unit '{unit_id}' has no assembly to deliberate the agreement.")
        opened[unit_id] = assemblies_by_unit[unit_id].open_proposal(proposal_id, Scope.AGREEMENT, text)
    return opened


def agreement_status(
    network: FederationNetwork,
    assemblies_by_unit: Mapping[str, Assembly],
    federation_id: str,
    proposal_id: str,
) -> dict[str, Resolution | None]:
    statuses: dict[str, Resolution | None] = {}
    for unit_id in base_units_under(network, federation_id):
        proposal = assemblies_by_unit[unit_id].proposal(proposal_id)
        statuses[unit_id] = proposal.resolution
    return statuses
