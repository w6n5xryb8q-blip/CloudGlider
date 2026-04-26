from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Dict, Iterable

from ..canonical import Transaction, TaxTreatment, CostBasisMethod


@dataclass
class ComplianceResult:
    """Per-transaction compliance output. Mutates the Transaction in place too."""

    transaction_id: str
    treatments: List[TaxTreatment] = field(default_factory=list)
    flags: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)


class JurisdictionRules(ABC):
    """A jurisdiction implements this to declare its rules.

    Each `evaluate` call sees one canonical transaction and returns the tax
    treatments that apply, plus any compliance flags an accountant should review.
    """

    country_code: str = "??"
    display_name: str = "Unknown"
    default_cost_basis: CostBasisMethod = CostBasisMethod.FIFO
    long_term_threshold_days: int = 365
    reporting_currency: str = "USD"

    @abstractmethod
    def evaluate(self, tx: Transaction,
                 holding_periods: Dict[str, int] | None = None
                 ) -> ComplianceResult:
        """Return treatments + flags for a single transaction.

        `holding_periods` (optional) maps asset → days since acquisition lot,
        used for long/short term classification when the engine has cost-basis
        context. Adapters that don't track lots can omit it; rules degrade to
        flagging for review.
        """


class ComplianceEngine:
    """Applies a JurisdictionRules implementation across a batch of transactions.

    Cross-border clients can supply multiple jurisdictions; the engine runs each
    and stores treatments per jurisdiction so the accountant can compare.
    """

    def __init__(self, rules: JurisdictionRules):
        self.rules = rules

    def apply(self, transactions: Iterable[Transaction]
              ) -> List[ComplianceResult]:
        results = []
        for tx in transactions:
            result = self.rules.evaluate(tx)
            tx.tax_treatments = list(result.treatments)
            tx.compliance_flags = list(result.flags)
            results.append(result)
        return results
