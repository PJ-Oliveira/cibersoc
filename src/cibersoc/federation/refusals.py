from __future__ import annotations

from collections.abc import Mapping
from typing import NoReturn


class DomainRefusal(RuntimeError):
    def __init__(self, message_key: str, parameters: Mapping[str, str]) -> None:
        self.message_key = message_key
        self.parameters: dict[str, str] = dict(parameters)
        details = ", ".join(f"{name}={value}" for name, value in self.parameters.items())
        super().__init__(f"{message_key}({details})")


class VotingRefusedError(DomainRefusal):
    pass


class AuthorityRefusedError(DomainRefusal):
    pass


class ConsensusError(RuntimeError):
    pass


def refuse_ballot(operation: str) -> NoReturn:
    raise VotingRefusedError("refusal.ballot", {"operation": operation})


def refuse_command(actor_id: str, unit_id: str, directive: str) -> NoReturn:
    raise AuthorityRefusedError("refusal.command", {"actor": actor_id, "unit": unit_id, "directive": directive})
