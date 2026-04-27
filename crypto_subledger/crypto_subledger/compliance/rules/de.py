"""Germany — BZSt scaffold.

Notes (paraphrased, not legal advice):
  * Private sale rules (§23 EStG): crypto held >1 year → tax-free disposal.
  * <1 year → ordinary income tax rate, with €1,000 annual exemption (2024+).
  * Staking/lending: extends speculative holding period interpretation evolved;
    BMF 2022 letter states no extension to 10 years for staked assets.
  * Mining: ordinary business income.

Scaffold only: full §23 chronology + FIFO-by-wallet enforcement is left as
follow-up work.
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
    NON_TAXABLE_TRANSFER_TYPES,
)


class DERules(JurisdictionRules):
    country_code = "DE"
    display_name = "Germany (BZSt)"
    default_cost_basis = CostBasisMethod.FIFO
    long_term_threshold_days = 365
    reporting_currency = "EUR"

    def evaluate(self, tx: Transaction,
                 holding_periods: Dict[str, int] | None = None,
                 disposal: Optional["Disposal"] = None,
                 ) -> ComplianceResult:
        result = ComplianceResult(transaction_id=tx.id)
        holding_periods = holding_periods or {}

        if tx.type in ORDINARY_INCOME_TYPES:
            result.treatments.append(TaxTreatment.ORDINARY_INCOME)

        elif tx.type in DISPOSITION_TYPES:
            for leg in [l for l in tx.legs if l.direction.value == "out"]:
                days = holding_periods.get(leg.money.asset)
                if days is None:
                    result.treatments.append(TaxTreatment.NEEDS_REVIEW)
                    result.flags.append(
                        f"holding_period_unknown:{leg.money.asset}")
                elif days > self.long_term_threshold_days:
                    result.treatments.append(TaxTreatment.NON_TAXABLE_TRANSFER)
                    result.flags.append("private_sale_over_1yr_tax_free_§23")
                else:
                    result.treatments.append(TaxTreatment.CAPITAL_GAIN_SHORT)
                    result.flags.append("apply_eur_1000_exemption")

        elif tx.type in NON_TAXABLE_TRANSFER_TYPES:
            if tx.is_internal_transfer():
                result.treatments.append(TaxTreatment.NON_TAXABLE_TRANSFER)
            else:
                result.treatments.append(TaxTreatment.NEEDS_REVIEW)

        else:
            result.treatments.append(TaxTreatment.NEEDS_REVIEW)
            result.flags.append(f"unhandled_type:{tx.type.value}")

        return result
