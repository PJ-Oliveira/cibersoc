from __future__ import annotations

from typing import NoReturn


class VotingRefusedError(RuntimeError):
    pass


class AuthorityRefusedError(RuntimeError):
    pass


class ConsensusError(RuntimeError):
    pass


def refuse_ballot(operation: str) -> NoReturn:
    raise VotingRefusedError(
        f"Refused: '{operation}'. Ballots, tallies, majorities, referendums and candidacies do not exist in "
        "this federation. Decisions are reached by consensus in assemblies, with recorded objections."
    )


def refuse_command(actor_id: str, directive: str) -> NoReturn:
    raise AuthorityRefusedError(
        f"Refused: '{actor_id}' cannot command '{directive}'. No unit, office or expert holds authority over "
        "another; a federation can only propose, and each assembly decides for itself."
    )
