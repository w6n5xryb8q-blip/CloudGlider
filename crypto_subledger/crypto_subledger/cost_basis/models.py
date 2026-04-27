from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import List, Optional


@dataclass
class Lot:
    """A single acquisition lot for cost-basis tracking.

    Each acquisition (BUY, income receipt, etc.) creates a Lot. Disposals
    consume Lot quantity per the chosen method (FIFO, LIFO, HIFO).

    The UK Section 104 pool uses a single 'pool lot' per asset that
    accumulates rather than tracking individual purchases.
    """
    asset: str
    quantity: Decimal
    cost_basis: Decimal       # in reporting currency (e.g. USD)
    acquired_at: datetime
    source_tx_id: Optional[str] = None  # canonical Transaction.id that created this lot
    is_pool: bool = False     # True for UK §104 pool aggregate lots

    @property
    def unit_cost(self) -> Decimal:
        if self.quantity == 0:
            return Decimal("0")
        return self.cost_basis / self.quantity


@dataclass
class LotMatch:
    """Records that `quantity` of an asset was matched against `lot` during
    a disposal. Multiple matches can sum to the disposal's total quantity."""
    lot: Lot
    quantity: Decimal
    cost_basis_consumed: Decimal
    rule: str  # "fifo", "lifo", "hifo", "same_day", "bnb_30day", "section_104"

    @property
    def holding_period_days(self) -> int:
        """Days between this lot's acquisition and 'now' is computed by the
        caller (Disposal.disposed_at - lot.acquired_at). Helper available on
        Disposal too."""
        return -1


@dataclass
class Disposal:
    """The realized result of a disposal-type transaction."""
    transaction_id: str
    asset: str
    quantity: Decimal
    proceeds: Decimal               # fiat received (or FMV of incoming asset for trades)
    cost_basis: Decimal             # sum of matched lot costs
    gain_loss: Decimal              # proceeds - cost_basis
    disposed_at: datetime
    matches: List[LotMatch] = field(default_factory=list)
    reporting_currency: str = "USD"
    notes: List[str] = field(default_factory=list)

    @property
    def has_long_term_portion(self) -> bool:
        """True if any matched lot was held > 365 days (US long-term test)."""
        return any(
            (self.disposed_at - m.lot.acquired_at).days > 365
            for m in self.matches
        )

    @property
    def is_fully_long_term(self) -> bool:
        return all(
            (self.disposed_at - m.lot.acquired_at).days > 365
            for m in self.matches
        )

    @property
    def weighted_holding_period_days(self) -> Optional[int]:
        if not self.matches:
            return None
        total = sum(m.quantity for m in self.matches)
        if total == 0:
            return None
        weighted = sum(
            m.quantity * Decimal((self.disposed_at - m.lot.acquired_at).days)
            for m in self.matches
        )
        return int(weighted / total)
