from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Callable, Mapping, Sequence

from ..charter import PRINCIPLES
from ..economy import (
    ProductiveAssociationLedger,
    DelegateProtectionManager,
    Associate,
    AssociateStatus,
    PriceIndexSeries,
    SurplusDistributionReceipt,
)
from ..federation import (
    Assembly,
    ArbitralAward,
    ArbitrationCase,
    ArbitrationPanel,
    AutonomousUnit,
    CommunalDefence,
    DefenceCommitment,
    DelegateMandate,
    CompetenceBook,
    CompetenceMandate,
    TechnicalOpinion,
    DelegationBook,
    FederationNetwork,
    MandateIssue,
    Resolution,
    ResolutionState,
    Scope,
    Stance,
    UnitKind,
    agreement_status,
    propose_agreement,
)
from ..federation.assembly import Proposal
from ..federation.refusals import ConsensusError, DomainRefusal
from ..knowledge import (
    CompressedSparseRowMatrix,
    TechnicalAdvisoryReport,
    OpenLearningRegister,
    ProductionScenario,
    assess_production_scenario,
)
from ..lottery import (
    Citizen,
    CommitRevealEntropyBeacon,
    LotteryAuditProof,
    RotationRegister,
    verify_lottery_proof,
)
from ..i18n.translator import LocalizationCatalog

POPULATION_SIZE: int = 320
AGREEMENT_PROPOSAL_ID: str = "AGR-2026-01"
REGIONAL_FEDERATION_ID: str = "FED-REGIONAL-PARANA"
PRODUCTIVE_ASSOCIATION_ID: str = "ASSOC-METAL-PR"

UNIT_SPECIFICATIONS: tuple[tuple[str, str, UnitKind, str], ...] = (
    ("COM-CURITIBA-BOQUEIRAO", "unit.commune.curitiba_boqueirao", UnitKind.COMMUNE, "CURITIBA-BOQUEIRAO"),
    ("COM-CURITIBA-MATRIZ", "unit.commune.curitiba_matriz", UnitKind.COMMUNE, "CURITIBA-MATRIZ"),
    ("COM-LONDRINA-CENTRO", "unit.commune.londrina_centro", UnitKind.COMMUNE, "LONDRINA-CENTRO"),
    ("COM-SALVADOR-BROTAS", "unit.commune.salvador_brotas", UnitKind.COMMUNE, "SALVADOR-BROTAS"),
    (PRODUCTIVE_ASSOCIATION_ID, "unit.productive_association.metal", UnitKind.PRODUCTIVE_ASSOCIATION, "METAL-PR"),
)

FEDERATION_SPECIFICATIONS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "FED-REGIONAL-PARANA",
        "federation.regional.parana",
        ("COM-CURITIBA-BOQUEIRAO", "COM-CURITIBA-MATRIZ", "COM-LONDRINA-CENTRO", PRODUCTIVE_ASSOCIATION_ID),
    ),
    ("FED-NACIONAL", "federation.national", ("FED-REGIONAL-PARANA", "COM-SALVADOR-BROTAS")),
)

ASSEMBLY_SIZE: int = 6
VOLUNTEER_MODULUS: int = 3
ASSOCIATE_COUNT: int = 8

SECTOR_KEYS: tuple[str, ...] = (
    "sector.public_education",
    "sector.public_health",
    "sector.industry_inputs",
    "sector.energy_infrastructure",
)


@dataclass(frozen=True)
class LogEntry:
    message_key: str
    parameters: tuple[tuple[str, str], ...] = ()
    is_refusal: bool = False

    def render(self, translator: LocalizationCatalog) -> str:
        return translator.translate(self.message_key, **dict(self.parameters))


def _params(**values: object) -> tuple[tuple[str, str], ...]:
    return tuple((key, str(value)) for key, value in values.items())


def _stances(
    member_ids: Sequence[str],
    objectors: Sequence[str] = (),
    reservations: Sequence[str] = (),
    stand_aside: Sequence[str] = (),
) -> dict[str, Stance]:
    stances: dict[str, Stance] = {}
    for member_id in member_ids:
        if member_id in objectors:
            stances[member_id] = Stance.OBJECTION
        elif member_id in reservations:
            stances[member_id] = Stance.RESERVATION
        elif member_id in stand_aside:
            stances[member_id] = Stance.STAND_ASIDE
        else:
            stances[member_id] = Stance.CONSENT
    return stances


def run_deliberation(
    assembly: Assembly,
    proposal_id: str,
    scope: Scope,
    text: str,
    rounds: Sequence[Mapping[str, Stance]],
    amendments: Sequence[str] = (),
) -> Resolution:
    assembly.open_proposal(proposal_id, scope, text)
    return drive_deliberation(assembly, proposal_id, rounds, amendments)


def drive_deliberation(
    assembly: Assembly,
    proposal_id: str,
    rounds: Sequence[Mapping[str, Stance]],
    amendments: Sequence[str] = (),
) -> Resolution:
    for round_index, stance_round in enumerate(rounds):
        for member_id, stance in stance_round.items():
            assembly.record_stance(proposal_id, member_id, stance)
        resolution = assembly.resolve(proposal_id)
        if resolution.state is not ResolutionState.RETURNED_FOR_AMENDMENT:
            return resolution
        if round_index >= len(amendments):
            raise ConsensusError(f"No amendment supplied for returned proposal '{proposal_id}'.")
        assembly.amend(proposal_id, amendments[round_index])
    raise ConsensusError(f"Deliberation on '{proposal_id}' ended without resolution.")


def _demo_beacon(scope_id: str, cycle: int) -> CommitRevealEntropyBeacon:
    beacon = CommitRevealEntropyBeacon(minimum_sources=3)
    sources = (
        ("PUBLIC-AUDIT-NORTH", f"north-{scope_id}-c{cycle}", f"n1-{cycle}"),
        ("UNIVERSITY-NODE", f"univ-{scope_id}-c{cycle}", f"n2-{cycle}"),
        ("LABOUR-OBSERVATORY", f"obs-{scope_id}-c{cycle}", f"n3-{cycle}"),
    )
    for source_id, secret_seed, nonce in sources:
        beacon.publish_commitment(source_id, CommitRevealEntropyBeacon.create_commitment(secret_seed, nonce))
    beacon.lock_commitments()
    for source_id, secret_seed, nonce in sources:
        beacon.reveal_seed(source_id, secret_seed, nonce)
    return beacon


@dataclass
class FederationWorkspace:
    seed: int = 42
    cycle: int = 1
    population: tuple[Citizen, ...] = ()
    unit_members: dict[str, tuple[str, ...]] = field(default_factory=dict)
    incomes_by_citizen: dict[str, Decimal] = field(default_factory=dict)
    network: FederationNetwork = field(default_factory=FederationNetwork)
    assemblies: dict[str, Assembly] = field(default_factory=dict)
    rotation: RotationRegister = field(default_factory=lambda: RotationRegister(cooldown_cycles=1))
    competence: CompetenceBook = field(default_factory=CompetenceBook)
    delegation: DelegationBook = field(default_factory=lambda: DelegationBook(RotationRegister(1)))
    defence: CommunalDefence = field(default_factory=CommunalDefence)
    ledger: ProductiveAssociationLedger = field(
        default_factory=lambda: ProductiveAssociationLedger(
            association_id=PRODUCTIVE_ASSOCIATION_ID, name="ASSOC-METAL-PR", sector_code="METAL"
        )
    )
    protection: DelegateProtectionManager | None = None
    price_index: PriceIndexSeries = field(default_factory=PriceIndexSeries)
    learning: OpenLearningRegister = field(default_factory=OpenLearningRegister)
    log: list[LogEntry] = field(default_factory=list)
    mandate_issues: list[MandateIssue] = field(default_factory=list)
    awards: list[ArbitralAward] = field(default_factory=list)
    commitments: list[DefenceCommitment] = field(default_factory=list)
    proofs: dict[str, LotteryAuditProof] = field(default_factory=dict)
    last_receipt: SurplusDistributionReceipt | None = None
    agreement_results: dict[str, Resolution | None] = field(default_factory=dict)
    last_consequence: TechnicalAdvisoryReport | None = None

    @classmethod
    def bootstrap(cls, seed: int = 42) -> FederationWorkspace:
        workspace = cls(seed=seed)
        workspace._generate_population()
        workspace._build_network()
        workspace._build_productive_association()
        workspace.protection = DelegateProtectionManager({PRODUCTIVE_ASSOCIATION_ID: workspace.ledger})
        return workspace

    def members_of(self, unit_id: str) -> tuple[Citizen, ...]:
        member_ids = set(self.unit_members[unit_id])
        return tuple(citizen for citizen in self.population if citizen.citizen_id in member_ids)

    def volunteers_of(self, unit_id: str) -> list[Citizen]:
        return [
            citizen
            for index, citizen in enumerate(self.members_of(unit_id))
            if index % VOLUNTEER_MODULUS != 0
        ]

    def assembly_member_ids(self, unit_id: str) -> tuple[str, ...]:
        return tuple(citizen.citizen_id for citizen in self.members_of(unit_id)[:ASSEMBLY_SIZE])

    def record(self, message_key: str, *, is_refusal: bool = False, **parameters: object) -> None:
        self.log.append(LogEntry(message_key, _params(**parameters), is_refusal))

    def _generate_population(self) -> None:
        given_names = (
            "Helena", "Mateus", "Beatriz", "Rafael", "Camila", "Lucas", "Mariana", "Gabriel",
            "Larissa", "Thiago", "Fernanda", "Bruno", "Juliana", "Diego", "Aline", "Rodrigo",
        )
        family_names = (
            "Almeida", "Ferreira", "Nascimento", "Cavalcanti", "Oliveira", "Ribeiro", "Cardoso",
            "Moreira", "Teixeira", "Barbosa", "Carvalho", "Monteiro", "Mendes", "Araujo",
            "Santana", "Correia", "Rocha", "Pinto", "Freitas", "Gomes",
        )
        strata = ("INDUSTRY", "HEALTH_EDUCATION", "LOGISTICS_SERVICES", "SCIENCE_ENGINEERING")
        citizens: list[Citizen] = []
        for index in range(1, POPULATION_SIZE + 1):
            if index <= 100:
                unit_id = "COM-CURITIBA-BOQUEIRAO"
            elif index <= 200:
                unit_id = "COM-CURITIBA-MATRIZ"
            elif index <= 260:
                unit_id = "COM-LONDRINA-CENTRO"
            else:
                unit_id = "COM-SALVADOR-BROTAS"
            given = given_names[(index - 1) % len(given_names)]
            surname = family_names[((index - 1) * 7) % len(family_names)]
            citizen_id = f"CID-{index:04d}"
            citizens.append(
                Citizen(
                    citizen_id=citizen_id,
                    full_name=f"{given} {surname}",
                    unit_id=unit_id,
                    stratum_key=strata[index % len(strata)],
                )
            )
            self.incomes_by_citizen[citizen_id] = Decimal("4200.00") + Decimal((index % 7) * 350)
        self.population = tuple(citizens)

    def _build_network(self) -> None:
        for unit_id, name, kind, _ in UNIT_SPECIFICATIONS:
            if kind is UnitKind.PRODUCTIVE_ASSOCIATION:
                members = tuple(citizen.citizen_id for citizen in self.population[:ASSOCIATE_COUNT])
            else:
                members = tuple(citizen.citizen_id for citizen in self.population if citizen.unit_id == unit_id)
            self.unit_members[unit_id] = members
            for volunteer in self.volunteers_of(unit_id):
                self.defence.enrol(unit_id, volunteer.citizen_id)
            self.network.register_unit(AutonomousUnit(unit_id=unit_id, name=name, kind=kind, member_ids=members))
            self.assemblies[unit_id] = Assembly(
                assembly_id=f"ASSEMBLY|{unit_id}",
                unit_id=unit_id,
                member_ids=frozenset(self.assembly_member_ids(unit_id) if kind is UnitKind.COMMUNE
                                     else tuple(c.citizen_id for c in self.population[:ASSEMBLY_SIZE])),
            )
        for federation_id, name, adherents in FEDERATION_SPECIFICATIONS:
            self.network.register_federation(federation_id, name)
            for adherent_id in adherents:
                self.network.adhere(adherent_id, federation_id)

    def _build_productive_association(self) -> None:
        for citizen in self.population[:ASSOCIATE_COUNT]:
            self.ledger.admit_member(
                Associate(
                    member_id=citizen.citizen_id,
                    full_name=citizen.full_name,
                    monthly_base_pay=self.incomes_by_citizen[citizen.citizen_id],
                    active_days_in_period=30,
                )
            )

    def deliberate_agreement(self, federation_id: str, proposal_id: str, text: str) -> dict[str, Resolution | None]:
        opened = propose_agreement(self.network, self.assemblies, federation_id, proposal_id, text)
        self.record("log.agreement_opened", federation=federation_id, units=len(opened))
        script: dict[str, tuple[Sequence[Mapping[str, Stance]], tuple[str, ...]]] = {}
        for unit_id in opened:
            members = tuple(sorted(self.assemblies[unit_id].member_ids))
            script[unit_id] = self._agreement_script(unit_id, members)
        for unit_id, (rounds, amendments) in script.items():
            resolution = drive_deliberation(self.assemblies[unit_id], proposal_id, rounds, amendments)
            self.record(
                "log.unit_resolution",
                unit=unit_id,
                state=resolution.state.value,
                exempt=len(resolution.exempt_member_ids),
            )
        statuses = agreement_status(self.network, self.assemblies, federation_id, proposal_id)
        self.agreement_results = dict(statuses)
        return dict(statuses)

    def _agreement_script(
        self, unit_id: str, members: tuple[str, ...]
    ) -> tuple[Sequence[Mapping[str, Stance]], tuple[str, ...]]:
        amended = "Acordo revisado: cada unidade decide por consenso e pode retirar-se sem penalidade."
        scripts: dict[str, tuple[Sequence[Mapping[str, Stance]], tuple[str, ...]]] = {
            "COM-CURITIBA-BOQUEIRAO": ([_stances(members, objectors=[members[0]]), _stances(members)], (amended,)),
            "COM-LONDRINA-CENTRO": (
                [_stances(members, objectors=[members[1]])] * 3,
                (amended, amended),
            ),
            PRODUCTIVE_ASSOCIATION_ID: ([_stances(members, reservations=[members[2]])], ()),
            "COM-CURITIBA-MATRIZ": ([_stances(members, stand_aside=[members[3]])], ()),
        }
        return scripts.get(unit_id, ([_stances(members)], ()))

    def draw_delegates(self, unit_id: str, seats: int, term_cycles: int = 1) -> MandateIssue:
        assembly = self.assemblies[unit_id]
        instructions = (
            "Relatar à federação o estado do plano da unidade.\n"
            "Não firmar compromissos sem consulta à assembleia que o enviou."
        )
        proposal_id = f"MANDATE-{unit_id}-C{self.cycle}"
        members = assembly.member_ids
        resolution = run_deliberation(
            assembly, proposal_id, Scope.MANDATE, instructions, [_stances(sorted(members))]
        )
        beacon = _demo_beacon(f"MANDATE|{unit_id}", self.cycle)
        issue = self.delegation.issue_from_resolution(
            resolution, self.volunteers_of(unit_id), seats, beacon, self.cycle, term_cycles
        )
        self.proofs[proposal_id] = issue.proof
        self.mandate_issues.append(issue)
        self.record("log.mandate_drawn", unit=unit_id, seats=seats, proof=verify_lottery_proof(
            self.volunteers_of(unit_id), issue.proof))
        if unit_id == PRODUCTIVE_ASSOCIATION_ID:
            for mandate in issue.mandates:
                self._suspend_associate(mandate)
        return issue

    def _suspend_associate(self, mandate: DelegateMandate) -> None:
        self._protection().suspend_for_mandate(
            member_id=mandate.delegate_id,
            mandate_id=mandate.mandate_id,
            employer_id=PRODUCTIVE_ASSOCIATION_ID,
            prior_civilian_monthly_income=self.incomes_by_citizen[mandate.delegate_id],
            entry_price_index=self.price_index.current_index,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 1) + timedelta(days=364),
        )
        self.record("log.delegate_suspended", member=mandate.delegate_id)

    def _protection(self) -> DelegateProtectionManager:
        if self.protection is None:
            raise ConsensusError("Delegate protection is not initialised; bootstrap the workspace first.")
        return self.protection

    def entrust_competence(
        self,
        unit_id: str,
        expert_id: str,
        task_id: str,
        field_of_competence: str,
        participant_ids: Sequence[str],
    ) -> CompetenceMandate:
        assembly = self.assemblies[unit_id]
        proposal_id = f"COMPETENCE-{task_id}-C{self.cycle}"
        text = (
            f"Confiar a '{expert_id}' o parecer técnico da tarefa '{task_id}' em '{field_of_competence}'. "
            "Revogável pela assembleia a qualquer momento. O parecer é ouvido pelos participantes e não obriga "
            "ninguém; o direito de crítica e de controle permanece reservado à assembleia."
        )
        resolution = run_deliberation(
            assembly, proposal_id, Scope.COMPETENCE, text, [_stances(sorted(assembly.member_ids))]
        )
        mandate = self.competence.entrust(
            resolution, expert_id, field_of_competence, task_id, tuple(participant_ids), self.cycle
        )
        self.record(
            "log.competence_entrusted",
            expert=expert_id,
            task=task_id,
            participants=len(participant_ids),
        )
        return mandate

    def give_technical_opinion(
        self, mandate_id: str, opinion: str, addressed_to: Sequence[str]
    ) -> TechnicalOpinion:
        issued = self.competence.give_opinion(mandate_id, opinion, tuple(addressed_to))
        self.record("log.technical_opinion", expert=issued.expert_id, task=issued.task_id, count=len(addressed_to))
        return issued

    def critique_competence(self, mandate_id: str, critique_text: str) -> CompetenceMandate:
        mandate = self.competence.critique(mandate_id, critique_text)
        self.record("log.competence_critiqued", task=mandate.task_id)
        return mandate

    def recall_competence(self, mandate_id: str, by_assembly_id: str) -> CompetenceMandate:
        revoked = self.competence.recall(mandate_id, by_assembly_id, self.cycle)
        self.record("log.competence_recalled", expert=revoked.expert_id, task=revoked.task_id)
        return revoked

    def recall(self, mandate: DelegateMandate, by_assembly_id: str) -> DelegateMandate:
        revoked = self.delegation.recall(mandate.mandate_id, by_assembly_id, self.cycle)
        self.record("log.mandate_recalled", delegate=revoked.delegate_id, assembly=by_assembly_id)
        return revoked

    def close_cycle(self) -> tuple[DelegateMandate, ...]:
        finished = self.delegation.complete_due(self.cycle + 1)
        for mandate in finished:
            self.record("log.mandate_completed", delegate=mandate.delegate_id, unit=mandate.assembly_id)
            if mandate.delegate_id in self.ledger.members:
                self._reinstate(mandate)
        self.cycle += 1
        return finished

    def _reinstate(self, mandate: DelegateMandate) -> None:
        self._protection().conclude_and_reinstate(
            member_id=mandate.delegate_id,
            return_date=date(2026, 1, 1) + timedelta(days=365),
            current_price_index=self.price_index.current_index,
        )
        self.record("log.delegate_reinstated", member=mandate.delegate_id)

    def arbitrate(self, case: ArbitrationCase, objector_index: int | None = None) -> ArbitralAward:
        party_members = frozenset(
            citizen.citizen_id
            for unit_id in (case.party_a_id, case.party_b_id)
            for citizen in self.members_of(unit_id)
        )
        pool = [
            citizen
            for unit_id in ("COM-CURITIBA-MATRIZ", "COM-CURITIBA-BOQUEIRAO")
            for citizen in self.volunteers_of(unit_id)
        ]
        beacon = _demo_beacon(f"ARBITRATION|{case.case_id}", self.cycle)
        panel_ids, convening = ArbitrationPanel.convene(
            case, pool, party_members, seats=3, beacon=beacon, cycle=self.cycle
        )
        self.proofs[f"ARBITRATION-{case.case_id}"] = convening.proof
        panel = ArbitrationPanel(case, panel_ids)
        panel.propose_award(f"Laudo do caso {case.case_id}: restituição acordada entre as partes.")
        if objector_index is not None:
            for member_id in panel_ids:
                panel.record(member_id, Stance.CONSENT)
            panel.record(panel_ids[objector_index], Stance.OBJECTION)
            panel.conclude()
            panel.amend("Laudo revisado: restituição proporcional ao dano comprovado.")
        for member_id in panel_ids:
            panel.record(member_id, Stance.CONSENT)
        _, award = panel.conclude()
        assert award is not None
        self.awards.append(award)
        self.record("log.award_issued", case=case.case_id, panel=len(panel_ids))
        return award

    def commit_defence(self, helper_unit_id: str, destination_unit_id: str, scope: Scope) -> DefenceCommitment:
        assembly = self.assemblies[helper_unit_id]
        proposal_id = f"{scope.value}-{helper_unit_id}-{destination_unit_id}-C{self.cycle}"
        text = (
            "Defesa comunal de voluntários, sem exército permanente nem posto de comando."
            if scope is Scope.DEFENCE
            else "Ajuda mútua de voluntários entre comunas, por consentimento."
        )
        resolution = run_deliberation(
            assembly, proposal_id, scope, text, [_stances(sorted(assembly.member_ids))]
        )
        commitment = self.defence.commit(helper_unit_id, destination_unit_id, resolution)
        self.commitments.append(commitment)
        self.record("log.defence_committed", helper=helper_unit_id, destination=destination_unit_id, count=len(commitment.defender_ids))
        return commitment

    def analyse_plan(self, scenario_id: str, budget_shares: Sequence[float]) -> TechnicalAdvisoryReport:
        matrix = CompressedSparseRowMatrix.from_dense(
            [
                [0.04, 0.02, 0.03, 0.02],
                [0.01, 0.06, 0.02, 0.01],
                [0.12, 0.18, 0.22, 0.20],
                [0.08, 0.10, 0.16, 0.15],
            ]
        )
        scenario = ProductionScenario(
            scenario_id=scenario_id,
            final_demand=(180.0, 210.0, 240.0, 150.0),
            budget_shares_pct=tuple(zip(SECTOR_KEYS, (float(share) for share in budget_shares))),
        )
        report = assess_production_scenario(
            technical_matrix=matrix,
            direct_labour_vector=(0.55, 0.60, 0.35, 0.30),
            sector_keys=SECTOR_KEYS,
            capacity_ceiling=(260.0, 260.0, 520.0, 420.0),
            carbon_intensity=(0.12, 0.15, 0.45, 0.38),
            carbon_budget_megatons=450.0,
            scenario=scenario,
        )
        self.last_consequence = report
        self.record(
            "log.consequence_report",
            scenario=scenario_id,
            capacity=report.is_capacity_feasible,
            carbon=report.within_carbon_budget,
        )
        return report

    def distribute_surplus(self, period_label: str) -> SurplusDistributionReceipt:
        receipt = self.ledger.distribute_period_surplus(
            period_label=period_label,
            period_total_days=30,
            gross_revenue=Decimal("185000.00"),
            audited_material_costs=Decimal("92000.00"),
            physical_depreciation_reserve=Decimal("9000.00"),
            macro_social_contribution=Decimal("7000.00"),
            capital_endowment_equalisation_charge=Decimal("4000.00"),
        )
        self.last_receipt = receipt
        self.record("log.surplus_distributed", members=receipt.eligible_member_count, share=receipt.equal_full_share_per_member)
        return receipt

    def record_learning(self, citizen_id: str, module: str) -> None:
        self.learning.record(citizen_id, module, date(2026, 6, 1))
        self.record("log.learning_recorded", citizen=citizen_id, module=module)

    def run_refusal_checks(self, competence_mandate_id: str) -> None:
        assembly = self.assemblies["COM-CURITIBA-MATRIZ"]
        attempts: tuple[Callable[[], object], ...] = (
            lambda: assembly.count_votes(AGREEMENT_PROPOSAL_ID),
            lambda: self.network.command("FED-NACIONAL", "COM-SALVADOR-BROTAS", "adotar orçamento"),
            lambda: self.competence.give_opinion(competence_mandate_id, "opinar sobre a obra vizinha", ("CID-9999",)),
        )
        for attempt in attempts:
            try:
                attempt()
            except DomainRefusal as refusal:
                self.log.append(LogEntry(refusal.message_key, tuple(refusal.parameters.items()), True))

def run_demonstration(seed: int = 42) -> FederationWorkspace:
    workspace = FederationWorkspace.bootstrap(seed)
    workspace.deliberate_agreement(REGIONAL_FEDERATION_ID, AGREEMENT_PROPOSAL_ID, "Acordo regional de cooperação federada.")
    issue = workspace.draw_delegates("COM-CURITIBA-MATRIZ", seats=2)
    workspace.draw_delegates(PRODUCTIVE_ASSOCIATION_ID, seats=1)
    workspace.recall(issue.mandates[0], "ASSEMBLY|COM-CURITIBA-MATRIZ")
    workspace.close_cycle()
    workspace.record_learning(workspace.population[0].citizen_id, "LOGIC")
    workspace.arbitrate(
        ArbitrationCase(
            case_id="CASO-001",
            summary="Disputa sobre entrega de insumos entre comunas.",
            party_a_id="COM-CURITIBA-BOQUEIRAO",
            party_b_id="COM-LONDRINA-CENTRO",
            party_a_consent=True,
            party_b_consent=True,
        ),
        objector_index=0,
    )
    engineer = workspace.assembly_member_ids("COM-CURITIBA-MATRIZ")[0]
    crew = tuple(citizen.citizen_id for citizen in workspace.members_of("COM-CURITIBA-MATRIZ")[:5])
    competence = workspace.entrust_competence("COM-CURITIBA-MATRIZ", engineer, "OBRA-SANEAMENTO-01", "ENGENHARIA-CIVIL", crew)
    workspace.give_technical_opinion(competence.mandate_id, "Dimensionar a canalização antes da escavação.", crew[:3])
    workspace.critique_competence(competence.mandate_id, "A assembleia pede prazo para consulta antes da escavação.")
    workspace.commit_defence("COM-CURITIBA-MATRIZ", "COM-CURITIBA-MATRIZ", Scope.DEFENCE)
    workspace.commit_defence("COM-CURITIBA-MATRIZ", "COM-LONDRINA-CENTRO", Scope.MUTUAL_AID)
    workspace.analyse_plan("PLANO-BASE", (25.0, 25.0, 25.0, 25.0))
    workspace.distribute_surplus("2026-06")
    workspace.run_refusal_checks(competence.mandate_id)
    return workspace
