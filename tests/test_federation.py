from __future__ import annotations

from dataclasses import replace

import pytest

from cibersoc.federation import (
    Assembly,
    ArbitralAward,
    ArbitrationCase,
    ArbitrationPanel,
    AuthorityRefusedError,
    AutonomousUnit,
    CommunalDefence,
    ConsensusError,
    DelegationBook,
    FederationNetwork,
    MandateStatus,
    Resolution,
    ResolutionState,
    Scope,
    Stance,
    UnitKind,
    VotingRefusedError,
    agreement_status,
    base_units_under,
    propose_agreement,
    refuse_ballot,
    refuse_command,
)
from cibersoc.lottery import RotationRegister
from support import make_beacon, make_pool

MEMBERS = frozenset({"M1", "M2", "M3"})


def assembly(members: frozenset[str] = MEMBERS, rounds: int = 3) -> Assembly:
    return Assembly("ASM-1", "UNIT-1", members, max_amendment_rounds=rounds)


def all_stances(members: frozenset[str] | list[str], stance: Stance = Stance.CONSENT) -> dict[str, Stance]:
    return {member: stance for member in members}


class TestRefusals:
    def test_ballot_refusal_names_the_operation(self) -> None:
        with pytest.raises(VotingRefusedError, match="count_votes"):
            refuse_ballot("count_votes(X)")

    def test_command_refusal_names_actor_and_directive(self) -> None:
        with pytest.raises(AuthorityRefusedError, match="adopt budget") as refusal:
            refuse_command("FED-1", "UNIT-1", "adopt budget")
        assert refusal.value.parameters == {"actor": "FED-1", "unit": "UNIT-1", "directive": "adopt budget"}


class TestAssemblyConstruction:
    def test_requires_members(self) -> None:
        with pytest.raises(ConsensusError):
            Assembly("ASM", "UNIT", frozenset())

    def test_requires_at_least_one_round(self) -> None:
        with pytest.raises(ConsensusError):
            Assembly("ASM", "UNIT", MEMBERS, max_amendment_rounds=0)

    def test_count_votes_is_always_refused(self) -> None:
        with pytest.raises(VotingRefusedError):
            assembly().count_votes("P1")


class TestAssemblyDeliberation:
    def test_unknown_proposal_is_reported(self) -> None:
        with pytest.raises(ConsensusError, match="Unknown proposal"):
            assembly().proposal("NOPE")

    def test_proposal_cannot_be_opened_twice(self) -> None:
        asm = assembly()
        asm.open_proposal("P1", Scope.AGREEMENT, "text")
        with pytest.raises(ConsensusError, match="already open"):
            asm.open_proposal("P1", Scope.AGREEMENT, "text")

    def test_proposal_must_have_text(self) -> None:
        with pytest.raises(ConsensusError, match="must state its text"):
            assembly().open_proposal("P1", Scope.AGREEMENT, "   ")

    def test_proposal_text_is_stripped(self) -> None:
        asm = assembly()
        proposal = asm.open_proposal("P1", Scope.AGREEMENT, "  revised  ")
        assert proposal.text == "revised"

    def test_stance_requires_a_member(self) -> None:
        asm = assembly()
        asm.open_proposal("P1", Scope.AGREEMENT, "text")
        with pytest.raises(ConsensusError, match="not a member"):
            asm.record_stance("P1", "STRANGER", Stance.CONSENT)

    def test_stance_after_resolution_is_refused(self) -> None:
        asm = assembly()
        asm.open_proposal("P1", Scope.AGREEMENT, "text")
        for member in sorted(MEMBERS):
            asm.record_stance("P1", member, Stance.CONSENT)
        asm.resolve("P1")
        with pytest.raises(ConsensusError, match="already resolved"):
            asm.record_stance("P1", "M1", Stance.OBJECTION)

    def test_resolution_waits_for_every_member(self) -> None:
        asm = assembly()
        asm.open_proposal("P1", Scope.AGREEMENT, "text")
        asm.record_stance("P1", "M1", Stance.CONSENT)
        with pytest.raises(ConsensusError, match="awaiting stances"):
            asm.resolve("P1")

    def test_unanimous_consent_is_adopted_without_exemptions(self) -> None:
        asm = assembly()
        asm.open_proposal("P1", Scope.AGREEMENT, "text")
        for member, stance in all_stances(MEMBERS).items():
            asm.record_stance("P1", member, stance)
        resolution = asm.resolve("P1")
        assert resolution.state is ResolutionState.ADOPTED
        assert resolution.bound_member_ids == ("M1", "M2", "M3")
        assert resolution.exempt_member_ids == ()

    def test_resolving_again_returns_the_same_resolution(self) -> None:
        asm = assembly()
        asm.open_proposal("P1", Scope.AGREEMENT, "text")
        for member, stance in all_stances(MEMBERS).items():
            asm.record_stance("P1", member, stance)
        first = asm.resolve("P1")
        assert asm.resolve("P1") is first

    def test_objection_returns_for_amendment_and_clears_stances(self) -> None:
        asm = assembly()
        asm.open_proposal("P1", Scope.AGREEMENT, "text")
        stances = all_stances(MEMBERS)
        stances["M2"] = Stance.OBJECTION
        for member, stance in stances.items():
            asm.record_stance("P1", member, stance)
        returned = asm.resolve("P1")
        assert returned.state is ResolutionState.RETURNED_FOR_AMENDMENT
        assert returned.bound_member_ids == ()
        assert asm.proposal("P1").stances == {}
        assert asm.proposal("P1").resolution is None

    def test_amended_proposal_is_adopted_after_consent(self) -> None:
        asm = assembly()
        asm.open_proposal("P1", Scope.AGREEMENT, "text")
        objected = all_stances(MEMBERS)
        objected["M1"] = Stance.OBJECTION
        for member, stance in objected.items():
            asm.record_stance("P1", member, stance)
        asm.resolve("P1")
        asm.amend("P1", "amended text")
        for member, stance in all_stances(MEMBERS).items():
            asm.record_stance("P1", member, stance)
        resolution = asm.resolve("P1")
        assert resolution.state is ResolutionState.ADOPTED
        assert resolution.amendment_round == 2
        assert resolution.text == "amended text"

    def test_objection_after_last_round_adopts_with_exemptions(self) -> None:
        asm = assembly(rounds=1)
        asm.open_proposal("P1", Scope.AGREEMENT, "text")
        stances = all_stances(MEMBERS)
        stances["M3"] = Stance.OBJECTION
        stances["M1"] = Stance.STAND_ASIDE
        for member, stance in stances.items():
            asm.record_stance("P1", member, stance)
        resolution = asm.resolve("P1")
        assert resolution.state is ResolutionState.ADOPTED_WITH_EXEMPTIONS
        assert resolution.bound_member_ids == ("M2",)
        assert resolution.exempt_member_ids == ("M1", "M3")

    def test_reservation_is_binding_but_stand_aside_is_not(self) -> None:
        asm = assembly()
        asm.open_proposal("P1", Scope.AGREEMENT, "text")
        asm.record_stance("P1", "M1", Stance.RESERVATION)
        asm.record_stance("P1", "M2", Stance.STAND_ASIDE)
        asm.record_stance("P1", "M3", Stance.CONSENT)
        resolution = asm.resolve("P1")
        assert resolution.bound_member_ids == ("M1", "M3")
        assert resolution.exempt_member_ids == ("M2",)

    def test_amend_refuses_resolved_proposal(self) -> None:
        asm = assembly()
        asm.open_proposal("P1", Scope.AGREEMENT, "text")
        for member, stance in all_stances(MEMBERS).items():
            asm.record_stance("P1", member, stance)
        asm.resolve("P1")
        with pytest.raises(ConsensusError, match="cannot be amended"):
            asm.amend("P1", "new")

    def test_amend_refuses_proposal_with_standing_stances(self) -> None:
        asm = assembly()
        asm.open_proposal("P1", Scope.AGREEMENT, "text")
        asm.record_stance("P1", "M1", Stance.CONSENT)
        with pytest.raises(ConsensusError, match="still carries stances"):
            asm.amend("P1", "new")

    def test_amend_requires_text(self) -> None:
        asm = assembly()
        asm.open_proposal("P1", Scope.AGREEMENT, "text")
        with pytest.raises(ConsensusError, match="revised text"):
            asm.amend("P1", "  ")

    def test_amend_refuses_after_rounds_are_exhausted(self) -> None:
        asm = assembly(rounds=1)
        asm.open_proposal("P1", Scope.AGREEMENT, "text")
        with pytest.raises(ConsensusError, match="exhausted"):
            asm.amend("P1", "new")

    def test_resolution_hash_depends_on_outcome(self) -> None:
        first = assembly()
        second = assembly()
        for asm, stance in ((first, Stance.CONSENT), (second, Stance.RESERVATION)):
            asm.open_proposal("P1", Scope.AGREEMENT, "text")
            for member in MEMBERS:
                asm.record_stance("P1", member, stance)
        assert first.resolve("P1").resolution_hash != second.resolve("P1").resolution_hash


class TestResolutionValue:
    def test_resolution_is_a_frozen_record(self) -> None:
        asm = assembly()
        asm.open_proposal("P1", Scope.AGREEMENT, "text")
        for member in MEMBERS:
            asm.record_stance("P1", member, Stance.CONSENT)
        resolution = asm.resolve("P1")
        assert isinstance(resolution, Resolution)
        with pytest.raises(AttributeError):
            setattr(resolution, "text", "changed")


def make_network() -> FederationNetwork:
    network = FederationNetwork()
    network.register_unit(AutonomousUnit("U-1", "Unit 1", UnitKind.COMMUNE, ("A1", "A2")))
    network.register_unit(AutonomousUnit("U-2", "Unit 2", UnitKind.PRODUCTIVE_ASSOCIATION, ("B1",)))
    network.register_federation("F-1", "Regional")
    network.register_federation("F-2", "National")
    network.register_federation("F-3", "Continental")
    return network


class TestNetwork:
    def test_units_and_federations_are_listed_in_order(self) -> None:
        network = make_network()
        assert [unit.unit_id for unit in network.units] == ["U-1", "U-2"]
        assert [federation.federation_id for federation in network.federations] == ["F-1", "F-2", "F-3"]

    def test_unit_identifier_cannot_be_registered_twice(self) -> None:
        network = make_network()
        with pytest.raises(ConsensusError, match="already registered"):
            network.register_unit(AutonomousUnit("U-1", "Again", UnitKind.COMMUNE, ("Z",)))

    def test_unit_requires_members(self) -> None:
        network = FederationNetwork()
        with pytest.raises(ConsensusError, match="at least one member"):
            network.register_unit(AutonomousUnit("U-9", "Empty", UnitKind.COMMUNE, ()))

    def test_unit_cannot_list_a_member_twice(self) -> None:
        network = FederationNetwork()
        with pytest.raises(ConsensusError, match="twice"):
            network.register_unit(AutonomousUnit("U-9", "Dup", UnitKind.COMMUNE, ("A", "A")))

    def test_federation_identifier_cannot_clash_with_a_unit(self) -> None:
        network = make_network()
        with pytest.raises(ConsensusError, match="already registered"):
            network.register_federation("U-1", "Clash")
        with pytest.raises(ConsensusError, match="already registered"):
            network.register_federation("F-1", "Clash")

    def test_unit_lookup_returns_the_registered_unit(self) -> None:
        network = make_network()
        assert network.unit("U-1").name == "Unit 1"

    def test_unknown_unit_and_federation_are_reported(self) -> None:
        network = make_network()
        with pytest.raises(ConsensusError, match="Unknown base unit"):
            network.unit("NOPE")
        with pytest.raises(ConsensusError, match="Unknown federation"):
            network.federation("NOPE")

    def test_adherent_must_be_registered(self) -> None:
        network = make_network()
        with pytest.raises(ConsensusError, match="Unknown adherent"):
            network.adhere("GHOST", "F-1")

    def test_federation_cannot_adhere_to_itself(self) -> None:
        network = make_network()
        with pytest.raises(ConsensusError, match="cannot adhere to itself"):
            network.adhere("F-1", "F-1")

    def test_loop_of_federations_is_refused(self) -> None:
        network = make_network()
        network.adhere("F-1", "F-2")
        network.adhere("F-2", "F-3")
        with pytest.raises(ConsensusError, match="loop"):
            network.adhere("F-3", "F-1")

    def test_adhesion_is_idempotent_and_can_be_withdrawn(self) -> None:
        network = make_network()
        network.adhere("U-1", "F-1")
        network.adhere("U-1", "F-1")
        assert network.adherents_of("F-1") == ("U-1",)
        network.withdraw("U-1", "F-1")
        assert network.adherents_of("F-1") == ()

    def test_command_is_always_refused(self) -> None:
        network = make_network()
        with pytest.raises(AuthorityRefusedError):
            network.command("F-1", "U-1", "adopt budget")

    def test_command_checks_the_federation_exists(self) -> None:
        network = make_network()
        with pytest.raises(ConsensusError, match="Unknown federation"):
            network.command("NOPE", "U-1", "adopt budget")


class TestAgreements:
    def build(self) -> tuple[FederationNetwork, dict[str, Assembly]]:
        network = make_network()
        network.adhere("U-1", "F-1")
        network.adhere("U-2", "F-1")
        network.adhere("F-1", "F-2")
        network.adhere("U-2", "F-3")
        network.adhere("F-3", "F-2")
        assemblies = {
            "U-1": Assembly("ASM-U1", "U-1", frozenset({"A1", "A2"})),
            "U-2": Assembly("ASM-U2", "U-2", frozenset({"B1"})),
        }
        return network, assemblies

    def test_base_units_are_reached_through_nested_federations(self) -> None:
        network, _ = self.build()
        assert base_units_under(network, "F-2") == ("U-1", "U-2")

    def test_federation_reached_twice_is_visited_once(self) -> None:
        network, _ = self.build()
        assert base_units_under(network, "F-1") == ("U-1", "U-2")

    def test_shared_sub_federation_is_walked_once(self) -> None:
        network = FederationNetwork()
        network.register_unit(AutonomousUnit("U-9", "Nine", UnitKind.COMMUNE, ("Z1",)))
        for federation_id in ("F-M", "F-N", "F-R"):
            network.register_federation(federation_id, federation_id)
        network.adhere("U-9", "F-M")
        network.adhere("F-M", "F-N")
        network.adhere("F-M", "F-R")
        network.adhere("F-N", "F-R")
        assert base_units_under(network, "F-R") == ("U-9",)

    def test_adherent_already_visited_is_not_walked_again(self) -> None:
        network = FederationNetwork()
        network.register_unit(AutonomousUnit("U-8", "Eight", UnitKind.COMMUNE, ("Y1",)))
        network.register_unit(AutonomousUnit("U-9", "Nine", UnitKind.COMMUNE, ("Z1",)))
        for federation_id in ("F-R", "F-M", "F-N"):
            network.register_federation(federation_id, federation_id)
        network.adhere("F-M", "F-R")
        network.adhere("F-N", "F-R")
        network.adhere("U-9", "F-N")
        network.adhere("F-N", "F-M")
        network.adhere("U-8", "F-M")
        assert base_units_under(network, "F-R") == ("U-8", "U-9")

    def test_propose_agreement_opens_it_in_every_unit(self) -> None:
        network, assemblies = self.build()
        opened = propose_agreement(network, assemblies, "F-2", "AGR", "shared text")
        assert set(opened) == {"U-1", "U-2"}
        assert assemblies["U-1"].proposal("AGR").scope is Scope.AGREEMENT

    def test_propose_agreement_requires_an_assembly_in_each_unit(self) -> None:
        network, assemblies = self.build()
        del assemblies["U-2"]
        with pytest.raises(ConsensusError, match="has no assembly"):
            propose_agreement(network, assemblies, "F-2", "AGR", "text")

    def test_agreement_status_reports_pending_and_resolved_units(self) -> None:
        network, assemblies = self.build()
        propose_agreement(network, assemblies, "F-2", "AGR", "text")
        pending = agreement_status(network, assemblies, "F-2", "AGR")
        assert pending == {"U-1": None, "U-2": None}
        for member in assemblies["U-1"].member_ids:
            assemblies["U-1"].record_stance("AGR", member, Stance.CONSENT)
        assemblies["U-1"].resolve("AGR")
        resolved = agreement_status(network, assemblies, "F-2", "AGR")
        assert resolved["U-1"] is not None
        assert resolved["U-2"] is None


def adopted_mandate(members: frozenset[str] = MEMBERS) -> Resolution:
    asm = Assembly("ASM-M", "UNIT-M", members)
    asm.open_proposal("MANDATE-1", Scope.MANDATE, "Report back.\n\n  Commit nothing without consultation.  \n")
    for member in members:
        asm.record_stance("MANDATE-1", member, Stance.CONSENT)
    return asm.resolve("MANDATE-1")


class TestDelegationBook:
    def test_term_must_be_at_least_one_cycle(self) -> None:
        with pytest.raises(ValueError):
            DelegationBook(RotationRegister(), max_term_cycles=0)

    def test_issue_requires_full_adoption(self) -> None:
        book = DelegationBook(RotationRegister())
        asm = Assembly("ASM-X", "UNIT-X", frozenset({"M1", "M2"}))
        asm.open_proposal("P", Scope.MANDATE, "text")
        asm.record_stance("P", "M1", Stance.OBJECTION)
        asm.record_stance("P", "M2", Stance.CONSENT)
        returned = asm.resolve("P")
        with pytest.raises(ConsensusError, match="full consensus"):
            book.issue_from_resolution(returned, make_pool(6), 1, make_beacon("X"), 1)

    def test_issue_requires_a_mandate_instrument(self) -> None:
        book = DelegationBook(RotationRegister())
        asm = Assembly("ASM-X", "UNIT-X", frozenset({"M1"}))
        asm.open_proposal("P", Scope.AGREEMENT, "text")
        asm.record_stance("P", "M1", Stance.CONSENT)
        with pytest.raises(ConsensusError, match="not a mandate instrument"):
            book.issue_from_resolution(asm.resolve("P"), make_pool(6), 1, make_beacon("Y"), 1)

    def test_term_must_be_within_the_maximum(self) -> None:
        book = DelegationBook(RotationRegister(), max_term_cycles=2)
        resolution = adopted_mandate()
        with pytest.raises(ConsensusError, match="between 1 and 2"):
            book.issue_from_resolution(resolution, make_pool(6), 1, make_beacon("Z"), 1, term_cycles=3)
        with pytest.raises(ConsensusError, match="between 1 and 2"):
            book.issue_from_resolution(resolution, make_pool(6), 1, make_beacon("Z"), 1, term_cycles=0)

    def test_issue_draws_delegates_with_instructions_and_proof(self) -> None:
        rotation = RotationRegister()
        book = DelegationBook(rotation)
        resolution = adopted_mandate()
        issue = book.issue_from_resolution(resolution, make_pool(6), 2, make_beacon("ISSUE"), 1)
        assert len(issue.mandates) == 2
        mandate = issue.mandates[0]
        assert mandate.status is MandateStatus.ACTIVE
        assert mandate.instructions == (
            "Report back.",
            "Commit nothing without consultation.",
        )
        assert mandate.basis_resolution_hash == resolution.resolution_hash
        assert set(book.mandates) == set(issue.mandates)
        assert not rotation.is_drawable(mandate.delegate_id, 1)

    def test_recall_requires_a_known_mandate(self) -> None:
        book = DelegationBook(RotationRegister())
        with pytest.raises(ConsensusError, match="Unknown mandate"):
            book.recall("NOPE", "ASM-M", 1)

    def test_only_the_sending_assembly_can_recall(self) -> None:
        book = DelegationBook(RotationRegister())
        issue = book.issue_from_resolution(adopted_mandate(), make_pool(6), 1, make_beacon("RECALL"), 1)
        mandate_id = issue.mandates[0].mandate_id
        with pytest.raises(ConsensusError, match="Only the assembly"):
            book.recall(mandate_id, "OTHER", 1)

    def test_recall_revokes_and_starts_the_cooldown(self) -> None:
        rotation = RotationRegister()
        book = DelegationBook(rotation)
        issue = book.issue_from_resolution(adopted_mandate(), make_pool(6), 1, make_beacon("REVOKE"), 1)
        mandate = issue.mandates[0]
        revoked = book.recall(mandate.mandate_id, mandate.assembly_id, 1)
        assert revoked.status is MandateStatus.REVOKED
        assert not rotation.is_drawable(mandate.delegate_id, 2)
        assert rotation.is_drawable(mandate.delegate_id, 3)
        with pytest.raises(ConsensusError, match="no longer active"):
            book.recall(mandate.mandate_id, mandate.assembly_id, 2)

    def test_completion_closes_only_mandates_past_their_term(self) -> None:
        rotation = RotationRegister()
        book = DelegationBook(rotation, max_term_cycles=2)
        issue = book.issue_from_resolution(
            adopted_mandate(), make_pool(6), 1, make_beacon("COMPLETE"), 1, term_cycles=2
        )
        assert book.complete_due(2) == ()
        finished = book.complete_due(3)
        assert len(finished) == len(issue.mandates)
        assert all(mandate.status is MandateStatus.COMPLETED for mandate in finished)
        assert book.complete_due(4) == ()

    def test_revoked_mandate_is_not_completed_again(self) -> None:
        book = DelegationBook(RotationRegister())
        issue = book.issue_from_resolution(adopted_mandate(), make_pool(6), 1, make_beacon("SKIP"), 1)
        revoked_id = issue.mandates[0].mandate_id
        book.recall(revoked_id, issue.mandates[0].assembly_id, 1)
        finished = book.complete_due(5)
        assert revoked_id not in {mandate.mandate_id for mandate in finished}


def case(consent_a: bool = True, consent_b: bool = True, party_a: str = "U-1", party_b: str = "U-2") -> ArbitrationCase:
    return ArbitrationCase(
        case_id="CASE-1",
        summary="Dispute over shared inputs.",
        party_a_id=party_a,
        party_b_id=party_b,
        party_a_consent=consent_a,
        party_b_consent=consent_b,
    )


class TestArbitration:
    def test_both_parties_must_consent(self) -> None:
        with pytest.raises(ConsensusError, match="consent of both parties"):
            ArbitrationPanel(case(consent_b=False), ("P1", "P2", "P3"))

    def test_parties_must_be_distinct(self) -> None:
        with pytest.raises(ConsensusError, match="two distinct parties"):
            ArbitrationPanel(case(party_b="U-1"), ("P1",))

    def test_party_cannot_sit_on_its_own_panel(self) -> None:
        with pytest.raises(ConsensusError, match="own arbitration panel"):
            ArbitrationPanel(case(), ("U-1", "P2"))

    def test_convene_draws_only_impartial_volunteers(self) -> None:
        pool = make_pool(9)
        party = frozenset(citizen.citizen_id for citizen in pool[:3])
        panel_ids, convening = ArbitrationPanel.convene(
            case(), pool, party, seats=3, beacon=make_beacon("PANEL"), cycle=1
        )
        assert len(panel_ids) == 3
        assert not set(panel_ids) & party
        assert convening.panel_ids == panel_ids

    def test_consensus_of_the_panel_issues_an_award(self) -> None:
        panel = ArbitrationPanel(case(), ("P1", "P2", "P3"))
        panel.propose_award("Restitution of the shared inputs.")
        for member in ("P1", "P2", "P3"):
            panel.record(member, Stance.CONSENT)
        resolution, award = panel.conclude()
        assert resolution.state is ResolutionState.ADOPTED
        assert isinstance(award, ArbitralAward)
        assert award.panel_ids == ("P1", "P2", "P3")
        assert award.award_text == "Restitution of the shared inputs."

    def test_objection_returns_the_award_to_the_parties(self) -> None:
        panel = ArbitrationPanel(case(), ("P1", "P2"))
        panel.propose_award("Initial award.")
        panel.record("P1", Stance.OBJECTION)
        panel.record("P2", Stance.CONSENT)
        resolution, award = panel.conclude()
        assert resolution.state is ResolutionState.RETURNED_FOR_AMENDMENT
        assert award is None

    def test_award_is_issued_after_amendment_and_consent(self) -> None:
        panel = ArbitrationPanel(case(), ("P1", "P2"))
        panel.propose_award("Initial award.")
        panel.record("P1", Stance.OBJECTION)
        panel.record("P2", Stance.CONSENT)
        panel.conclude()
        panel.amend("Amended award.")
        panel.record("P1", Stance.CONSENT)
        panel.record("P2", Stance.CONSENT)
        _, award = panel.conclude()
        assert award is not None
        assert award.award_text == "Amended award."

    def test_exempted_panel_issues_no_award(self) -> None:
        panel = ArbitrationPanel(case(), ("P1", "P2"), max_amendment_rounds=1)
        panel.propose_award("Award.")
        panel.record("P1", Stance.OBJECTION)
        panel.record("P2", Stance.CONSENT)
        resolution, award = panel.conclude()
        assert resolution.state is ResolutionState.ADOPTED_WITH_EXEMPTIONS
        assert award is None


class TestCommunalDefence:
    def setup_defence(self) -> CommunalDefence:
        defence = CommunalDefence()
        for citizen in ("V1", "V2", "V3"):
            defence.enrol("UNIT-A", citizen)
        return defence

    def consented(self, scope: Scope, members: tuple[str, ...] = ("V1", "V2"), state: ResolutionState = ResolutionState.ADOPTED) -> Resolution:
        asm = Assembly("ASM-D", "UNIT-A", frozenset(members) | {"X1"})
        asm.open_proposal("DEF", scope, "Defence of the commune.")
        for member in members:
            asm.record_stance("DEF", member, Stance.CONSENT)
        asm.record_stance("DEF", "X1", Stance.STAND_ASIDE)
        resolution = asm.resolve("DEF")
        return replace(resolution, state=state)

    def test_enrol_withdraw_and_list_volunteers(self) -> None:
        defence = self.setup_defence()
        defence.withdraw("UNIT-A", "V3")
        assert defence.volunteers_of("UNIT-A") == ("V1", "V2")
        assert defence.volunteers_of("UNIT-UNKNOWN") == ()
        defence.withdraw("UNIT-UNKNOWN", "V1")

    def test_only_defence_or_mutual_aid_commit_defenders(self) -> None:
        defence = self.setup_defence()
        with pytest.raises(ConsensusError, match="Only defence or mutual-aid"):
            defence.commit("UNIT-A", "UNIT-A", self.consented(Scope.AGREEMENT))

    def test_returned_resolution_commits_no_one(self) -> None:
        defence = self.setup_defence()
        with pytest.raises(ConsensusError, match="returned for amendment"):
            defence.commit(
                "UNIT-A", "UNIT-A", self.consented(Scope.DEFENCE, state=ResolutionState.RETURNED_FOR_AMENDMENT)
            )

    def test_defence_protects_only_the_deliberating_unit(self) -> None:
        defence = self.setup_defence()
        with pytest.raises(ConsensusError, match="protects the unit"):
            defence.commit("UNIT-A", "UNIT-B", self.consented(Scope.DEFENCE))

    def test_mutual_aid_is_offered_to_another_unit(self) -> None:
        defence = self.setup_defence()
        with pytest.raises(ConsensusError, match="from one unit to another"):
            defence.commit("UNIT-A", "UNIT-A", self.consented(Scope.MUTUAL_AID))

    def test_nobody_is_compelled(self) -> None:
        defence = self.setup_defence()
        with pytest.raises(ConsensusError, match="nobody is compelled"):
            defence.commit("UNIT-B", "UNIT-A", self.consented(Scope.MUTUAL_AID))

    def test_commitment_lists_only_consenting_volunteers(self) -> None:
        defence = self.setup_defence()
        commitment = defence.commit("UNIT-A", "UNIT-B", self.consented(Scope.MUTUAL_AID))
        assert commitment.defender_ids == ("V1", "V2")
        assert commitment.destination_unit_id == "UNIT-B"
        assert defence.commitments == (commitment,)

    def test_defence_commitment_within_the_same_unit(self) -> None:
        defence = self.setup_defence()
        commitment = defence.commit("UNIT-A", "UNIT-A", self.consented(Scope.DEFENCE))
        assert commitment.scope is Scope.DEFENCE
        assert commitment.commitment_id.startswith("DEF-")
