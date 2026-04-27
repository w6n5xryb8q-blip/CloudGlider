"""FIFO / LIFO / HIFO cost-basis engines.

Each works on the same per-asset list of Lots. The only difference is which
lot is consumed first when a disposal arrives.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import List

from .engine import CostBasisEngine
from .models import Lot, LotMatch


def _consume_one_lot(lot: Lot, qty_needed: Decimal,
                     rule: str) -> tuple[LotMatch, Decimal]:
    """Consume up to `qty_needed` from `lot`. Returns (match, remaining_needed)."""
    take = min(lot.quantity, qty_needed)
    if lot.quantity == 0:
        # Should never happen if callers prune empty lots, but guard.
        return (LotMatch(lot=lot, quantity=Decimal("0"),
                         cost_basis_consumed=Decimal("0"), rule=rule),
                qty_needed)
    cost_share = (lot.cost_basis * take / lot.quantity)
    lot.quantity -= take
    lot.cost_basis -= cost_share
    return (LotMatch(lot=Lot(asset=lot.asset, quantity=take,
                             cost_basis=cost_share,
                             acquired_at=lot.acquired_at,
                             source_tx_id=lot.source_tx_id),
                     quantity=take,
                     cost_basis_consumed=cost_share,
                     rule=rule),
            qty_needed - take)


class _OrderedEngine(CostBasisEngine):
    """Shared body for FIFO/LIFO/HIFO. Subclass picks lot order."""

    method_name = "ordered"

    def _ordered_lots(self, lots: List[Lot]) -> List[Lot]:
        raise NotImplementedError

    def match_disposal(self, asset: str, quantity: Decimal,
                       disposed_at: datetime) -> List[LotMatch]:
        if quantity <= 0:
            return []
        lots = self.lots.get(asset, [])
        ordered = self._ordered_lots(lots)
        matches: List[LotMatch] = []
        remaining = quantity
        for lot in ordered:
            if remaining <= 0:
                break
            if lot.quantity <= 0:
                continue
            match, remaining = _consume_one_lot(lot, remaining, self.method_name)
            if match.quantity > 0:
                matches.append(match)
        # Prune fully-consumed lots to keep the list tidy.
        self.lots[asset] = [l for l in lots if l.quantity > 0]
        return matches


class FIFOEngine(_OrderedEngine):
    method_name = "fifo"

    def _ordered_lots(self, lots):
        # Already chronological because add_lot appends and we process txs
        # in chronological order.
        return list(lots)


class LIFOEngine(_OrderedEngine):
    method_name = "lifo"

    def _ordered_lots(self, lots):
        return list(reversed(lots))


class HIFOEngine(_OrderedEngine):
    method_name = "hifo"

    def _ordered_lots(self, lots):
        # Most expensive per-unit cost first → minimizes gain.
        return sorted(lots, key=lambda l: l.unit_cost, reverse=True)
