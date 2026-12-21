from __future__ import annotations

import pytest

from cibersoc.application import (
    PRODUCTIVE_ASSOCIATION_ID,
    FederationWorkspace,
    LogEntry,
    drive_deliberation,
    run_deliberation,
    run_demonstration,
)
from cibersoc.application.workspace import (
    AGREEMENT_PROPOSAL_ID,
    POPULATION_SIZE,
    REGIONAL_FEDERATION_ID,
    UNIT_SPECIFICATIONS,
)
from cibersoc.economy import AssociateStatus
from cibersoc.federation import (
    ArbitrationCase,
    Assembly,
    ConsensusError,
    Resolution,
    ResolutionState,
    Scope,
    Stance,
)
from cibersoc.i18n.translator import LocalizationCatalog, SupportedLocale
from cibersoc.knowledge import InfeasibleScenarioError

COMMUNE_MATRIZ = "COM-CURITIBA-MATRIZ"
COMMUNE_LONDRINA = "COM-LONDRINA-CENTRO"


def case(case_id: str = "CASO-T1", party_a_consent: bool = True) -> ArbitrationCase:
    return ArbitrationCase(
        case_id=case_id,
        summary="Disputa de teste entre comunas.",
        party_a_id="COM-CURITIBA-BOQUEIRAO",
        party_b_id=COMMUNE_LONDRINA,
        party_a_consent=party_a_consent,
        party_b_consent=True,
    )


class TestBootstrap:
    def test_population_and_units_are_built(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        assert len(workspace.population) == POPULATION_SIZE
        assert set(workspace.unit_members) == {unit_id for unit_id, *_ in UNIT_SPECIFICATIONS}
        assert set(workspace.assemblies) == set(workspace.unit_members)
        assert len(workspace.incomes_by_citizen) == POPULATION_SIZE
        assert workspace.protection is not None
        assert workspace.log == []

    def test_association_has_eight_associates_and_a_ledger_entry(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        assert len(workspace.unit_members[PRODUCTIVE_ASSOCIATION_ID]) == 8
        assert set(workspace.ledger.members) == set(workspace.unit_members[PRODUCTIVE_ASSOCIATION_ID])
        assert all(member.status is AssociateStatus.ACTIVE for member in workspace.ledger.members.values())

    def test_members_volunteers_and_assembly_are_derived_from_the_unit(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        members = workspace.members_of(COMMUNE_MATRIZ)
        volunteers = workspace.volunteers_of(COMMUNE_MATRIZ)
        assert len(members) == 100
        assert 0 < len(volunteers) < len(members)
        assert {citizen.citizen_id for citizen in volunteers} <= {citizen.citizen_id for citizen in members}
        assert len(workspace.assembly_member_ids(COMMUNE_MATRIZ)) == 6
        assert len(workspace.assembly_member_ids(PRODUCTIVE_ASSOCIATION_ID)) == 6

    def test_regional_federation_adheres_to_its_units(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        assert workspace.network.federation(REGIONAL_FEDERATION_ID) is not None

    def test_record_appends_entries_and_marks_refusals(self) -> None:
        workspace = FederationWorkspace()
        workspace.record("log.learning_recorded", citizen="CID-1", module="LOGIC")
        workspace.record("refusal.ballot", is_refusal=True, operation="x")
        assert [entry.is_refusal for entry in workspace.log] == [False, True]

    def test_log_entry_renders_its_parameters_in_the_locale(self) -> None:
        entry = LogEntry("log.learning_recorded", (("citizen", "CID-9"), ("module", "LOGIC")))
        catalogue = LocalizationCatalog(initial_locale=SupportedLocale.PORTUGUESE)
        assert "CID-9" in entry.render(catalogue)
        assert "LOGIC" in entry.render(catalogue)


class TestDeliberation:
    def test_agreement_is_opened_and_resolved_in_every_base_unit(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        results = workspace.deliberate_agreement(
            REGIONAL_FEDERATION_ID, AGREEMENT_PROPOSAL_ID, "Acordo regional de teste."
        )
        assert results
        assert workspace.agreement_results == results
        assert all(value is None or isinstance(value, Resolution) for value in results.values())
        assert any(entry.message_key == "log.unit_resolution" for entry in workspace.log)

    def test_run_deliberation_adopts_unanimous_consent(self) -> None:
        assembly = Assembly(assembly_id="ASM-T", unit_id="UNIT-T", member_ids=frozenset({"M1", "M2"}))
        resolution = run_deliberation(
            assembly, "PROP-1", Scope.AGREEMENT, "Texto.", [{"M1": Stance.CONSENT, "M2": Stance.CONSENT}]
        )
        assert resolution.state is ResolutionState.ADOPTED

    def test_drive_returns_when_amendment_resolves_the_objection(self) -> None:
        assembly = Assembly(assembly_id="ASM-T", unit_id="UNIT-T", member_ids=frozenset({"M1", "M2"}))
        assembly.open_proposal("PROP-2", Scope.AGREEMENT, "Texto original.")
        resolution = drive_deliberation(
            assembly,
            "PROP-2",
            [{"M1": Stance.OBJECTION, "M2": Stance.CONSENT}, {"M1": Stance.CONSENT, "M2": Stance.CONSENT}],
            ["Texto revisado."],
        )
        assert resolution.state is ResolutionState.ADOPTED
        assert resolution.text == "Texto revisado."

    def test_objection_without_an_amendment_is_refused(self) -> None:
        assembly = Assembly(assembly_id="ASM-T", unit_id="UNIT-T", member_ids=frozenset({"M1", "M2"}))
        assembly.open_proposal("PROP-3", Scope.AGREEMENT, "Texto.")
        with pytest.raises(ConsensusError, match="No amendment supplied"):
            drive_deliberation(assembly, "PROP-3", [{"M1": Stance.OBJECTION, "M2": Stance.CONSENT}])

    def test_deliberation_that_never_resolves_is_refused(self) -> None:
        assembly = Assembly(assembly_id="ASM-T", unit_id="UNIT-T", member_ids=frozenset({"M1", "M2"}))
        assembly.open_proposal("PROP-4", Scope.AGREEMENT, "Texto.")
        with pytest.raises(ConsensusError, match="ended without resolution"):
            drive_deliberation(
                assembly,
                "PROP-4",
                [{"M1": Stance.OBJECTION, "M2": Stance.CONSENT}],
                ["Texto revisado."],
            )


class TestDelegation:
    def test_commune_mandates_are_drawn_and_logged(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        issue = workspace.draw_delegates(COMMUNE_MATRIZ, seats=2)
        assert len(issue.mandates) == 2
        assert workspace.mandate_issues == [issue]
        assert issue.proof is workspace.proofs[f"MANDATE-{COMMUNE_MATRIZ}-C1"]
        assert any(entry.message_key == "log.mandate_drawn" for entry in workspace.log)

    def test_association_delegate_is_suspended_and_then_reinstated(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        issue = workspace.draw_delegates(PRODUCTIVE_ASSOCIATION_ID, seats=1)
        delegate_id = issue.mandates[0].delegate_id
        assert workspace.ledger.members[delegate_id].status is AssociateStatus.DELEGATED_SUSPENSION
        finished = workspace.close_cycle()
        assert any(mandate.delegate_id == delegate_id for mandate in finished)
        assert workspace.ledger.members[delegate_id].status is AssociateStatus.REINSTATED_PROTECTED
        assert workspace.cycle == 2

    def test_commune_delegate_completes_without_reinstatement(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        issue = workspace.draw_delegates(COMMUNE_MATRIZ, seats=1)
        finished = workspace.close_cycle()
        assert [mandate.mandate_id for mandate in finished] == [mandate.mandate_id for mandate in issue.mandates]
        assert not any(entry.message_key == "log.delegate_reinstated" for entry in workspace.log)

    def test_recall_revokes_the_mandate_and_is_logged(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        issue = workspace.draw_delegates(COMMUNE_MATRIZ, seats=2)
        revoked = workspace.recall(issue.mandates[0], f"ASSEMBLY|{COMMUNE_MATRIZ}")
        assert revoked.mandate_id == issue.mandates[0].mandate_id
        assert any(entry.message_key == "log.mandate_recalled" for entry in workspace.log)

    def test_association_delegation_requires_the_protection_manager(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        workspace.protection = None
        with pytest.raises(ConsensusError, match="not initialised"):
            workspace.draw_delegates(PRODUCTIVE_ASSOCIATION_ID, seats=1)


class TestArbitrationDefenceAndAnalysis:
    def test_unanimous_panel_issues_an_award(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        award = workspace.arbitrate(case("CASO-T1"))
        assert award.case_id == "CASO-T1"
        assert workspace.awards == [award]
        assert workspace.proofs["ARBITRATION-CASO-T1"] is not None
        assert any(entry.message_key == "log.award_issued" for entry in workspace.log)

    def test_objection_is_answered_by_an_amended_award(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        award = workspace.arbitrate(case("CASO-T2"), objector_index=0)
        assert "Laudo revisado" in award.award_text

    def test_arbitration_without_party_consent_is_refused(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        with pytest.raises(ConsensusError, match="prior written consent"):
            workspace.arbitrate(case("CASO-T3", party_a_consent=False))

    def test_defence_commitment_is_recorded_for_both_scopes(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        defence = workspace.commit_defence(COMMUNE_MATRIZ, COMMUNE_MATRIZ, Scope.DEFENCE)
        mutual = workspace.commit_defence(COMMUNE_MATRIZ, COMMUNE_LONDRINA, Scope.MUTUAL_AID)
        assert workspace.commitments == [defence, mutual]
        assert defence.defender_ids
        assert any(entry.message_key == "log.defence_committed" for entry in workspace.log)

    def test_consequence_report_is_kept_and_logged(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        report = workspace.analyse_plan("PLANO-T", (25.0, 25.0, 25.0, 25.0))
        assert workspace.last_consequence is report
        assert report.scenario_id == "PLANO-T"
        assert any(entry.message_key == "log.consequence_report" for entry in workspace.log)

    def test_unbalanced_budget_plan_is_infeasible(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        with pytest.raises(InfeasibleScenarioError, match="100"):
            workspace.analyse_plan("PLANO-X", (10.0, 10.0, 10.0, 10.0))


class TestSurplusLearningAndRefusals:
    def test_surplus_is_distributed_among_the_associates(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        receipt = workspace.distribute_surplus("2026-06")
        assert workspace.last_receipt is receipt
        assert receipt.eligible_member_count == 8
        assert any(entry.message_key == "log.surplus_distributed" for entry in workspace.log)

    def test_learning_is_recorded_for_an_open_module(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        workspace.record_learning(workspace.population[0].citizen_id, "LOGIC")
        assert len(workspace.learning.records) == 1
        assert any(entry.message_key == "log.learning_recorded" for entry in workspace.log)

    def test_unknown_learning_module_is_refused(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        with pytest.raises(ValueError, match="Unknown learning module"):
            workspace.record_learning(workspace.population[0].citizen_id, "ARCHERY")

    def test_ballots_and_commands_are_recorded_as_refusals(self) -> None:
        workspace = FederationWorkspace.bootstrap()
        workspace.deliberate_agreement(REGIONAL_FEDERATION_ID, AGREEMENT_PROPOSAL_ID, "Acordo.")
        expert = workspace.assembly_member_ids(COMMUNE_MATRIZ)[0]
        crew = tuple(citizen.citizen_id for citizen in workspace.members_of(COMMUNE_MATRIZ)[:2])
        competence = workspace.entrust_competence(COMMUNE_MATRIZ, expert, "OBRA-T", "ENGENHARIA-CIVIL", crew)
        workspace.run_refusal_checks(competence.mandate_id)
        refusals = [entry for entry in workspace.log if entry.is_refusal]
        assert {entry.message_key for entry in refusals} == {
            "refusal.ballot",
            "refusal.command",
            "refusal.competence_overreach",
        }
        assert all(entry.render(LocalizationCatalog(initial_locale=SupportedLocale.PORTUGUESE)).startswith("Recusado") for entry in refusals)


class TestDemonstration:
    def test_demonstration_is_reproducible_for_the_same_seed(self) -> None:
        first = run_demonstration(seed=42)
        second = run_demonstration(seed=42)
        assert [(e.message_key, e.parameters, e.is_refusal) for e in first.log] == [
            (e.message_key, e.parameters, e.is_refusal) for e in second.log
        ]

    def test_demonstration_covers_every_stage(self) -> None:
        workspace = run_demonstration()
        keys = {entry.message_key for entry in workspace.log}
        for required in (
            "log.agreement_opened",
            "log.mandate_drawn",
            "log.delegate_suspended",
            "log.mandate_recalled",
            "log.delegate_reinstated",
            "log.award_issued",
            "log.defence_committed",
            "log.consequence_report",
            "log.surplus_distributed",
            "log.learning_recorded",
            "refusal.ballot",
            "refusal.command",
        ):
            assert required in keys
        assert workspace.last_receipt is not None
        assert len(workspace.awards) == 1
