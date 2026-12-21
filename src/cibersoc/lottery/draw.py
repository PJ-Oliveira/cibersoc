from __future__ import annotations

from dataclasses import dataclass
import hashlib
import hmac
from typing import Sequence

from .drbg import CounterModeHmacDrbg
from .entropy import CommitRevealEntropyBeacon
from .merkle import compute_merkle_root
from .quotas import allocate_proportional_hamilton_quotas


@dataclass(frozen=True)
class Citizen:
    citizen_id: str
    full_name: str
    unit_id: str
    stratum_key: str


@dataclass(frozen=True)
class LotteryAuditProof:
    scope_id: str
    cycle_number: int
    eligible_merkle_root: str
    commitments: tuple[tuple[str, str], ...]
    revealed_seeds: tuple[tuple[str, str, str], ...]
    master_seed_hex: str
    stratum_quotas: tuple[tuple[str, int], ...]
    selected_citizen_ids: tuple[str, ...]


def _group_ids_by_stratum(pool: Sequence[Citizen]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = {}
    for citizen in pool:
        grouped.setdefault(citizen.stratum_key, []).append(citizen.citizen_id)
    return grouped


def _ensure_unique_identifiers(pool: Sequence[Citizen]) -> None:
    observed: set[str] = set()
    for citizen in pool:
        if citizen.citizen_id in observed:
            raise ValueError(
                f"Duplicate citizen identifier in lottery pool: '{citizen.citizen_id}'."
            )
        observed.add(citizen.citizen_id)


def draw_by_lot(
    scope_id: str,
    cycle_number: int,
    pool: Sequence[Citizen],
    seats: int,
    beacon: CommitRevealEntropyBeacon,
) -> tuple[tuple[Citizen, ...], LotteryAuditProof]:
    if seats <= 0:
        raise ValueError("Number of seats drawn by lot must be strictly positive.")
    _ensure_unique_identifiers(pool)
    if len(pool) < seats:
        raise ValueError(
            f"Insufficient volunteers in the lottery pool ({len(pool)}) to fill {seats} seats in '{scope_id}'."
        )

    merkle_root = compute_merkle_root([citizen.citizen_id for citizen in pool])
    master_seed_hex, commitments, revealed_seeds = beacon.derive_master_seed(
        scope_id, cycle_number, merkle_root
    )
    drbg = CounterModeHmacDrbg(master_seed_hex)

    ids_by_stratum = _group_ids_by_stratum(pool)
    quotas_by_stratum = allocate_proportional_hamilton_quotas(
        {stratum: len(ids) for stratum, ids in ids_by_stratum.items()},
        seats,
    )

    selected_ids: list[str] = []
    for stratum in sorted(quotas_by_stratum.keys()):
        seat_quota = quotas_by_stratum[stratum]
        if seat_quota > 0:
            selected_ids.extend(drbg.sample_without_replacement(ids_by_stratum[stratum], seat_quota))

    citizens_by_id = {citizen.citizen_id: citizen for citizen in pool}
    proof = LotteryAuditProof(
        scope_id=scope_id,
        cycle_number=cycle_number,
        eligible_merkle_root=merkle_root,
        commitments=commitments,
        revealed_seeds=revealed_seeds,
        master_seed_hex=master_seed_hex,
        stratum_quotas=tuple(sorted(quotas_by_stratum.items())),
        selected_citizen_ids=tuple(selected_ids),
    )
    return tuple(citizens_by_id[citizen_id] for citizen_id in selected_ids), proof


def verify_lottery_proof(pool: Sequence[Citizen], proof: LotteryAuditProof) -> bool:
    eligible_ids = [citizen.citizen_id for citizen in pool]
    if len(set(eligible_ids)) != len(eligible_ids):
        return False
    if not proof.selected_citizen_ids or len(proof.selected_citizen_ids) > len(eligible_ids):
        return False
    if len(proof.commitments) < 2:
        return False
    if compute_merkle_root(eligible_ids) != proof.eligible_merkle_root:
        return False

    sorted_commit_sources = [source_id for source_id, _ in sorted(proof.commitments)]
    revealed_sources = [source_id for source_id, _, _ in proof.revealed_seeds]
    if sorted_commit_sources != revealed_sources:
        return False

    commitments_by_source = dict(proof.commitments)
    seed_hasher = hashlib.sha256()
    seed_hasher.update(
        f"CIBERSOC_LOT_V3|{proof.scope_id}|{proof.cycle_number}|{proof.eligible_merkle_root}".encode(
            "utf-8"
        )
    )
    for source_id, secret_seed, nonce in proof.revealed_seeds:
        recomputed = CommitRevealEntropyBeacon.create_commitment(secret_seed, nonce)
        if not hmac.compare_digest(commitments_by_source[source_id], recomputed):
            return False
        seed_hasher.update(f"|{source_id}:{secret_seed}:{nonce}".encode("utf-8"))
    if seed_hasher.hexdigest() != proof.master_seed_hex:
        return False

    ids_by_stratum = _group_ids_by_stratum(pool)
    expected_quotas = allocate_proportional_hamilton_quotas(
        {stratum: len(ids) for stratum, ids in ids_by_stratum.items()},
        len(proof.selected_citizen_ids),
    )
    if tuple(sorted(expected_quotas.items())) != proof.stratum_quotas:
        return False

    drbg = CounterModeHmacDrbg(proof.master_seed_hex)
    reconstructed: list[str] = []
    for stratum, seat_quota in proof.stratum_quotas:
        if seat_quota > 0:
            reconstructed.extend(drbg.sample_without_replacement(ids_by_stratum[stratum], seat_quota))
    return tuple(reconstructed) == proof.selected_citizen_ids
