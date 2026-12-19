from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

from .sparse import CompressedSparseRowMatrix


class InfeasibleScenarioError(ValueError):
    pass


@dataclass(frozen=True)
class ProductionScenario:
    scenario_id: str
    final_demand: tuple[float, ...]
    budget_shares_pct: tuple[tuple[str, float], ...]


@dataclass(frozen=True)
class TechnicalAdvisoryReport:
    scenario_id: str
    sector_keys: tuple[str, ...]
    gross_output: tuple[float, ...]
    embedded_labour_hours: tuple[float, ...]
    labour_shares_pct: tuple[tuple[str, float], ...]
    budget_shares_pct: tuple[tuple[str, float], ...]
    capacity_violations: tuple[str, ...]
    capacity_peak_utilisation: float
    carbon_draw_megatons: float
    carbon_budget_megatons: float
    within_carbon_budget: bool
    harmony_by_sector: tuple[float, ...]

    @property
    def is_capacity_feasible(self) -> bool:
        return not self.capacity_violations


def solve_leontief_gross_output(
    technical_matrix: CompressedSparseRowMatrix,
    final_demand: Sequence[float],
    tolerance: float = 1e-8,
    max_iterations: int = 500,
) -> list[float]:
    dimension = technical_matrix.dimension
    if len(final_demand) != dimension:
        raise ValueError("Dimension of final_demand does not match technical_matrix.")
    if any(not math.isfinite(component) or component < 0.0 for component in final_demand):
        raise InfeasibleScenarioError("Physical final demand must be finite and non-negative.")
    spectral_radius = technical_matrix.estimate_spectral_radius()
    if spectral_radius >= 1.0:
        raise InfeasibleScenarioError(
            f"Economy violates Hawkins-Simon productivity condition: spectral radius "
            f"rho(A) = {spectral_radius:.6f} >= 1."
        )
    gross_output = [float(component) for component in final_demand]
    for _ in range(max_iterations):
        max_relative_change = 0.0
        for row_index in range(dimension):
            updated_value = float(final_demand[row_index])
            for ptr in range(
                technical_matrix.row_pointers[row_index],
                technical_matrix.row_pointers[row_index + 1],
            ):
                updated_value += (
                    technical_matrix.values[ptr]
                    * gross_output[technical_matrix.column_indices[ptr]]
                )
            relative_change = abs(updated_value - gross_output[row_index]) / max(
                1.0, abs(updated_value)
            )
            if relative_change > max_relative_change:
                max_relative_change = relative_change
            gross_output[row_index] = updated_value
        if max_relative_change < tolerance:
            return gross_output
    raise InfeasibleScenarioError("Gauss-Seidel solver failed to converge within max_iterations.")


def embedded_labour_hours(
    technical_matrix: CompressedSparseRowMatrix,
    direct_labour_vector: Sequence[float],
    tolerance: float = 1e-8,
    max_iterations: int = 500,
) -> list[float]:
    dimension = technical_matrix.dimension
    if len(direct_labour_vector) != dimension:
        raise ValueError("Dimension of direct_labour_vector does not match technical_matrix.")
    if any(not math.isfinite(hours) or hours < 0.0 for hours in direct_labour_vector):
        raise ValueError("Direct labour vector must contain finite non-negative values.")
    spectral_radius = technical_matrix.estimate_spectral_radius()
    if spectral_radius >= 1.0:
        raise InfeasibleScenarioError(
            f"Economy violates Hawkins-Simon productivity condition: spectral radius "
            f"rho(A) = {spectral_radius:.6f} >= 1."
        )
    embedded = [float(hours) for hours in direct_labour_vector]
    for _ in range(max_iterations):
        indirect_labour = technical_matrix.multiply_row_vector(embedded)
        next_embedded = [
            float(direct_labour_vector[j]) + indirect_labour[j] for j in range(dimension)
        ]
        max_relative_change = max(
            abs(next_embedded[j] - embedded[j]) / max(1e-9, abs(next_embedded[j]))
            for j in range(dimension)
        )
        embedded = next_embedded
        if max_relative_change < tolerance:
            return embedded
    raise InfeasibleScenarioError("Jacobi embedded-labour solver failed to converge.")


def evaluate_asymmetric_harmony(relative_fulfilment: float) -> float:
    if relative_fulfilment < 0.0:
        return -(relative_fulfilment * relative_fulfilment)
    return math.sqrt(relative_fulfilment)


def _validate_budget_shares(sector_keys: Sequence[str], shares: Sequence[tuple[str, float]]) -> None:
    share_map = dict(shares)
    if set(share_map.keys()) != set(sector_keys) or len(share_map) != len(shares):
        raise ValueError("Budget shares must name every sector exactly once.")
    if any(not math.isfinite(value) or value < 0.0 for value in share_map.values()):
        raise InfeasibleScenarioError("Budget shares must be finite and non-negative.")
    total = sum(share_map.values())
    if abs(total - 100.0) > 1e-4:
        raise InfeasibleScenarioError(f"Budget shares do not add up to 100%: sum = {total:.4f}%.")


def assess_production_scenario(
    technical_matrix: CompressedSparseRowMatrix,
    direct_labour_vector: Sequence[float],
    sector_keys: Sequence[str],
    capacity_ceiling: Sequence[float],
    carbon_intensity: Sequence[float],
    carbon_budget_megatons: float,
    scenario: ProductionScenario,
) -> TechnicalAdvisoryReport:
    dimension = technical_matrix.dimension
    if len(sector_keys) != dimension or len(set(sector_keys)) != dimension:
        raise ValueError("sector_keys must contain unique labels matching the technical matrix.")
    if len(capacity_ceiling) != dimension or len(carbon_intensity) != dimension:
        raise ValueError("Capacity and carbon vectors must match the technical matrix dimension.")
    if any(not math.isfinite(ceiling) or ceiling <= 0.0 for ceiling in capacity_ceiling):
        raise InfeasibleScenarioError("Installed capacity ceilings must be finite and strictly positive.")
    if len(scenario.final_demand) != dimension:
        raise ValueError("Scenario final demand must match the technical matrix dimension.")
    if carbon_budget_megatons <= 0.0 or not math.isfinite(carbon_budget_megatons):
        raise InfeasibleScenarioError("Carbon budget must be finite and strictly positive.")
    _validate_budget_shares(sector_keys, scenario.budget_shares_pct)

    gross_output = solve_leontief_gross_output(technical_matrix, scenario.final_demand)
    embedded = embedded_labour_hours(technical_matrix, direct_labour_vector)
    labour_by_sector = [embedded[j] * float(scenario.final_demand[j]) for j in range(dimension)]
    total_labour = sum(labour_by_sector)
    labour_shares = tuple(
        (sector_keys[j], round(100.0 * labour_by_sector[j] / total_labour, 4) if total_labour > 0.0 else 0.0)
        for j in range(dimension)
    )

    utilisation = [gross_output[j] / capacity_ceiling[j] for j in range(dimension)]
    capacity_violations = tuple(
        sector_keys[j] for j in range(dimension) if gross_output[j] > capacity_ceiling[j] + 1e-7
    )
    carbon_draw = sum(gross_output[j] * carbon_intensity[j] for j in range(dimension))

    intermediate = technical_matrix.multiply_column_vector(gross_output)
    harmonies = tuple(
        evaluate_asymmetric_harmony(
            (gross_output[j] - intermediate[j] - scenario.final_demand[j])
            / max(1e-6, scenario.final_demand[j])
        )
        for j in range(dimension)
    )

    return TechnicalAdvisoryReport(
        scenario_id=scenario.scenario_id,
        sector_keys=tuple(sector_keys),
        gross_output=tuple(round(value, 6) for value in gross_output),
        embedded_labour_hours=tuple(round(value, 6) for value in labour_by_sector),
        labour_shares_pct=labour_shares,
        budget_shares_pct=tuple(sorted(scenario.budget_shares_pct)),
        capacity_violations=capacity_violations,
        capacity_peak_utilisation=round(max(utilisation), 6),
        carbon_draw_megatons=round(carbon_draw, 4),
        carbon_budget_megatons=round(carbon_budget_megatons, 4),
        within_carbon_budget=carbon_draw <= carbon_budget_megatons,
        harmony_by_sector=harmonies,
    )
