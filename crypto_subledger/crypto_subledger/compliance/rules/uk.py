"""United Kingdom — HMRC scaffold.

Notes (paraphrased, not legal advice):
  * HMRC treats crypto as 'cryptoassets' — capital gains tax on disposal,
    income tax on staking/airdrops in trade.
  * Section 104 pooled cost basis (share pooling) is the default — same-day rule
    + 30-day 'bed and breakfasting' rule overlay.
  * Annual CGT exemption (£3,000 for 2024/25 — recheck annually).
  * No long/short term distinction.

This module is a scaffold: the rule structure is correct, but pooling math
and the 30-day rule are not yet implemented (pending lot-tracking integration).
"""
from __future__ import annotations

from typing import Dict, Optional, TYPE_CHECKING

from ...canonical import Transaction, TransactionType, TaxTreatment, CostBasisMethod
from ..engine import JurisdictionRules, ComplianceResult

if TYPE_CHECKING:
    from ...cost_basis import Disposal
from .us import (
    ORDINARY_INCOME_TYPES,
    DISPOSITION_TYPES,
    ACQUISITION_TYPES,
    NON_TAXABLE_TRANSFER_TYPES,
)


class UKRules(JurisdictionRules):
    country_code = "UK"
    display_name = "United Kingdom (HMRC)"
    default_cost_basis = CostBasisMethod.SHARE_POOLING
    long_term_threshold_days = 0  # not applicable
    reporting_currency = "GBP"

    def evaluate(self, tx: Transaction,
                 holding_periods: Dict[str, int] | None = None,
                 disposal: Optional["Disposal"] = None,
                 ) -> ComplianceResult:
        result = ComplianceResult(transaction_id=tx.id)

        if tx.type in ORDINARY_INCOME_TYPES:
            result.treatments.append(TaxTreatment.ORDINARY_INCOME)

        elif tx.type in DISPOSITION_TYPES:
            if disposal is not None and disposal.matches:
                # All UK disposals net to a single capital-gain figure
                # regardless of long/short. We use CAPITAL_GAIN_SHORT as the
                # canonical "taxable capital gain" bucket since UK doesn't
                # split by holding period.
                result.treatments.append(TaxTreatment.CAPITAL_GAIN_SHORT)
                rules_used = sorted({m.rule for m in disposal.matches})
                for r in rules_used:
                    result.flags.append(f"matched:{r}")
                result.flags.append("subtract_annual_cgt_exemption")
                if any("shortfall" in n for n in disposal.notes):
                    result.flags.append("disposal_shortfall_no_basis")
            else:
                result.treatments.append(TaxTreatment.NEEDS_REVIEW)
                result.flags.append("apply_section_104_pool")
                result.flags.append("check_30_day_bed_and_breakfast_rule")
                result.flags.append("subtract_annual_cgt_exemption")

        elif tx.type in ACQUISITION_TYPES:
            result.flags.append("add_to_section_104_pool")

        elif tx.type in NON_TAXABLE_TRANSFER_TYPES:
            if tx.is_internal_transfer():
                result.treatments.append(TaxTreatment.NON_TAXABLE_TRANSFER)
            else:
                result.treatments.append(TaxTreatment.NEEDS_REVIEW)

        else:
            result.treatments.append(TaxTreatment.NEEDS_REVIEW)
            result.flags.append(f"unhandled_type:{tx.type.value}")

        return result
