from __future__ import annotations

import pytest

from cibersoc.application import FederationWorkspace, drive_deliberation, run_deliberation

from cibersoc.federation import (
    Assembly,
    AuthorityRefusedError,
    CompetenceBook,
    CompetenceStatus,
    ConsensusError,
    Resolution,
    ResolutionState,
    Scope,
    Stance,
)

MEMBERS = frozenset({"M1", "M2", "M3"})
CREW = ("M2", "M3")
COMMUNE_MATRIZ_ID = "COM-CURITIBA-MATRIZ"


def adopted(proposal_id: str, scope: Scope = Scope.COMPETENCE) -> Resolution:
    assembly = Assembly(assembly_id="ASM-C", unit_id="UNIT-C", member_ids=MEMBERS)
    consent = {member: Stance.CONSENT for member in MEMBERS}
    return run_deliberation(assembly, proposal_id, scope, "Texto.", [consent])


def book_with_mandate(term: int = 1) -> tuple[CompetenceBook, str]:
    book = CompetenceBook(max_term_cycles=2)
    mandate = book.entrust(adopted("P-1"), "M1", "ENGENHARIA", "OBRA-A", CREW, cycle=4, term_cycles=term)
    return book, mandate.mandate_id


class TestCompetenceBookConstruction:
    def test_term_limit_must_be_at_least_one_cycle(self) -> None:
        with pytest.raises(ValueError, match="at least one cycle"):
            CompetenceBook(max_term_cycles=0)

    def test_empty_book_has_no_mandates(self) -> None:
        assert CompetenceBook().mandates == ()


class TestEntrust:
    def test_entrusted_mandate_records_its_basis_and_term(self) -> None:
        resolution = adopted("P-1")
        book = CompetenceBook(max_term_cycles=2)
        mandate = book.entrust(resolution, "M1", "ENGENHARIA", "OBRA-A", CREW, cycle=4, term_cycles=2)
        assert mandate.mandate_id == f"{resolution.resolution_hash[:12]}-OBRA-A"
        assert mandate.status is CompetenceStatus.ACTIVE
        assert (mandate.start_cycle, mandate.end_cycle) == (4, 5)
        assert mandate.basis_resolution_hash == resolution.resolution_hash
        assert mandate.participant_ids == CREW
        assert book.mandates == (mandate,)

    def test_mandates_are_listed_in_identifier_order(self) -> None:
        book = CompetenceBook()
        book.entrust(adopted("P-1"), "M1", "ENGENHARIA", "OBRA-B", CREW, cycle=1)
        book.entrust(adopted("P-2"), "M1", "ENGENHARIA", "OBRA-A", CREW, cycle=1)
        assert [m.task_id for m in book.mandates] == sorted(m.task_id for m in book.mandates)

    def test_only_an_adopted_resolution_entrusts_competence(self) -> None:
        assembly = Assembly(assembly_id="ASM-C", unit_id="UNIT-C", member_ids=MEMBERS, max_amendment_rounds=1)
        assembly.open_proposal("P-X", Scope.COMPETENCE, "Texto.")
        objecting = {"M1": Stance.OBJECTION, "M2": Stance.CONSENT, "M3": Stance.CONSENT}
        resolution = drive_deliberation(assembly, "P-X", [objecting, objecting], ["Revisado."])
        assert resolution.state is ResolutionState.ADOPTED_WITH_EXEMPTIONS
        with pytest.raises(ConsensusError, match="full consensus"):
            CompetenceBook().entrust(resolution, "M2", "ENGENHARIA", "OBRA-A", CREW, cycle=1)

    def test_only_a_competence_instrument_entrusts_competence(self) -> None:
        with pytest.raises(ConsensusError, match="not a competence instrument"):
            CompetenceBook().entrust(adopted("P-1", Scope.AGREEMENT), "M1", "ENG", "OBRA-A", CREW, cycle=1)

    def test_expert_must_belong_to_the_entrusting_assembly(self) -> None:
        with pytest.raises(ConsensusError, match="is not a member"):
            CompetenceBook().entrust(adopted("P-1"), "ESTRANHO", "ENG", "OBRA-A", CREW, cycle=1)

    @pytest.mark.parametrize("term", [0, 3])
    def test_term_must_lie_within_the_limit(self, term: int) -> None:
        with pytest.raises(ConsensusError, match="Competence term must be between 1 and 2"):
            CompetenceBook(max_term_cycles=2).entrust(adopted("P-1"), "M1", "ENG", "OBRA-A", CREW, 1, term)

    def test_task_must_name_its_participants(self) -> None:
        with pytest.raises(ConsensusError, match="must name the participants"):
            CompetenceBook().entrust(adopted("P-1"), "M1", "ENG", "OBRA-A", (), cycle=1)

    def test_a_task_has_only_one_active_opinion(self) -> None:
        book, _ = book_with_mandate()
        with pytest.raises(ConsensusError, match="already has an active technical opinion"):
            book.entrust(adopted("P-2"), "M1", "ENG", "OBRA-A", CREW, cycle=4)

    def test_a_finished_task_may_receive_a_new_opinion(self) -> None:
        book, _ = book_with_mandate(term=1)
        book.complete_due(cycle=6)
        mandate = book.entrust(adopted("P-2"), "M1", "ENG", "OBRA-A", CREW, cycle=7)
        assert mandate.status is CompetenceStatus.ACTIVE


class TestGiveOpinion:
    def test_opinion_addressed_to_participants_is_issued(self) -> None:
        book, mandate_id = book_with_mandate()
        issued = book.give_opinion(mandate_id, "Dimensionar a canalização.", ("M2",))
        assert (issued.expert_id, issued.task_id, issued.addressed_to) == ("M1", "OBRA-A", ("M2",))

    def test_opinion_to_a_non_participant_is_refused(self) -> None:
        book, mandate_id = book_with_mandate()
        with pytest.raises(AuthorityRefusedError) as refusal:
            book.give_opinion(mandate_id, "Opinar sobre a obra vizinha.", ("M2", "ESTRANHO"))
        assert refusal.value.message_key == "refusal.competence_overreach"
        assert refusal.value.parameters == {"expert": "M1", "task": "OBRA-A", "outside": "ESTRANHO"}

    def test_unknown_mandate_is_refused(self) -> None:
        book, _ = book_with_mandate()
        with pytest.raises(ConsensusError, match="Unknown competence mandate"):
            book.give_opinion("NAO-EXISTE", "x", ("M2",))

    def test_inactive_mandate_is_refused(self) -> None:
        book, mandate_id = book_with_mandate()
        book.recall(mandate_id, "ASM-C", cycle=5)
        with pytest.raises(ConsensusError, match="no longer active"):
            book.give_opinion(mandate_id, "x", ("M2",))


class TestCritiqueRecallComplete:
    def test_critique_is_kept_with_the_mandate(self) -> None:
        book, mandate_id = book_with_mandate()
        updated = book.critique(mandate_id, "Pede-se prazo para consulta.")
        assert updated.critiques == ("Pede-se prazo para consulta.",)
        assert book.mandates[0].critiques == updated.critiques

    def test_critique_of_an_inactive_mandate_is_refused(self) -> None:
        book, mandate_id = book_with_mandate()
        book.complete_due(cycle=9)
        with pytest.raises(ConsensusError, match="no longer active"):
            book.critique(mandate_id, "tarde demais")

    def test_only_the_entrusting_assembly_recalls(self) -> None:
        book, mandate_id = book_with_mandate()
        with pytest.raises(ConsensusError, match="Only the assembly"):
            book.recall(mandate_id, "ASM-OUTRA", cycle=5)
        revoked = book.recall(mandate_id, "ASM-C", cycle=5)
        assert revoked.status is CompetenceStatus.RECALLED
        assert revoked.end_cycle == 5

    def test_due_mandates_complete_and_others_remain(self) -> None:
        book = CompetenceBook(max_term_cycles=2)
        book.entrust(adopted("P-1"), "M1", "ENG", "OBRA-A", CREW, cycle=1, term_cycles=1)
        book.entrust(adopted("P-2"), "M1", "ENG", "OBRA-B", CREW, cycle=1, term_cycles=2)
        finished = book.complete_due(cycle=2)
        assert [m.task_id for m in finished] == ["OBRA-A"]
        assert {m.task_id: m.status for m in book.mandates} == {
            "OBRA-A": CompetenceStatus.COMPLETED,
            "OBRA-B": CompetenceStatus.ACTIVE,
        }
        assert book.complete_due(cycle=2) == ()


class TestWorkspaceCompetence:
    def test_entrustment_is_deliberated_and_logged(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        expert = workspace.assembly_member_ids(COMMUNE_MATRIZ_ID)[0]
        crew = tuple(c.citizen_id for c in workspace.members_of(COMMUNE_MATRIZ_ID)[:2])
        mandate = workspace.entrust_competence(COMMUNE_MATRIZ_ID, expert, "OBRA-W", "ENGENHARIA", crew)
        assert mandate.status is CompetenceStatus.ACTIVE
        assert workspace.log[-1].message_key == "log.competence_entrusted"

    def test_opinion_critique_and_recall_are_logged(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        expert = workspace.assembly_member_ids(COMMUNE_MATRIZ_ID)[0]
        crew = tuple(c.citizen_id for c in workspace.members_of(COMMUNE_MATRIZ_ID)[:2])
        mandate = workspace.entrust_competence(COMMUNE_MATRIZ_ID, expert, "OBRA-W", "ENGENHARIA", crew)
        workspace.give_technical_opinion(mandate.mandate_id, "Dimensionar.", crew[:1])
        assert workspace.log[-1].message_key == "log.technical_opinion"
        workspace.critique_competence(mandate.mandate_id, "Consultar antes.")
        assert workspace.log[-1].message_key == "log.competence_critiqued"
        granting = workspace.assemblies[COMMUNE_MATRIZ_ID].assembly_id
        revoked = workspace.recall_competence(mandate.mandate_id, granting)
        assert revoked.status is CompetenceStatus.RECALLED
        assert workspace.log[-1].message_key == "log.competence_recalled"

    def test_workspace_refuses_overreach_and_foreign_recall(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        expert = workspace.assembly_member_ids(COMMUNE_MATRIZ_ID)[0]
        crew = tuple(c.citizen_id for c in workspace.members_of(COMMUNE_MATRIZ_ID)[:2])
        mandate = workspace.entrust_competence(COMMUNE_MATRIZ_ID, expert, "OBRA-W", "ENGENHARIA", crew)
        with pytest.raises(AuthorityRefusedError):
            workspace.give_technical_opinion(mandate.mandate_id, "Opinar.", ("CID-9999",))
        with pytest.raises(ConsensusError, match="Only the assembly"):
            workspace.recall_competence(mandate.mandate_id, "COM-LONDRINA-CENTRO")
