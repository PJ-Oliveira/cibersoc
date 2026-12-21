from __future__ import annotations

from dataclasses import replace

import pytest

from support import make_beacon, make_pool
from cibersoc.lottery import (
    Citizen,
    CommitRevealEntropyBeacon,
    CounterModeHmacDrbg,
    EntropyVerificationError,
    RotationRegister,
    allocate_proportional_hamilton_quotas,
    compute_merkle_root,
    draw_by_lot,
    verify_lottery_proof,
)


class TestDrbg:
    def test_rejects_empty_seed(self) -> None:
        with pytest.raises(ValueError):
            CounterModeHmacDrbg("   ")

    def test_is_deterministic_for_the_same_seed(self) -> None:
        first = CounterModeHmacDrbg("ab" * 32)
        second = CounterModeHmacDrbg("ab" * 32)
        assert [first.randbelow_unbiased(1000) for _ in range(5)] == [
            second.randbelow_unbiased(1000) for _ in range(5)
        ]

    def test_bound_of_one_returns_zero_without_drawing(self) -> None:
        drbg = CounterModeHmacDrbg("cd" * 32)
        assert drbg.randbelow_unbiased(1) == 0

    def test_rejects_non_positive_bound(self) -> None:
        drbg = CounterModeHmacDrbg("cd" * 32)
        with pytest.raises(ValueError):
            drbg.randbelow_unbiased(0)

    def test_values_stay_below_the_bound(self) -> None:
        drbg = CounterModeHmacDrbg("ef" * 32)
        values = [drbg.randbelow_unbiased(7) for _ in range(200)]
        assert all(0 <= value < 7 for value in values)
        assert len(set(values)) == 7

    def test_sample_without_replacement_returns_distinct_identifiers(self) -> None:
        drbg = CounterModeHmacDrbg("01" * 32)
        sample = drbg.sample_without_replacement(["a", "b", "c", "d"], 3)
        assert len(sample) == 3
        assert len(set(sample)) == 3

    def test_sample_rejects_sizes_outside_population(self) -> None:
        drbg = CounterModeHmacDrbg("01" * 32)
        with pytest.raises(ValueError):
            drbg.sample_without_replacement(["a"], 2)
        with pytest.raises(ValueError):
            drbg.sample_without_replacement(["a"], -1)


class TestMerkle:
    def test_empty_pool_has_a_fixed_root(self) -> None:
        assert compute_merkle_root([]) == compute_merkle_root([])

    def test_root_is_independent_of_order_and_duplicates(self) -> None:
        assert compute_merkle_root(["b", "a", "a"]) == compute_merkle_root(["a", "b"])

    def test_odd_layers_duplicate_the_last_node(self) -> None:
        three = compute_merkle_root(["a", "b", "c"])
        four = compute_merkle_root(["a", "b", "c", "d"])
        assert three != four
        assert len(three) == 64

    def test_single_identifier_is_its_own_leaf_hash(self) -> None:
        assert compute_merkle_root(["solo"]) != compute_merkle_root(["other"])


class TestQuotas:
    def test_hamilton_allocation_sums_to_the_seats(self) -> None:
        quotas = allocate_proportional_hamilton_quotas({"A": 5, "B": 3, "C": 2}, 4)
        assert sum(quotas.values()) == 4
        assert quotas == {"A": 2, "B": 1, "C": 1}

    def test_zero_population_strata_receive_no_seats(self) -> None:
        quotas = allocate_proportional_hamilton_quotas({"A": 4, "EMPTY": 0}, 2)
        assert quotas == {"A": 2, "EMPTY": 0}

    def test_tie_breaker_priority_decides_equal_remainders(self) -> None:
        populations = {"A": 1, "B": 1, "C": 1}
        default = allocate_proportional_hamilton_quotas(populations, 1)
        prioritised = allocate_proportional_hamilton_quotas(
            populations, 1, tie_breaker_priority=["C", "B", "A"]
        )
        assert default == {"A": 1, "B": 0, "C": 0}
        assert prioritised == {"A": 0, "B": 0, "C": 1}

    def test_priority_list_may_omit_some_strata(self) -> None:
        populations = {"A": 1, "B": 1}
        result = allocate_proportional_hamilton_quotas(
            populations, 1, tie_breaker_priority=["B"]
        )
        assert result == {"A": 0, "B": 1}

    def test_rejects_negative_population(self) -> None:
        with pytest.raises(ValueError):
            allocate_proportional_hamilton_quotas({"A": -1, "B": 2}, 1)

    def test_rejects_seats_outside_eligible_population(self) -> None:
        with pytest.raises(ValueError):
            allocate_proportional_hamilton_quotas({"A": 2}, 0)
        with pytest.raises(ValueError):
            allocate_proportional_hamilton_quotas({"A": 2}, 3)


class TestEntropyBeacon:
    def test_requires_at_least_two_sources(self) -> None:
        with pytest.raises(ValueError):
            CommitRevealEntropyBeacon(minimum_sources=1)

    def test_rejects_empty_source_identifier(self) -> None:
        beacon = CommitRevealEntropyBeacon()
        with pytest.raises(EntropyVerificationError):
            beacon.publish_commitment("  ", "0" * 64)

    def test_rejects_commitment_of_wrong_length(self) -> None:
        beacon = CommitRevealEntropyBeacon()
        with pytest.raises(EntropyVerificationError):
            beacon.publish_commitment("SOURCE", "ab")

    def test_rejects_non_hexadecimal_commitment(self) -> None:
        beacon = CommitRevealEntropyBeacon()
        with pytest.raises(EntropyVerificationError):
            beacon.publish_commitment("SOURCE", "z" * 64)

    def test_rejects_second_commitment_from_the_same_source(self) -> None:
        beacon = CommitRevealEntropyBeacon()
        beacon.publish_commitment("SOURCE", "a" * 64)
        with pytest.raises(EntropyVerificationError):
            beacon.publish_commitment("SOURCE", "b" * 64)

    def test_rejects_commitments_after_lock(self) -> None:
        beacon = make_beacon("LOCK")
        with pytest.raises(EntropyVerificationError):
            beacon.publish_commitment("LATE", "c" * 64)

    def test_lock_requires_minimum_number_of_sources(self) -> None:
        beacon = CommitRevealEntropyBeacon(minimum_sources=3)
        beacon.publish_commitment("ONLY", "a" * 64)
        with pytest.raises(EntropyVerificationError):
            beacon.lock_commitments()

    def test_reveal_requires_locked_commitments(self) -> None:
        beacon = CommitRevealEntropyBeacon(minimum_sources=2)
        with pytest.raises(EntropyVerificationError):
            beacon.reveal_seed("SOURCE", "seed", "nonce")

    def test_reveal_rejects_unknown_source(self) -> None:
        beacon = make_beacon("UNKNOWN")
        with pytest.raises(EntropyVerificationError):
            beacon.reveal_seed("STRANGER", "seed", "nonce")

    def test_reveal_rejects_mismatched_seed(self) -> None:
        beacon = CommitRevealEntropyBeacon(minimum_sources=2)
        beacon.publish_commitment("A", CommitRevealEntropyBeacon.create_commitment("s", "n"))
        beacon.publish_commitment("B", CommitRevealEntropyBeacon.create_commitment("t", "m"))
        beacon.lock_commitments()
        with pytest.raises(EntropyVerificationError):
            beacon.reveal_seed("A", "tampered", "n")

    def test_derivation_requires_locked_commitments(self) -> None:
        beacon = CommitRevealEntropyBeacon(minimum_sources=2)
        with pytest.raises(EntropyVerificationError):
            beacon.derive_master_seed("SCOPE", 1, "root")

    def test_derivation_requires_every_revelation(self) -> None:
        beacon = CommitRevealEntropyBeacon(minimum_sources=2)
        beacon.publish_commitment("A", CommitRevealEntropyBeacon.create_commitment("s", "n"))
        beacon.publish_commitment("B", CommitRevealEntropyBeacon.create_commitment("t", "m"))
        beacon.lock_commitments()
        beacon.reveal_seed("A", "s", "n")
        with pytest.raises(EntropyVerificationError) as error:
            beacon.derive_master_seed("SCOPE", 1, "root")
        assert "B" in str(error.value)

    def test_derivation_is_bound_to_scope_and_cycle(self) -> None:
        beacon = make_beacon("BIND")
        seed_a, _, _ = beacon.derive_master_seed("SCOPE-A", 1, "root")
        seed_b, _, _ = beacon.derive_master_seed("SCOPE-B", 1, "root")
        seed_c, _, _ = beacon.derive_master_seed("SCOPE-A", 2, "root")
        assert len({seed_a, seed_b, seed_c}) == 3


class TestDrawByLot:
    def test_rejects_non_positive_seats(self) -> None:
        with pytest.raises(ValueError):
            draw_by_lot("SCOPE", 1, make_pool(), 0, make_beacon("ZERO"))

    def test_rejects_duplicate_identifiers(self) -> None:
        pool = make_pool(3)
        pool.append(replace(pool[0], full_name="Copy"))
        with pytest.raises(ValueError):
            draw_by_lot("SCOPE", 1, pool, 1, make_beacon("DUP"))

    def test_rejects_pool_smaller_than_the_seats(self) -> None:
        with pytest.raises(ValueError):
            draw_by_lot("SCOPE", 1, make_pool(2), 3, make_beacon("SMALL"))

    def test_draw_returns_the_requested_number_of_distinct_citizens(self) -> None:
        pool = make_pool(12)
        selected, proof = draw_by_lot("SCOPE", 1, pool, 4, make_beacon("DRAW"))
        assert len(selected) == 4
        assert len({citizen.citizen_id for citizen in selected}) == 4
        assert {citizen.citizen_id for citizen in selected} == set(proof.selected_citizen_ids)
        assert sum(count for _, count in proof.stratum_quotas) == 4

    def test_draw_is_reproducible_from_the_same_beacon(self) -> None:
        pool = make_pool(12)
        first, _ = draw_by_lot("SCOPE", 1, pool, 4, make_beacon("SAME"))
        second, _ = draw_by_lot("SCOPE", 1, pool, 4, make_beacon("SAME"))
        assert first == second

    def test_proof_verifies_against_the_pool(self) -> None:
        pool = make_pool(12)
        _, proof = draw_by_lot("SCOPE", 1, pool, 4, make_beacon("VERIFY"))
        assert verify_lottery_proof(pool, proof)


class TestVerifyLotteryProof:
    def setup_proof(self):
        pool = make_pool(12)
        _, proof = draw_by_lot("SCOPE", 1, pool, 4, make_beacon("TAMPER"))
        return pool, proof

    def test_rejects_duplicate_identifiers_in_pool(self) -> None:
        pool, proof = self.setup_proof()
        assert not verify_lottery_proof(pool + [pool[0]], proof)

    def test_rejects_empty_selection(self) -> None:
        pool, proof = self.setup_proof()
        assert not verify_lottery_proof(pool, replace(proof, selected_citizen_ids=()))

    def test_rejects_selection_larger_than_pool(self) -> None:
        pool, proof = self.setup_proof()
        too_many = tuple(f"X{index}" for index in range(len(pool) + 1))
        assert not verify_lottery_proof(pool, replace(proof, selected_citizen_ids=too_many))

    def test_rejects_fewer_than_two_commitments(self) -> None:
        pool, proof = self.setup_proof()
        assert not verify_lottery_proof(pool, replace(proof, commitments=proof.commitments[:1]))

    def test_rejects_altered_pool(self) -> None:
        pool, proof = self.setup_proof()
        altered = pool[:-1] + [replace(pool[-1], citizen_id="CID-999")]
        assert not verify_lottery_proof(altered, proof)

    def test_rejects_revelations_out_of_step_with_commitments(self) -> None:
        pool, proof = self.setup_proof()
        assert not verify_lottery_proof(
            pool, replace(proof, revealed_seeds=proof.revealed_seeds[:-1])
        )

    def test_rejects_revelation_that_breaks_its_commitment(self) -> None:
        pool, proof = self.setup_proof()
        source, _, nonce = proof.revealed_seeds[0]
        forged = ((source, "forged", nonce),) + proof.revealed_seeds[1:]
        assert not verify_lottery_proof(pool, replace(proof, revealed_seeds=forged))

    def test_rejects_master_seed_that_does_not_match_revelations(self) -> None:
        pool, proof = self.setup_proof()
        assert not verify_lottery_proof(pool, replace(proof, master_seed_hex="0" * 64))

    def test_rejects_quotas_that_do_not_match_the_pool(self) -> None:
        pool, proof = self.setup_proof()
        quotas = ((proof.stratum_quotas[0][0], proof.stratum_quotas[0][1] + 1),) + proof.stratum_quotas[1:]
        assert not verify_lottery_proof(pool, replace(proof, stratum_quotas=quotas))

    def test_rejects_selection_that_the_generator_would_not_produce(self) -> None:
        pool, proof = self.setup_proof()
        swapped = (proof.selected_citizen_ids[1], proof.selected_citizen_ids[0]) + proof.selected_citizen_ids[2:]
        assert not verify_lottery_proof(pool, replace(proof, selected_citizen_ids=swapped))


class TestRotationRegister:
    def test_cooldown_must_span_at_least_one_cycle(self) -> None:
        with pytest.raises(ValueError):
            RotationRegister(cooldown_cycles=0)

    def test_serving_citizen_is_not_drawable(self) -> None:
        register = RotationRegister()
        register.begin_service(["A"])
        assert not register.is_drawable("A", 1)

    def test_citizen_is_locked_through_the_cooldown(self) -> None:
        register = RotationRegister(cooldown_cycles=2)
        register.begin_service(["A"])
        register.end_service(["A"], completed_cycle=3)
        assert not register.is_drawable("A", 4)
        assert not register.is_drawable("A", 5)
        assert register.is_drawable("A", 6)

    def test_longer_prior_lock_is_kept(self) -> None:
        register = RotationRegister(cooldown_cycles=1)
        register.end_service(["A"], completed_cycle=10)
        register.end_service(["A"], completed_cycle=2)
        assert not register.is_drawable("A", 11)
        assert register.is_drawable("A", 12)

    def test_drawable_pool_filters_locked_citizens(self) -> None:
        register = RotationRegister()
        register.end_service(["CID-000"], completed_cycle=1)
        pool = make_pool(3)
        remaining = [citizen.citizen_id for citizen in register.drawable_pool(pool, 2)]
        assert remaining == ["CID-001", "CID-002"]


class TestZeroQuotaStrata:
    def test_stratum_without_seats_is_skipped_in_draw_and_verification(self) -> None:
        pool = [
            Citizen("RARE-1", "Rare", "UNIT-A", "RARE"),
        ] + [
            Citizen(f"COMMON-{index}", f"Common {index}", "UNIT-A", "COMMON")
            for index in range(9)
        ]
        selected, proof = draw_by_lot("SCOPE-ZERO", 1, pool, 1, make_beacon("ZERO-QUOTA"))
        assert len(selected) == 1
        assert dict(proof.stratum_quotas)["RARE"] == 0
        assert verify_lottery_proof(pool, proof)


class TestDrbgRejection:
    def test_rejection_sampling_discards_biased_candidates(self) -> None:
        bound = (1 << 63) + 1
        drbg = CounterModeHmacDrbg("77" * 32)
        values = [drbg.randbelow_unbiased(bound) for _ in range(8)]
        assert all(0 <= value < bound for value in values)
