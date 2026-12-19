from __future__ import annotations

from typing import Mapping, Sequence


def allocate_proportional_hamilton_quotas(
    strata_population_sizes: Mapping[str, int],
    total_seats: int,
    tie_breaker_priority: Sequence[str] | None = None,
) -> dict[str, int]:
    if any(population_count < 0 for population_count in strata_population_sizes.values()):
        raise ValueError("Stratum population size cannot be negative.")

    non_empty_strata = {
        stratum: count for stratum, count in strata_population_sizes.items() if count > 0
    }
    total_eligible_population = sum(non_empty_strata.values())
    if total_seats <= 0 or total_seats > total_eligible_population:
        raise ValueError(
            f"Requested seats ({total_seats}) incompatible with eligible population ({total_eligible_population})."
        )

    allocated_quotas: dict[str, int] = {
        stratum: 0 for stratum in sorted(strata_population_sizes.keys())
    }
    ranked_remainders: list[tuple[int, str]] = []
    seats_allocated_by_floor = 0

    for stratum in sorted(non_empty_strata.keys()):
        population_count = non_empty_strata[stratum]
        scaled_numerator = population_count * total_seats
        floor_quota = scaled_numerator // total_eligible_population
        remainder = scaled_numerator % total_eligible_population
        allocated_quotas[stratum] = floor_quota
        seats_allocated_by_floor += floor_quota
        ranked_remainders.append((remainder, stratum))

    unassigned_seats = total_seats - seats_allocated_by_floor
    if tie_breaker_priority is not None:
        priority_map = {name: idx for idx, name in enumerate(tie_breaker_priority)}
        ranked_remainders.sort(
            key=lambda entry: (-entry[0], priority_map.get(entry[1], 999999), entry[1])
        )
    else:
        ranked_remainders.sort(key=lambda entry: (-entry[0], entry[1]))
    for rank_index in range(unassigned_seats):
        _, winning_stratum = ranked_remainders[rank_index]
        allocated_quotas[winning_stratum] += 1

    return allocated_quotas
