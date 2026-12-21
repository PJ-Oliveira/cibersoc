from __future__ import annotations

import hashlib
import hmac
from typing import Sequence


class CounterModeHmacDrbg:
    def __init__(self, seed_hex: str) -> None:
        if not seed_hex.strip():
            raise ValueError("Hexadecimal master seed cannot be empty.")
        self._hmac_key = bytes.fromhex(seed_hex)
        self._block_counter = 0

    def _next_uint64(self) -> int:
        counter_bytes = self._block_counter.to_bytes(8, byteorder="big")
        self._block_counter += 1
        digest = hmac.new(self._hmac_key, counter_bytes, hashlib.sha256).digest()
        return int.from_bytes(digest[:8], byteorder="big")

    def randbelow_unbiased(self, upper_bound: int) -> int:
        if upper_bound <= 0:
            raise ValueError("Upper bound must be strictly positive.")
        if upper_bound == 1:
            return 0
        uint64_space = 1 << 64
        rejection_threshold = uint64_space - (uint64_space % upper_bound)
        while True:
            candidate_value = self._next_uint64()
            if candidate_value < rejection_threshold:
                return candidate_value % upper_bound

    def sample_without_replacement(self, identifiers: Sequence[str], sample_size: int) -> list[str]:
        if sample_size < 0 or sample_size > len(identifiers):
            raise ValueError(
                f"Invalid sample_size={sample_size} for population size={len(identifiers)}."
            )
        pool = list(sorted(identifiers))
        pool_length = len(pool)
        for index in range(sample_size):
            swap_index = index + self.randbelow_unbiased(pool_length - index)
            pool[index], pool[swap_index] = pool[swap_index], pool[index]
        return pool[:sample_size]
