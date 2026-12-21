from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from cibersoc.economy import (
    COLLECTIVE_USUFRUCT,
    Associate,
    AssociateStatus,
    DelegateProtectionManager,
    PriceIndexSeries,
    ProductiveAssociationLedger,
    StabilityLockError,
    UsufructRights,
    UsufructViolationError,
)
from cibersoc.economy.delegate_protection import (
    DelegateProtectionConfigurationError,
    MAXIMUM_MANDATE_DAYS,
    MINIMUM_RETURN_STABILITY_DAYS,
)
from cibersoc.economy.productive_association import validate_associate


def associate(member_id: str, pay: str = "4000.00", days: int = 30) -> Associate:
    return Associate(member_id, f"Member {member_id}", Decimal(pay), days)


def ledger_with(*members: Associate) -> ProductiveAssociationLedger:
    ledger = ProductiveAssociationLedger("ASSOC-1", "Metal", "METAL")
    for member in members:
        ledger.admit_member(member)
    return ledger


def distribute(ledger: ProductiveAssociationLedger, revenue: str, costs: str = "0.00", days: int = 30):
    return ledger.distribute_period_surplus(
        period_label="2026-06",
        period_total_days=days,
        gross_revenue=Decimal(revenue),
        audited_material_costs=Decimal(costs),
        physical_depreciation_reserve=Decimal("0.00"),
        macro_social_contribution=Decimal("0.00"),
    )


class TestUsufruct:
    def test_state_code_packs_the_four_rights(self) -> None:
        assert COLLECTIVE_USUFRUCT.state_code == 8
        assert UsufructRights(False, False, False, False).state_code == 0
        assert UsufructRights(True, True, True, True).state_code == 15

    def test_collective_usufruct_passes_its_assertion(self) -> None:
        COLLECTIVE_USUFRUCT.assert_collective_usufruct()

    @pytest.mark.parametrize(
        "rights",
        [
            UsufructRights(True, True, False, False),
            UsufructRights(True, False, True, False),
            UsufructRights(True, False, False, True),
            UsufructRights(False, False, False, False),
        ],
    )
    def test_alienation_and_accumulation_are_refused(self, rights: UsufructRights) -> None:
        with pytest.raises(UsufructViolationError):
            rights.assert_collective_usufruct()

    def test_ledger_refuses_a_non_collective_usufruct(self) -> None:
        with pytest.raises(UsufructViolationError):
            ProductiveAssociationLedger("ASSOC", "x", "X", usufruct=UsufructRights(True, True, True, True))


class TestAssociateValidation:
    def test_identifier_and_name_cannot_be_blank(self) -> None:
        with pytest.raises(ValueError):
            validate_associate(Associate(" ", "Name", Decimal("1"), 1))
        with pytest.raises(ValueError):
            validate_associate(Associate("ID", " ", Decimal("1"), 1))

    def test_pay_must_be_finite_and_non_negative(self) -> None:
        with pytest.raises(ValueError):
            validate_associate(Associate("ID", "Name", Decimal("NaN"), 1))
        with pytest.raises(ValueError):
            validate_associate(Associate("ID", "Name", Decimal("-1"), 1))

    def test_active_days_cannot_be_negative(self) -> None:
        with pytest.raises(ValueError):
            validate_associate(Associate("ID", "Name", Decimal("1"), -1))

    def test_ledger_validates_members_it_is_built_with(self) -> None:
        with pytest.raises(ValueError):
            ProductiveAssociationLedger("A", "x", "X", members={"ID": Associate("", "n", Decimal("1"), 1)})

    def test_ledger_rejects_negative_carry_over(self) -> None:
        with pytest.raises(ValueError):
            ProductiveAssociationLedger("A", "x", "X", carry_over_cents=Decimal("-1"))
        with pytest.raises(ValueError):
            ProductiveAssociationLedger("A", "x", "X", carry_over_cents=Decimal("NaN"))


class TestDistribution:
    def test_equal_full_share_follows_the_gcd_reduced_fraction(self) -> None:
        ledger = ledger_with(associate("A", pay="0.00", days=30), associate("B", pay="0.00", days=30))
        receipt = distribute(ledger, "1000.00")
        assert receipt.eligible_member_count == 2
        assert dict(receipt.payouts_by_member) == {"A": Decimal("500.00"), "B": Decimal("500.00")}
        assert receipt.next_carry_over_cents == Decimal("0.00")

    def test_part_time_members_receive_proportional_shares(self) -> None:
        ledger = ledger_with(associate("A", pay="0.00", days=30), associate("B", pay="0.00", days=15))
        receipt = distribute(ledger, "900.00")
        payouts = dict(receipt.payouts_by_member)
        assert payouts["A"] == Decimal("600.00")
        assert payouts["B"] == Decimal("300.00")

    def test_remainder_is_carried_to_the_next_period(self) -> None:
        ledger = ledger_with(
            associate("A", pay="0.00", days=30),
            associate("B", pay="0.00", days=30),
            associate("C", pay="0.00", days=30),
        )
        receipt = distribute(ledger, "100.00")
        assert receipt.next_carry_over_cents == Decimal("0.01")
        assert ledger.carry_over_cents == Decimal("0.01")

    def test_prior_carry_over_is_added_to_the_next_surplus(self) -> None:
        ledger = ledger_with(associate("A", pay="0.00", days=30))
        ledger.carry_over_cents = Decimal("5.00")
        receipt = distribute(ledger, "100.00")
        assert receipt.prior_carry_over == Decimal("5.00")
        assert receipt.distributable_net_profit == Decimal("105.00")

    def test_payroll_is_deducted_before_the_surplus(self) -> None:
        ledger = ledger_with(associate("A", pay="300.00", days=30))
        receipt = distribute(ledger, "500.00")
        assert receipt.base_payroll_total == Decimal("300.00")
        assert receipt.distributable_net_profit == Decimal("200.00")

    def test_zero_surplus_pays_nothing_and_resets_carry_over(self) -> None:
        ledger = ledger_with(associate("A", pay="300.00"))
        ledger.carry_over_cents = Decimal("2.00")
        receipt = distribute(ledger, "100.00")
        assert receipt.distributable_net_profit == Decimal("0.00")
        assert receipt.payouts_by_member == (("A", Decimal("0.00")),)
        assert ledger.carry_over_cents == Decimal("0.00")

    def test_receipt_hash_is_reproducible(self) -> None:
        first = distribute(ledger_with(associate("A")), "1000.00")
        second = distribute(ledger_with(associate("A")), "1000.00")
        assert first.audit_hash == second.audit_hash
        assert len(first.audit_hash) == 64

    def test_ineligible_members_are_excluded(self) -> None:
        suspended = associate("S", days=30)
        suspended.status = AssociateStatus.DELEGATED_SUSPENSION
        idle = associate("I", days=0)
        ledger = ledger_with(associate("A"), suspended, idle)
        receipt = distribute(ledger, "100.00")
        assert [member for member, _ in receipt.payouts_by_member] == ["A"]

    def test_no_eligible_member_is_refused(self) -> None:
        idle = associate("I", days=0)
        with pytest.raises(ValueError, match="no active members"):
            distribute(ledger_with(idle), "100.00")

    def test_period_must_have_days(self) -> None:
        with pytest.raises(ValueError, match="strictly positive"):
            distribute(ledger_with(associate("A")), "100.00", days=0)

    def test_ledger_entries_must_be_finite_and_non_negative(self) -> None:
        with pytest.raises(ValueError, match="non-negative"):
            distribute(ledger_with(associate("A")), "-1.00")

    def test_member_cannot_exceed_the_period(self) -> None:
        with pytest.raises(ValueError, match="exceed"):
            distribute(ledger_with(associate("A", days=31)), "100.00", days=30)

    def test_invalid_member_is_refused_at_distribution(self) -> None:
        ledger = ledger_with(associate("A"))
        ledger.members["A"] = Associate("A", "Member", Decimal("-1"), 30)
        with pytest.raises(ValueError):
            distribute(ledger, "100.00")


class TestPriceIndex:
    def test_base_index_must_be_positive(self) -> None:
        with pytest.raises(ValueError):
            PriceIndexSeries(Decimal("0"))

    def test_inflation_compounds_and_rounds(self) -> None:
        series = PriceIndexSeries(Decimal("100"))
        assert series.apply_monthly_inflation("2026-01", Decimal("0.01")) == Decimal("101.000000")
        assert series.current_index == Decimal("101.000000")

    def test_inflation_inputs_are_validated(self) -> None:
        series = PriceIndexSeries()
        with pytest.raises(ValueError):
            series.apply_monthly_inflation(" ", Decimal("0.01"))
        with pytest.raises(ValueError):
            series.apply_monthly_inflation("2026-01", Decimal("-1"))
        with pytest.raises(ValueError):
            series.apply_monthly_inflation("2026-01", Decimal("NaN"))


def protected_manager() -> tuple[DelegateProtectionManager, ProductiveAssociationLedger]:
    ledger = ledger_with(associate("D1", pay="5000.00"))
    return DelegateProtectionManager({"ASSOC-1": ledger}), ledger


def suspend(
    manager: DelegateProtectionManager,
    *,
    member_id: str = "D1",
    mandate_id: str = "MANDATE-1",
    employer_id: str = "ASSOC-1",
    prior_civilian_monthly_income: Decimal = Decimal("4200.00"),
    entry_price_index: Decimal = Decimal("100"),
    start_date: date = date(2026, 1, 1),
    end_date: date = date(2026, 12, 31),
):
    return manager.suspend_for_mandate(
        member_id=member_id,
        mandate_id=mandate_id,
        employer_id=employer_id,
        prior_civilian_monthly_income=prior_civilian_monthly_income,
        entry_price_index=entry_price_index,
        start_date=start_date,
        end_date=end_date,
    )


class TestDelegateProtection:
    def test_suspension_records_the_prior_income_and_suspends_pay(self) -> None:
        manager, ledger = protected_manager()
        record = suspend(manager)
        assert record.prior_civilian_monthly_income == Decimal("4200.00")
        assert manager.record("D1") is record
        assert ledger.members["D1"].status is AssociateStatus.DELEGATED_SUSPENSION
        assert ledger.members["D1"].active_days_in_period == 0

    def test_suspension_inputs_are_validated(self) -> None:
        manager, _ = protected_manager()
        with pytest.raises(DelegateProtectionConfigurationError, match="income"):
            suspend(manager, prior_civilian_monthly_income=Decimal("0"))
        with pytest.raises(DelegateProtectionConfigurationError, match="index"):
            suspend(manager, entry_price_index=Decimal("0"))
        with pytest.raises(DelegateProtectionConfigurationError, match="later"):
            suspend(manager, end_date=date(2026, 1, 1))
        with pytest.raises(DelegateProtectionConfigurationError, match="careers"):
            suspend(manager, end_date=date(2026, 1, 1).replace(year=2030))

    def test_mandate_longer_than_the_maximum_is_refused(self) -> None:
        manager, _ = protected_manager()
        start = date(2026, 1, 1)
        with pytest.raises(DelegateProtectionConfigurationError, match=str(MAXIMUM_MANDATE_DAYS)):
            suspend(manager, start_date=start, end_date=start + timedelta(days=MAXIMUM_MANDATE_DAYS + 1))

    def test_an_active_mandate_cannot_be_suspended_twice(self) -> None:
        manager, _ = protected_manager()
        suspend(manager)
        with pytest.raises(DelegateProtectionConfigurationError, match="already serving"):
            suspend(manager, mandate_id="MANDATE-2")

    def test_unknown_employer_or_member_is_refused(self) -> None:
        manager, _ = protected_manager()
        with pytest.raises(ValueError, match="not found"):
            suspend(manager, employer_id="NOPE")
        with pytest.raises(ValueError, match="not found"):
            suspend(manager, member_id="STRANGER")

    def test_compensation_is_prior_income_indexed_to_prices(self) -> None:
        manager, _ = protected_manager()
        suspend(manager, entry_price_index=Decimal("100"))
        assert manager.compensation("D1", Decimal("110")) == Decimal("4620.00")

    def test_compensation_requires_a_positive_index_and_an_open_mandate(self) -> None:
        manager, _ = protected_manager()
        suspend(manager)
        with pytest.raises(ValueError, match="strictly positive"):
            manager.compensation("D1", Decimal("0"))
        manager.conclude_and_reinstate("D1", date(2027, 1, 1), Decimal("100"))
        with pytest.raises(RuntimeError, match="already concluded"):
            manager.compensation("D1", Decimal("100"))

    def test_reinstatement_restores_pay_indexed_and_locks_stability(self) -> None:
        manager, ledger = protected_manager()
        suspend(manager)
        record = manager.conclude_and_reinstate("D1", date(2027, 1, 1), Decimal("110"))
        assert record.reinstated_monthly_base_pay == Decimal("5500.00")
        assert ledger.members["D1"].status is AssociateStatus.REINSTATED_PROTECTED
        assert ledger.members["D1"].active_days_in_period == 30
        assert record.stability_locked_until == date(2027, 1, 1) + timedelta(days=MINIMUM_RETURN_STABILITY_DAYS)

    def test_reinstatement_guards(self) -> None:
        manager, _ = protected_manager()
        suspend(manager)
        with pytest.raises(DelegateProtectionConfigurationError, match="floor"):
            manager.conclude_and_reinstate("D1", date(2027, 1, 1), Decimal("100"), stability_days=1)
        with pytest.raises(ValueError, match="Reinstatement price index"):
            manager.conclude_and_reinstate("D1", date(2027, 1, 1), Decimal("0"))
        with pytest.raises(ValueError, match="cannot be negative"):
            manager.conclude_and_reinstate("D1", date(2027, 1, 1), Decimal("100"), period_active_days=-1)
        with pytest.raises(DelegateProtectionConfigurationError, match="precede"):
            manager.conclude_and_reinstate("D1", date(2026, 6, 1), Decimal("100"))
        manager.conclude_and_reinstate("D1", date(2027, 1, 1), Decimal("100"))
        with pytest.raises(RuntimeError, match="already been concluded"):
            manager.conclude_and_reinstate("D1", date(2027, 2, 1), Decimal("100"))

    def test_removal_is_blocked_during_the_stability_period(self) -> None:
        manager, _ = protected_manager()
        assert manager.validate_removal_attempt("D1", date(2027, 1, 1))
        suspend(manager)
        manager.conclude_and_reinstate("D1", date(2027, 1, 1), Decimal("100"))
        with pytest.raises(StabilityLockError):
            manager.validate_removal_attempt("D1", date(2027, 2, 1))
        assert manager.validate_removal_attempt("D1", date(2027, 2, 1), proven_serious_misconduct=True)
        assert manager.validate_removal_attempt("D1", date(2030, 1, 1))
