from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal, ROUND_DOWN
from enum import StrEnum
import hashlib
import math
from typing import Sequence


class UsufructViolationError(RuntimeError):
    pass


class AssociateStatus(StrEnum):
    ACTIVE = "ACTIVE"
    DELEGATED_SUSPENSION = "DELEGATED_SUSPENSION"
    REINSTATED_PROTECTED = "REINSTATED_PROTECTED"


@dataclass(frozen=True)
class UsufructRights:
    use: bool
    sell: bool
    buy: bool
    inherit: bool

    @property
    def state_code(self) -> int:
        return (
            (int(self.use) << 3) | (int(self.sell) << 2) | (int(self.buy) << 1) | int(self.inherit)
        )

    def assert_collective_usufruct(self) -> None:
        if (self.use, self.sell, self.buy, self.inherit) != (True, False, False, False):
            raise UsufructViolationError(
                f"Invalid usufruct code ({self.state_code}): collective productive units require "
                "[Use=1, Sell=0, Buy=0, Inherit=0] (code 8). Alienation and private accumulation are refused."
            )


COLLECTIVE_USUFRUCT = UsufructRights(use=True, sell=False, buy=False, inherit=False)


@dataclass
class Associate:
    member_id: str
    full_name: str
    monthly_base_pay: Decimal
    active_days_in_period: int
    status: AssociateStatus = AssociateStatus.ACTIVE


@dataclass(frozen=True)
class SurplusDistributionReceipt:
    association_id: str
    period_label: str
    gross_revenue: Decimal
    audited_material_costs: Decimal
    physical_depreciation_reserve: Decimal
    macro_social_contribution: Decimal
    capital_endowment_equalisation_charge: Decimal
    base_payroll_total: Decimal
    prior_carry_over: Decimal
    distributable_net_profit: Decimal
    eligible_member_count: int
    equal_full_share_per_member: Decimal
    payouts_by_member: tuple[tuple[str, Decimal], ...]
    corporate_retained_profit: Decimal
    next_carry_over_cents: Decimal
    audit_hash: str


def validate_associate(member: Associate) -> None:
    if not member.member_id.strip() or not member.full_name.strip():
        raise ValueError("Associate identifier and full name cannot be empty.")
    if not member.monthly_base_pay.is_finite() or member.monthly_base_pay < Decimal("0"):
        raise ValueError(f"Monthly base pay for '{member.member_id}' must be finite and non-negative.")
    if member.active_days_in_period < 0:
        raise ValueError(f"Active days for '{member.member_id}' cannot be negative.")


@dataclass
class ProductiveAssociationLedger:
    association_id: str
    name: str
    sector_code: str
    usufruct: UsufructRights = field(default=COLLECTIVE_USUFRUCT)
    members: dict[str, Associate] = field(default_factory=dict)
    carry_over_cents: Decimal = field(default=Decimal("0.00"))

    def __post_init__(self) -> None:
        self.usufruct.assert_collective_usufruct()
        if not self.carry_over_cents.is_finite() or self.carry_over_cents < Decimal("0"):
            raise ValueError("Carry-over must be finite and non-negative.")
        for member in self.members.values():
            validate_associate(member)

    def admit_member(self, member: Associate) -> None:
        validate_associate(member)
        self.members[member.member_id] = member

    def distribute_period_surplus(
        self,
        period_label: str,
        period_total_days: int,
        gross_revenue: Decimal,
        audited_material_costs: Decimal,
        physical_depreciation_reserve: Decimal,
        macro_social_contribution: Decimal,
        capital_endowment_equalisation_charge: Decimal = Decimal("0.00"),
    ) -> SurplusDistributionReceipt:
        self.usufruct.assert_collective_usufruct()
        if period_total_days <= 0:
            raise ValueError("Period total days must be strictly positive.")
        ledger_entries = (
            gross_revenue,
            audited_material_costs,
            physical_depreciation_reserve,
            macro_social_contribution,
            capital_endowment_equalisation_charge,
        )
        if any(not amount.is_finite() or amount < Decimal("0") for amount in ledger_entries):
            raise ValueError("Financial ledger entries must be finite and non-negative.")

        for member in self.members.values():
            validate_associate(member)
            if member.active_days_in_period > period_total_days:
                raise ValueError(
                    f"Active days for '{member.member_id}' ({member.active_days_in_period}) "
                    f"exceed period_total_days ({period_total_days})."
                )

        eligible = [
            member
            for member in sorted(self.members.values(), key=lambda entry: entry.member_id)
            if member.status in (AssociateStatus.ACTIVE, AssociateStatus.REINSTATED_PROTECTED)
            and member.active_days_in_period > 0
        ]
        if not eligible:
            raise ValueError(f"Productive association '{self.association_id}' has no active members in the period.")

        base_payroll_total = sum(
            (
                (
                    member.monthly_base_pay
                    * Decimal(member.active_days_in_period)
                    / Decimal(period_total_days)
                ).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
                for member in eligible
            ),
            start=Decimal("0.00"),
        )

        prior_carry_over = self.carry_over_cents
        net_surplus = (
            gross_revenue
            - audited_material_costs
            - physical_depreciation_reserve
            - macro_social_contribution
            - capital_endowment_equalisation_charge
            - base_payroll_total
            + prior_carry_over
        ).quantize(Decimal("0.01"), rounding=ROUND_DOWN)

        if net_surplus <= Decimal("0.00"):
            zero_payouts = tuple((member.member_id, Decimal("0.00")) for member in eligible)
            self.carry_over_cents = Decimal("0.00")
            return self._receipt(
                period_label=period_label,
                gross_revenue=gross_revenue,
                audited_material_costs=audited_material_costs,
                physical_depreciation_reserve=physical_depreciation_reserve,
                macro_social_contribution=macro_social_contribution,
                capital_endowment_equalisation_charge=capital_endowment_equalisation_charge,
                base_payroll_total=base_payroll_total,
                prior_carry_over=prior_carry_over,
                distributable=Decimal("0.00"),
                equal_full_share=Decimal("0.00"),
                payouts=zero_payouts,
                residual=Decimal("0.00"),
                eligible_count=len(eligible),
            )

        total_member_days = sum(member.active_days_in_period for member in eligible)
        full_divisor = math.gcd(period_total_days, total_member_days)
        equal_full_share = (
            net_surplus
            * Decimal(period_total_days // full_divisor)
            / Decimal(total_member_days // full_divisor)
        ).quantize(Decimal("0.01"), rounding=ROUND_DOWN)

        payouts: list[tuple[str, Decimal]] = []
        distributed_total = Decimal("0.00")
        for member in eligible:
            member_divisor = math.gcd(member.active_days_in_period, total_member_days)
            share = (
                net_surplus
                * Decimal(member.active_days_in_period // member_divisor)
                / Decimal(total_member_days // member_divisor)
            ).quantize(Decimal("0.01"), rounding=ROUND_DOWN)
            payouts.append((member.member_id, share))
            distributed_total += share

        residual = (net_surplus - distributed_total).quantize(Decimal("0.01"))
        self.carry_over_cents = residual
        return self._receipt(
            period_label=period_label,
            gross_revenue=gross_revenue,
            audited_material_costs=audited_material_costs,
            physical_depreciation_reserve=physical_depreciation_reserve,
            macro_social_contribution=macro_social_contribution,
            capital_endowment_equalisation_charge=capital_endowment_equalisation_charge,
            base_payroll_total=base_payroll_total,
            prior_carry_over=prior_carry_over,
            distributable=net_surplus,
            equal_full_share=equal_full_share,
            payouts=tuple(payouts),
            residual=residual,
            eligible_count=len(eligible),
        )

    def _receipt(
        self,
        period_label: str,
        gross_revenue: Decimal,
        audited_material_costs: Decimal,
        physical_depreciation_reserve: Decimal,
        macro_social_contribution: Decimal,
        capital_endowment_equalisation_charge: Decimal,
        base_payroll_total: Decimal,
        prior_carry_over: Decimal,
        distributable: Decimal,
        equal_full_share: Decimal,
        payouts: tuple[tuple[str, Decimal], ...],
        residual: Decimal,
        eligible_count: int,
    ) -> SurplusDistributionReceipt:
        return SurplusDistributionReceipt(
            association_id=self.association_id,
            period_label=period_label,
            gross_revenue=gross_revenue,
            audited_material_costs=audited_material_costs,
            physical_depreciation_reserve=physical_depreciation_reserve,
            macro_social_contribution=macro_social_contribution,
            capital_endowment_equalisation_charge=capital_endowment_equalisation_charge,
            base_payroll_total=base_payroll_total,
            prior_carry_over=prior_carry_over,
            distributable_net_profit=distributable,
            eligible_member_count=eligible_count,
            equal_full_share_per_member=equal_full_share,
            payouts_by_member=payouts,
            corporate_retained_profit=Decimal("0.00"),
            next_carry_over_cents=residual,
            audit_hash=self._digest(period_label, distributable, payouts, residual),
        )

    def _digest(
        self,
        period_label: str,
        distributable_profit: Decimal,
        payouts: Sequence[tuple[str, Decimal]],
        carry_over: Decimal,
    ) -> str:
        serialised = "|".join(f"{member_id}:{amount}" for member_id, amount in payouts)
        payload = (
            f"CIBERSOC_SURPLUS_V3|{self.association_id}|{period_label}|"
            f"{distributable_profit}|{serialised}|carry={carry_over}|retained=0.00"
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()
