from __future__ import annotations

import hashlib
from typing import Sequence


def compute_merkle_root(citizen_identifiers: Sequence[str]) -> str:
    if not citizen_identifiers:
        return hashlib.sha256(b"EMPTY_ELIGIBLE_POOL").hexdigest()

    sorted_unique_ids = sorted(set(citizen_identifiers))
    current_layer = [
        hashlib.sha256(identifier.encode("utf-8")).digest() for identifier in sorted_unique_ids
    ]
    while len(current_layer) > 1:
        if len(current_layer) % 2 == 1:
            current_layer.append(current_layer[-1])
        parent_layer: list[bytes] = []
        for pair_index in range(0, len(current_layer), 2):
            combined_digest = hashlib.sha256(
                current_layer[pair_index] + current_layer[pair_index + 1]
            ).digest()
            parent_layer.append(combined_digest)
        current_layer = parent_layer
    return current_layer[0].hex()
