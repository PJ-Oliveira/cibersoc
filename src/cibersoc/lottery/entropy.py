from __future__ import annotations

import hashlib
import hmac


class EntropyVerificationError(ValueError):
    pass


class CommitRevealEntropyBeacon:
    def __init__(self, minimum_sources: int = 3) -> None:
        if minimum_sources < 2:
            raise ValueError("At least 2 independent entropy sources are required.")
        self.minimum_sources = minimum_sources
        self._commitments_by_source: dict[str, str] = {}
        self._reveals_by_source: dict[str, tuple[str, str]] = {}
        self._is_locked: bool = False

    @staticmethod
    def create_commitment(secret_seed: str, nonce: str) -> str:
        encoded_payload = f"{secret_seed}||{nonce}".encode("utf-8")
        return hashlib.sha256(encoded_payload).hexdigest()

    def publish_commitment(self, source_id: str, commitment_hex: str) -> None:
        if self._is_locked:
            raise EntropyVerificationError("Commitment phase is already locked.")
        if not source_id.strip():
            raise EntropyVerificationError("Entropy source identifier cannot be empty.")
        if len(commitment_hex) != 64:
            raise EntropyVerificationError(
                "Commitment digest must be a 64-character SHA-256 hex string."
            )
        try:
            bytes.fromhex(commitment_hex)
        except ValueError as exc:
            raise EntropyVerificationError(
                "Commitment digest contains non-hexadecimal characters."
            ) from exc
        if source_id in self._commitments_by_source:
            raise EntropyVerificationError(
                f"Entropy source '{source_id}' has already published a commitment."
            )
        self._commitments_by_source[source_id] = commitment_hex.lower()

    def lock_commitments(self) -> None:
        if len(self._commitments_by_source) < self.minimum_sources:
            raise EntropyVerificationError(
                f"Insufficient entropy sources: registered {len(self._commitments_by_source)}, "
                f"minimum {self.minimum_sources}."
            )
        self._is_locked = True

    def reveal_seed(self, source_id: str, secret_seed: str, nonce: str) -> None:
        if not self._is_locked:
            raise EntropyVerificationError("Commitments must be locked prior to seed revelation.")
        if source_id not in self._commitments_by_source:
            raise EntropyVerificationError(f"Unknown entropy source: '{source_id}'.")
        expected_commitment = self._commitments_by_source[source_id]
        actual_commitment = self.create_commitment(secret_seed, nonce)
        if not hmac.compare_digest(expected_commitment, actual_commitment):
            raise EntropyVerificationError(
                f"Revelation mismatch detected for source '{source_id}': digest diverges from commitment."
            )
        self._reveals_by_source[source_id] = (secret_seed, nonce)

    def derive_master_seed(
        self, scope_id: str, cycle_number: int, eligible_merkle_root: str
    ) -> tuple[str, tuple[tuple[str, str], ...], tuple[tuple[str, str, str], ...]]:
        if not self._is_locked:
            raise EntropyVerificationError("Commitments have not been locked yet.")
        if len(self._reveals_by_source) != len(self._commitments_by_source):
            missing_sources = sorted(
                set(self._commitments_by_source) - set(self._reveals_by_source)
            )
            raise EntropyVerificationError(f"Pending revelations from sources: {missing_sources}")

        ordered_commitments = tuple(sorted(self._commitments_by_source.items()))
        ordered_reveals = tuple(
            (
                source_id,
                self._reveals_by_source[source_id][0],
                self._reveals_by_source[source_id][1],
            )
            for source_id, _ in ordered_commitments
        )
        seed_hasher = hashlib.sha256()
        seed_hasher.update(
            f"CIBERSOC_LOT_V3|{scope_id}|{cycle_number}|{eligible_merkle_root}".encode("utf-8")
        )
        for source_id, secret_seed, nonce in ordered_reveals:
            seed_hasher.update(f"|{source_id}:{secret_seed}:{nonce}".encode("utf-8"))
        return seed_hasher.hexdigest(), ordered_commitments, ordered_reveals
