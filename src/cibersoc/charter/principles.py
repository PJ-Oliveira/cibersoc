from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Principle:
    principle_id: str
    source: str
    refused_failure: str
    implemented_by: tuple[str, ...]


PRINCIPLES: tuple[Principle, ...] = (
    Principle(
        principle_id="P01",
        source="Catecismo Revolucionário, art. VII",
        refused_failure="authority_over_others",
        implemented_by=("federation.refusals", "federation.network"),
    ),
    Principle(
        principle_id="P02",
        source="Catecismo Revolucionário, arts. VIII e J",
        refused_failure="top_down_command",
        implemented_by=("federation.network", "federation.agreements"),
    ),
    Principle(
        principle_id="P03",
        source="Catecismo Revolucionário, arts. G, L e N (direito de secessão)",
        refused_failure="compulsory_adhesion",
        implemented_by=("federation.network", "federation.agreements"),
    ),
    Principle(
        principle_id="P04",
        source="Delegados revogáveis, não representantes (Carta de Capa; Catecismo, art. F)",
        refused_failure="representation_without_mandate",
        implemented_by=("federation.mandate", "lottery.rotation"),
    ),
    Principle(
        principle_id="P05",
        source="Sobre o Governo Representativo e o Sufrágio Universal; A Ilusão do Sufrágio Universal",
        refused_failure="voting",
        implemented_by=("federation.assembly", "federation.refusals"),
    ),
    Principle(
        principle_id="P06",
        source="Estatismo e Anarquia: a 'inteligência científica' como nova classe e hierarquia; o governo dos engenheiros do Estado",
        refused_failure="technical_class",
        implemented_by=("federation.competence", "knowledge.consequences", "knowledge.education"),
    ),
    Principle(
        principle_id="P07",
        source="Catecismo Revolucionário, arts. E e N (sem exército permanente nem polícia de Estado)",
        refused_failure="standing_force",
        implemented_by=("federation.defence",),
    ),
    Principle(
        principle_id="P08",
        source="Catecismo Revolucionário, art. E (abolição do judiciário de Estado)",
        refused_failure="coercive_judiciary",
        implemented_by=("federation.arbitration",),
    ),
    Principle(
        principle_id="P09",
        source="Catecismo Revolucionário, art. I e usufruto coletivo do trabalho",
        refused_failure="executive_hierarchy_in_production",
        implemented_by=("economy.productive_association",),
    ),
    Principle(
        principle_id="P10",
        source="Catecismo Revolucionário, art. H.1 (educação pública integral)",
        refused_failure="competence_gate",
        implemented_by=("knowledge.education",),
    ),
    Principle(
        principle_id="P11",
        source="Estatismo e Anarquia: classe privilegiada pelo hábito de comando",
        refused_failure="privilege_of_office",
        implemented_by=("economy.delegate_protection", "lottery.rotation"),
    ),
    Principle(
        principle_id="P12",
        source="Catecismo Revolucionário, arts. H.3, H.4 e I (liberdade de associação e de propaganda)",
        refused_failure="compulsory_association",
        implemented_by=("federation.network",),
    ),
)


def principle_by_id(principle_id: str) -> Principle:
    for principle in PRINCIPLES:
        if principle.principle_id == principle_id:
            return principle
    raise KeyError(f"Unknown principle '{principle_id}'.")
