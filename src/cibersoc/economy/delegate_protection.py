from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_EVEN
from typing import Mapping

from .productive_association import ProductiveAssociationLedger, AssociateStatus


class StabilityLockError(RuntimeError):
    pass


class DelegateProtectionConfigurationError(ValueError):
    pass


MINIMUM_RETURN_STABILITY_DAYS: int = 180
MAXIMUM_MANDATE_DAYS: int = 366


@dataclass
class DelegateRecord:
    member_id: str
    mandate_id: str
    employer_id: str
    original_monthly_base_pay: Decimal
    prior_civilian_monthly_income: Decimal
    entry_price_index: Decimal
    mandate_start_date: date
    mandate_end_date: date
    reinstated_on: date | None = None
    stability_locked_until: date | None = None
    reinstated_monthly_base_pay: Decimal | None = None


class PriceIndexSeries:
    def __init__(self, base_index: Decimal = Decimal("100.000000")) -> None:
        if not base_index.is_finite() or base_index <= Decimal("0"):
            raise ValueError("Base price index must be finite and strictly positive.")
        self._current_index = base_index
        self._history: list[tuple[str, Decimal, Decimal]] = [("BASE", Decimal("0.0000"), base_index)]

    @property
    def current_index(self) -> Decimal:
        return self._current_index

    @property
    def history(self) -> tuple[tuple[str, Decimal, Decimal], ...]:
        return tuple(self._history)

    def apply_monthly_inflation(self, month_label: str, monthly_rate: Decimal) -> Decimal:
        if not month_label.strip():
            raise ValueError("Month label cannot be empty.")
        if not monthly_rate.is_finite() or monthly_rate <= Decimal("-1"):
            raise ValueError("Monthly inflation rate must be finite and greater than -100%.")
        self._current_index = (self._current_index * (Decimal("1") + monthly_rate)).quantize(
            Decimal("0.000001"), rounding=ROUND_HALF_EVEN
        )
        self._history.append((month_label, monthly_rate, self._current_index))
        return self._current_index


class DelegateProtectionManager:
    def __init__(self, ledgers_by_id: Mapping[str, ProductiveAssociationLedger]) -> None:
        self._ledgers_by_id = ledgers_by_id
        self._records_by_member: dict[str, DelegateRecord] = {}

    def record(self, member_id: str) -> DelegateRecord | None:
        return self._records_by_member.get(member_id)

    def suspend_for_mandate(
        self,
        member_id: str,
        mandate_id: str,
        employer_id: str,
        prior_civilian_monthly_income: Decimal,
        entry_price_index: Decimal,
        start_date: date,
        end_date: date,
    ) -> DelegateRecord:
        if not prior_civilian_monthly_income.is_finite() or prior_civilian_monthly_income <= Decimal("0"):
            raise DelegateProtectionConfigurationError("Prior monthly income must be strictly positive.")
        if not entry_price_index.is_finite() or entry_price_index <= Decimal("0"):
            raise DelegateProtectionConfigurationError("Entry price index must be strictly positive.")
        if end_date <= start_date:
            raise DelegateProtectionConfigurationError("Mandate end date must be later than its start date.")
        if (end_date - start_date).days > MAXIMUM_MANDATE_DAYS:
            raise DelegateProtectionConfigurationError(
                f"Delegate mandates last at most {MAXIMUM_MANDATE_DAYS} days; longer terms become careers."
            )
        existing = self._records_by_member.get(member_id)
        if existing is not None and existing.reinstated_on is None:
            raise DelegateProtectionConfigurationError(
                f"Associate '{member_id}' is already serving a mandate."
            )
        ledger = self._ledgers_by_id.get(employer_id)
        if ledger is None or member_id not in ledger.members:
            raise ValueError(f"Associate '{member_id}' not found in ledger '{employer_id}'.")

        member = ledger.members[member_id]
        original_pay = member.monthly_base_pay
        member.status = AssociateStatus.DELEGATED_SUSPENSION
        member.active_days_in_period = 0
        record = DelegateRecord(
            member_id=member_id,
            mandate_id=mandate_id,
            employer_id=employer_id,
            original_monthly_base_pay=original_pay,
            prior_civilian_monthly_income=prior_civilian_monthly_income.quantize(
                Decimal("0.01"), rounding=ROUND_HALF_EVEN
            ),
            entry_price_index=entry_price_index,
            mandate_start_date=start_date,
            mandate_end_date=end_date,
        )
        self._records_by_member[member_id] = record
        return record

    def compensation(self, member_id: str, current_price_index: Decimal) -> Decimal:
        record = self._records_by_member[member_id]
        if record.reinstated_on is not None:
            raise RuntimeError(f"Mandate of '{member_id}' has already concluded.")
        if not current_price_index.is_finite() or current_price_index <= Decimal("0"):
            raise ValueError("Current price index must be strictly positive.")
        multiplier = current_price_index / record.entry_price_index
        return (record.prior_civilian_monthly_income * multiplier).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_EVEN
        )

    def conclude_and_reinstate(
        self,
        member_id: str,
        return_date: date,
        current_price_index: Decimal,
        stability_days: int = MINIMUM_RETURN_STABILITY_DAYS,
        period_active_days: int = 30,
    ) -> DelegateRecord:
        if stability_days < MINIMUM_RETURN_STABILITY_DAYS:
            raise DelegateProtectionConfigurationError(
                f"Stability of {stability_days} days is below the floor of {MINIMUM_RETURN_STABILITY_DAYS} days."
            )
        if not current_price_index.is_finite() or current_price_index <= Decimal("0"):
            raise ValueError("Reinstatement price index must be strictly positive.")
        if period_active_days < 0:
            raise ValueError("Reinstatement period_active_days cannot be negative.")
        record = self._records_by_member[member_id]
        if record.reinstated_on is not None:
            raise RuntimeError(f"Mandate of '{member_id}' has already been concluded.")
        if return_date < record.mandate_end_date:
            raise DelegateProtectionConfigurationError("Return date cannot precede the end of the mandate.")

        ledger = self._ledgers_by_id[record.employer_id]
        member = ledger.members[member_id]
        multiplier = current_price_index / record.entry_price_index
        member.monthly_base_pay = (record.original_monthly_base_pay * multiplier).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_EVEN
        )
        member.status = AssociateStatus.REINSTATED_PROTECTED
        member.active_days_in_period = period_active_days
        record.reinstated_on = return_date
        record.stability_locked_until = return_date + timedelta(days=stability_days)
        record.reinstated_monthly_base_pay = member.monthly_base_pay
        return record

    def validate_removal_attempt(
        self,
        member_id: str,
        attempt_date: date,
        proven_serious_misconduct: bool = False,
    ) -> bool:
        record = self._records_by_member.get(member_id)
        if record is None or record.stability_locked_until is None:
            return True
        if attempt_date <= record.stability_locked_until and not proven_serious_misconduct:
            raise StabilityLockError(
                f"Removal of '{member_id}' blocked: protected return until {record.stability_locked_until}."
            )
        return True
