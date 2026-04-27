from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Dict, Iterable, Optional, TYPE_CHECKING

from ..canonical import Transaction, TaxTreatment, CostBasisMethod

if TYPE_CHECKING:
    from ..cost_basis import CostBasisEngine, Disposal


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
                 holding_periods: Dict[str, int] | None = None,
                 disposal: Optional["Disposal"] = None,
                 ) -> ComplianceResult:
        """Return treatments + flags for a single transaction.

        `holding_periods` maps asset → days since the oldest open lot, used
        as a coarse hint when no per-disposal lot match is available.
        `disposal` is the per-transaction Disposal record produced by a
        CostBasisEngine pass (preferred when present; gives precise long/
        short classification per matched lot).
        """


class ComplianceEngine:
    """Applies a JurisdictionRules implementation across a batch of transactions.

    Cross-border clients can supply multiple jurisdictions; the engine runs each
    and stores treatments per jurisdiction so the accountant can compare.

    When `cost_basis` is supplied, the engine first runs the full cost-basis
    pass, then evaluates compliance per-tx with the resulting Disposal record
    available to the rule. This is what unlocks accurate long/short
    classification (US) and pooled cost (UK).
    """

    def __init__(self, rules: JurisdictionRules,
                 cost_basis: Optional["CostBasisEngine"] = None):
        self.rules = rules
        self.cost_basis = cost_basis
        self.disposals: List["Disposal"] = []

    def apply(self, transactions: Iterable[Transaction]
              ) -> List[ComplianceResult]:
        txs = list(transactions)
        disposals_by_tx: Dict[str, "Disposal"] = {}
        if self.cost_basis is not None:
            self.disposals = self.cost_basis.process(txs)
            for d in self.disposals:
                # Multiple disposal legs per tx are possible (rare); keep first.
                disposals_by_tx.setdefault(d.transaction_id, d)

        results: List[ComplianceResult] = []
        for tx in txs:
            holding = (self.cost_basis.holding_periods_at(tx.timestamp)
                       if self.cost_basis is not None else None)
            disposal = disposals_by_tx.get(tx.id)
            result = self.rules.evaluate(tx, holding_periods=holding,
                                         disposal=disposal)
            tx.tax_treatments = list(result.treatments)
            tx.compliance_flags = list(result.flags)
            results.append(result)
        return results
