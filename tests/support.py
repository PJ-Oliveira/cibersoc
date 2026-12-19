from __future__ import annotations

from cibersoc.lottery import Citizen, CommitRevealEntropyBeacon


def make_beacon(scope: str, sources: int = 3) -> CommitRevealEntropyBeacon:
    beacon = CommitRevealEntropyBeacon(minimum_sources=sources)
    for index in range(sources):
        beacon.publish_commitment(
            f"SOURCE-{index}",
            CommitRevealEntropyBeacon.create_commitment(f"seed-{scope}-{index}", f"nonce-{index}"),
        )
    beacon.lock_commitments()
    for index in range(sources):
        beacon.reveal_seed(f"SOURCE-{index}", f"seed-{scope}-{index}", f"nonce-{index}")
    return beacon


def make_pool(count: int = 12, strata: int = 3) -> list[Citizen]:
    return [
        Citizen(
            citizen_id=f"CID-{index:03d}",
            full_name=f"Citizen {index}",
            unit_id="UNIT-A",
            stratum_key=f"STRATUM-{index % strata}",
        )
        for index in range(count)
    ]
