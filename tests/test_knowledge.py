from __future__ import annotations

from datetime import date

import pytest

from cibersoc.knowledge import (
    OPEN_MODULES,
    CompressedSparseRowMatrix,
    InfeasibleScenarioError,
    OpenLearningRegister,
    ProductionScenario,
    TechnicalAdvisoryReport,
    assess_production_scenario,
)
from cibersoc.knowledge.consequences import (
    embedded_labour_hours,
    evaluate_asymmetric_harmony,
    solve_leontief_gross_output,
)

SECTORS = ("ENERGY", "FOOD")


def economy() -> CompressedSparseRowMatrix:
    return CompressedSparseRowMatrix.from_dense([[0.2, 0.3], [0.1, 0.4]])


def scenario(
    demand: tuple[float, ...] = (100.0, 50.0),
    shares: tuple[tuple[str, float], ...] = (("ENERGY", 60.0), ("FOOD", 40.0)),
) -> ProductionScenario:
    return ProductionScenario("SCN-1", demand, shares)


def assess(
    *,
    matrix: CompressedSparseRowMatrix | None = None,
    labour: list[float] | None = None,
    keys: tuple[str, ...] = SECTORS,
    capacity: list[float] | None = None,
    carbon: list[float] | None = None,
    budget: float = 1000.0,
    chosen: ProductionScenario | None = None,
) -> TechnicalAdvisoryReport:
    return assess_production_scenario(
        matrix or economy(),
        labour or [1.0, 2.0],
        keys,
        capacity or [1000.0, 1000.0],
        carbon or [0.5, 0.2],
        budget,
        chosen or scenario(),
    )


class TestCompressedSparseRowMatrix:
    def test_dimension_must_be_positive(self) -> None:
        with pytest.raises(ValueError, match="strictly positive"):
            CompressedSparseRowMatrix(0, [], [], [0])

    def test_row_pointers_must_match_dimension(self) -> None:
        with pytest.raises(ValueError, match="dimension \\+ 1"):
            CompressedSparseRowMatrix(2, [], [], [0, 0])

    def test_values_and_columns_must_align(self) -> None:
        with pytest.raises(ValueError, match="identical lengths"):
            CompressedSparseRowMatrix(1, [1.0], [], [0, 1])

    def test_row_pointers_must_start_at_zero(self) -> None:
        with pytest.raises(ValueError, match="start at 0"):
            CompressedSparseRowMatrix(2, [], [], [1, 1, 1])

    def test_row_pointers_must_end_at_value_count(self) -> None:
        with pytest.raises(ValueError, match="start at 0"):
            CompressedSparseRowMatrix(2, [1.0], [0], [0, 1, 2])

    def test_row_pointers_must_not_decrease(self) -> None:
        with pytest.raises(ValueError, match="monotonically"):
            CompressedSparseRowMatrix(3, [0.1, 0.2], [0, 1], [0, 2, 1, 2])

    def test_column_indices_must_lie_inside_the_matrix(self) -> None:
        with pytest.raises(ValueError, match="bounds"):
            CompressedSparseRowMatrix(2, [0.1], [5], [0, 1, 1])

    def test_coefficients_must_be_finite_and_non_negative(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            CompressedSparseRowMatrix(1, [-0.1], [0], [0, 1])
        with pytest.raises(ValueError, match="non-negative"):
            CompressedSparseRowMatrix(1, [float("nan")], [0], [0, 1])

    def test_from_dense_drops_negligible_entries(self) -> None:
        matrix = CompressedSparseRowMatrix.from_dense([[1e-20, 0.5], [0.25, 0.0]])
        assert matrix.values == [0.5, 0.25]
        assert matrix.column_indices == [1, 0]
        assert matrix.row_pointers == [0, 1, 2]

    def test_from_dense_refuses_empty_non_square_and_negative_input(self) -> None:
        with pytest.raises(ValueError, match="cannot be empty"):
            CompressedSparseRowMatrix.from_dense([])
        with pytest.raises(ValueError, match="square"):
            CompressedSparseRowMatrix.from_dense([[0.1, 0.2], [0.3]])
        with pytest.raises(ValueError, match="cannot be negative"):
            CompressedSparseRowMatrix.from_dense([[0.1, -0.2], [0.3, 0.4]])

    def test_column_vector_product(self) -> None:
        matrix = economy()
        assert matrix.multiply_column_vector([1.0, 1.0]) == pytest.approx([0.5, 0.5])

    def test_column_vector_dimension_is_checked(self) -> None:
        with pytest.raises(ValueError, match="does not match"):
            economy().multiply_column_vector([1.0])

    def test_row_vector_product_skips_zero_multipliers(self) -> None:
        matrix = economy()
        assert matrix.multiply_row_vector([0.0, 1.0]) == pytest.approx([0.1, 0.4])
        assert matrix.multiply_row_vector([1.0, 0.0]) == pytest.approx([0.2, 0.3])

    def test_row_vector_dimension_is_checked(self) -> None:
        with pytest.raises(ValueError, match="does not match"):
            economy().multiply_row_vector([1.0, 2.0, 3.0])

    def test_spectral_radius_of_a_diagonal_matrix(self) -> None:
        matrix = CompressedSparseRowMatrix.from_dense([[0.5, 0.0], [0.0, 0.5]])
        assert matrix.estimate_spectral_radius() == pytest.approx(0.5, abs=1e-6)

    def test_spectral_radius_of_the_zero_matrix_is_zero(self) -> None:
        matrix = CompressedSparseRowMatrix.from_dense([[0.0, 0.0], [0.0, 0.0]])
        assert matrix.estimate_spectral_radius() == 0.0

    def test_spectral_radius_returns_the_last_estimate_when_iterations_run_out(self) -> None:
        estimate = economy().estimate_spectral_radius(max_iterations=1)
        assert estimate > 0.0


class TestLeontiefSolver:
    def test_diagonal_economy_doubles_demand(self) -> None:
        matrix = CompressedSparseRowMatrix.from_dense([[0.5, 0.0], [0.0, 0.5]])
        gross = solve_leontief_gross_output(matrix, [1.0, 2.0])
        assert gross == pytest.approx([2.0, 4.0], rel=1e-6)

    def test_gross_output_satisfies_the_balance_equation(self) -> None:
        matrix = economy()
        demand = [100.0, 50.0]
        gross = solve_leontief_gross_output(matrix, demand)
        intermediate = matrix.multiply_column_vector(gross)
        for j in range(2):
            assert gross[j] - intermediate[j] == pytest.approx(demand[j], rel=1e-6)

    def test_demand_dimension_is_checked(self) -> None:
        with pytest.raises(ValueError, match="does not match"):
            solve_leontief_gross_output(economy(), [1.0])

    @pytest.mark.parametrize("demand", [[-1.0, 1.0], [float("inf"), 1.0]])
    def test_invalid_physical_demand_is_infeasible(self, demand: list[float]) -> None:
        with pytest.raises(InfeasibleScenarioError, match="finite and non-negative"):
            solve_leontief_gross_output(economy(), demand)

    def test_productivity_condition_is_enforced(self) -> None:
        matrix = CompressedSparseRowMatrix.from_dense([[1.5]])
        with pytest.raises(InfeasibleScenarioError, match="Hawkins-Simon"):
            solve_leontief_gross_output(matrix, [1.0])

    def test_non_convergence_is_reported(self) -> None:
        with pytest.raises(InfeasibleScenarioError, match="failed to converge"):
            solve_leontief_gross_output(economy(), [100.0, 50.0], tolerance=0.0, max_iterations=1)


class TestEmbeddedLabour:
    def test_diagonal_economy_multiplies_direct_labour(self) -> None:
        matrix = CompressedSparseRowMatrix.from_dense([[0.5, 0.0], [0.0, 0.5]])
        assert embedded_labour_hours(matrix, [1.0, 1.0]) == pytest.approx([2.0, 2.0], rel=1e-6)

    def test_labour_vector_dimension_is_checked(self) -> None:
        with pytest.raises(ValueError, match="does not match"):
            embedded_labour_hours(economy(), [1.0])

    @pytest.mark.parametrize("hours", [[-1.0, 1.0], [float("nan"), 1.0]])
    def test_labour_must_be_finite_and_non_negative(self, hours: list[float]) -> None:
        with pytest.raises(ValueError, match="finite non-negative"):
            embedded_labour_hours(economy(), hours)

    def test_productivity_condition_is_enforced(self) -> None:
        matrix = CompressedSparseRowMatrix.from_dense([[1.5]])
        with pytest.raises(InfeasibleScenarioError, match="Hawkins-Simon"):
            embedded_labour_hours(matrix, [1.0])

    def test_non_convergence_is_reported(self) -> None:
        with pytest.raises(InfeasibleScenarioError, match="Jacobi"):
            embedded_labour_hours(economy(), [1.0, 2.0], tolerance=0.0, max_iterations=1)


class TestAsymmetricHarmony:
    @pytest.mark.parametrize(
        ("fulfilment", "expected"),
        [(0.0, 0.0), (0.25, 0.5), (1.0, 1.0), (-0.5, -0.25), (-2.0, -4.0)],
    )
    def test_harmony_penalises_shortfall_more_than_surplus(self, fulfilment: float, expected: float) -> None:
        assert evaluate_asymmetric_harmony(fulfilment) == pytest.approx(expected)


class TestProductionScenario:
    def test_balanced_scenario_is_feasible_and_within_budget(self) -> None:
        report = assess()
        assert report.scenario_id == "SCN-1"
        assert report.sector_keys == SECTORS
        assert report.gross_output == pytest.approx((166.6667, 111.1111), rel=1e-5)
        assert report.is_capacity_feasible
        assert report.capacity_violations == ()
        assert report.within_carbon_budget
        assert report.capacity_peak_utilisation == pytest.approx(0.166667, rel=1e-4)

    def test_harmony_is_zero_at_the_solved_equilibrium(self) -> None:
        report = assess()
        assert len(report.harmony_by_sector) == 2
        for value in report.harmony_by_sector:
            assert value == pytest.approx(0.0, abs=1e-2)

    def test_labour_shares_partition_the_total(self) -> None:
        report = assess()
        shares = [share for _, share in report.labour_shares_pct]
        assert sum(shares) == pytest.approx(100.0, abs=1e-3)
        assert report.labour_shares_pct[0][0] == "ENERGY"

    def test_zero_labour_yields_zero_shares(self) -> None:
        report = assess(labour=[0.0, 0.0])
        assert report.labour_shares_pct == (("ENERGY", 0.0), ("FOOD", 0.0))

    def test_capacity_violation_names_the_sector(self) -> None:
        report = assess(capacity=[100.0, 1000.0])
        assert report.capacity_violations == ("ENERGY",)
        assert not report.is_capacity_feasible
        assert report.capacity_peak_utilisation == pytest.approx(1.666667, rel=1e-4)

    def test_carbon_overrun_is_reported(self) -> None:
        report = assess(budget=50.0)
        assert not report.within_carbon_budget
        assert report.carbon_budget_megatons == 50.0

    def test_budget_shares_are_sorted_in_the_report(self) -> None:
        report = assess(
            chosen=scenario(shares=(("FOOD", 40.0), ("ENERGY", 60.0))),
        )
        assert report.budget_shares_pct == (("ENERGY", 60.0), ("FOOD", 40.0))

    def test_sector_keys_must_be_unique_and_match_the_matrix(self) -> None:
        with pytest.raises(ValueError, match="unique labels"):
            assess(keys=("ENERGY", "ENERGY"))
        with pytest.raises(ValueError, match="unique labels"):
            assess(keys=("ENERGY",))

    def test_capacity_and_carbon_vectors_must_match_the_matrix(self) -> None:
        with pytest.raises(ValueError, match="dimension"):
            assess(capacity=[1000.0])
        with pytest.raises(ValueError, match="dimension"):
            assess(carbon=[0.5])

    @pytest.mark.parametrize("ceiling", [[0.0, 1000.0], [-1.0, 1000.0], [float("inf"), 1000.0]])
    def test_capacity_ceilings_must_be_finite_and_positive(self, ceiling: list[float]) -> None:
        with pytest.raises(InfeasibleScenarioError, match="ceilings"):
            assess(capacity=ceiling)

    def test_scenario_demand_must_match_the_matrix(self) -> None:
        with pytest.raises(ValueError, match="final demand"):
            assess(chosen=scenario(demand=(1.0, 2.0, 3.0)))

    @pytest.mark.parametrize("budget", [0.0, -1.0, float("inf")])
    def test_carbon_budget_must_be_finite_and_positive(self, budget: float) -> None:
        with pytest.raises(InfeasibleScenarioError, match="Carbon budget"):
            assess(budget=budget)

    def test_budget_shares_must_name_every_sector(self) -> None:
        with pytest.raises(ValueError, match="every sector"):
            assess(chosen=scenario(shares=(("ENERGY", 100.0),)))

    def test_duplicate_budget_share_is_refused(self) -> None:
        with pytest.raises(ValueError, match="every sector"):
            assess(chosen=scenario(shares=(("ENERGY", 50.0), ("FOOD", 30.0), ("FOOD", 20.0))))

    def test_budget_shares_must_be_non_negative(self) -> None:
        with pytest.raises(InfeasibleScenarioError, match="non-negative"):
            assess(chosen=scenario(shares=(("ENERGY", 120.0), ("FOOD", -20.0))))

    def test_budget_shares_must_total_one_hundred_percent(self) -> None:
        with pytest.raises(InfeasibleScenarioError, match="add up to 100"):
            assess(chosen=scenario(shares=(("ENERGY", 60.0), ("FOOD", 30.0))))

    def test_negative_physical_demand_is_infeasible(self) -> None:
        with pytest.raises(InfeasibleScenarioError, match="finite and non-negative"):
            assess(chosen=scenario(demand=(-1.0, 50.0)))


class TestOpenLearningRegister:
    def test_open_modules_are_fixed(self) -> None:
        assert OPEN_MODULES == ("LOGIC", "COMPUTING", "LANGUAGES", "MATHEMATICS", "GEOGRAPHY")

    def test_records_are_kept_in_order_and_returned_immutable(self) -> None:
        register = OpenLearningRegister()
        first = register.record("C-1", "LOGIC", date(2026, 1, 5))
        second = register.record("C-2", "LANGUAGES", date(2026, 1, 6))
        assert register.records == (first, second)
        assert isinstance(register.records, tuple)
        assert first.module == "LOGIC"

    def test_unknown_module_is_refused(self) -> None:
        with pytest.raises(ValueError, match="Unknown learning module"):
            OpenLearningRegister().record("C-1", "ARCHERY", date(2026, 1, 5))

    def test_blank_learner_is_refused(self) -> None:
        with pytest.raises(ValueError, match="cannot be empty"):
            OpenLearningRegister().record("   ", "LOGIC", date(2026, 1, 5))
