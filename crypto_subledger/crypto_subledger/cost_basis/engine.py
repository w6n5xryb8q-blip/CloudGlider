from __future__ import annotations

from abc import ABC, abstractmethod
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from typing import Dict, Iterable, List, Optional, Tuple

from ..canonical import (
    Transaction,
    TransactionType,
    Direction,
    Leg,
)
from .models import Lot, LotMatch, Disposal


# Transaction types that create new acquisition lots.
ACQUISITION_TYPES = {
    TransactionType.BUY,
    TransactionType.NFT_BUY,
    TransactionType.NFT_MINT,
    TransactionType.STAKING_REWARD,
    TransactionType.MINING_REWARD,
    TransactionType.AIRDROP,
    TransactionType.FORK,
    TransactionType.INTEREST,
    TransactionType.LENDING_INTEREST,
    TransactionType.INCOME,
    TransactionType.GIFT_RECEIVED,
    TransactionType.TRANSFER_IN,    # only if external — handled below
    TransactionType.DEPOSIT,
}

# Transaction types that dispose of holdings.
DISPOSAL_TYPES = {
    TransactionType.SELL,
    TransactionType.NFT_SELL,
    TransactionType.GIFT_SENT,
    TransactionType.DONATION,
    TransactionType.LOST,
    TransactionType.STOLEN,
    TransactionType.TRANSFER_OUT,   # only if external
    TransactionType.WITHDRAWAL,     # only if external
}

# Transaction types that are both — disposes of OUT leg, acquires IN leg.
TRADE_TYPES = {
    TransactionType.TRADE,
    TransactionType.DEFI_SWAP,
}


class CostBasisEngine(ABC):
    """Base class for all cost-basis methods.

    Subclasses implement `match_disposal` (how to pick lots) and optionally
    override `add_lot` (e.g. UK pool aggregates instead of appending).
    """

    method_name: str = "abstract"

    def __init__(self, reporting_currency: str = "USD"):
        # asset → list of open lots (FIFO order: index 0 = oldest)
        self.lots: Dict[str, List[Lot]] = defaultdict(list)
        self.reporting_currency = reporting_currency
        self._all_disposals: List[Disposal] = []

    # ------------------------------------------------------------------ public

    def process(self, transactions: Iterable[Transaction]) -> List[Disposal]:
        """Walk the transactions in chronological order and emit disposals."""
        ordered = sorted(transactions, key=lambda t: t.timestamp)
        for tx in ordered:
            self._process_one(tx)
        return list(self._all_disposals)

    def holding_periods_at(self, when: datetime) -> Dict[str, int]:
        """Return per-asset 'oldest open lot age in days' as of `when`.

        Used by jurisdictions that need a holding-period hint for long/short
        classification (e.g. US §1222). Returns the *oldest* lot's age so
        FIFO disposers get long-term treatment when their oldest lot
        qualifies.
        """
        result: Dict[str, int] = {}
        for asset, lots in self.lots.items():
            if not lots:
                continue
            oldest = min(lot.acquired_at for lot in lots)
            result[asset] = (when - oldest).days
        return result

    # ------------------------------------------------------------------ hooks

    @abstractmethod
    def match_disposal(self, asset: str, quantity: Decimal,
                       disposed_at: datetime) -> List[LotMatch]:
        """Pick which lots to consume for a disposal. Mutate self.lots."""

    def add_lot(self, lot: Lot) -> None:
        """Default behavior: append. UK pool overrides to aggregate."""
        self.lots[lot.asset].append(lot)

    # ------------------------------------------------------------------ core

    def _process_one(self, tx: Transaction) -> None:
        # Internal transfers are no-ops — lots stay with the same client.
        if (tx.type in (TransactionType.TRANSFER_IN,
                        TransactionType.TRANSFER_OUT,
                        TransactionType.DEPOSIT,
                        TransactionType.WITHDRAWAL)
                and tx.is_internal_transfer()):
            return

        # Trades: dispose then acquire, both at the same FMV.
        if tx.type in TRADE_TYPES:
            out_leg = next((l for l in tx.legs if l.direction == Direction.OUT), None)
            in_leg = next((l for l in tx.legs if l.direction == Direction.IN), None)
            if out_leg is None or in_leg is None:
                return  # malformed; nothing to do
            proceeds = self._fiat_amount(out_leg) or self._fiat_amount(in_leg)
            if proceeds is not None:
                self._record_disposal(tx, out_leg, proceeds)
            # Acquisition side: cost basis = proceeds (FMV at trade time)
            new_basis = (self._fiat_amount(in_leg) or proceeds or Decimal("0"))
            self._record_acquisition(tx, in_leg, new_basis)
            return

        # Pure disposal
        if tx.type in DISPOSAL_TYPES:
            for leg in tx.legs:
                if leg.direction != Direction.OUT:
                    continue
                proceeds = self._fiat_amount(leg) or Decimal("0")
                self._record_disposal(tx, leg, proceeds)
            return

        # Pure acquisition
        if tx.type in ACQUISITION_TYPES:
            for leg in tx.legs:
                if leg.direction != Direction.IN:
                    continue
                basis = self._fiat_amount(leg) or Decimal("0")
                self._record_acquisition(tx, leg, basis)
            return

        # All other types (FEE, EXPENSE, etc.) — no lot effect.

    # -------------------------------------------------------------- internals

    def _fiat_amount(self, leg: Leg) -> Optional[Decimal]:
        if leg.fiat_value is None:
            return None
        return leg.fiat_value.amount

    def _record_acquisition(self, tx: Transaction, leg: Leg,
                            basis: Decimal) -> None:
        from ..canonical.enums import AssetClass
        # Don't track fiat as a "lot" — fiat is the reporting currency.
        if leg.money.asset_class == AssetClass.FIAT:
            return
        lot = Lot(
            asset=leg.money.asset,
            quantity=leg.money.amount,
            cost_basis=basis,
            acquired_at=tx.timestamp,
            source_tx_id=tx.id,
        )
        self.add_lot(lot)

    def _record_disposal(self, tx: Transaction, leg: Leg,
                         proceeds: Decimal) -> None:
        from ..canonical.enums import AssetClass
        if leg.money.asset_class == AssetClass.FIAT:
            return  # disposing fiat isn't a tax event
        asset = leg.money.asset
        qty = leg.money.amount
        matches = self.match_disposal(asset, qty, tx.timestamp)
        cost = sum((m.cost_basis_consumed for m in matches), Decimal("0"))
        disposal = Disposal(
            transaction_id=tx.id,
            asset=asset,
            quantity=qty,
            proceeds=proceeds,
            cost_basis=cost,
            gain_loss=proceeds - cost,
            disposed_at=tx.timestamp,
            matches=matches,
            reporting_currency=self.reporting_currency,
        )
        # Flag short-disposal: trying to sell more than the open lots cover.
        matched_qty = sum((m.quantity for m in matches), Decimal("0"))
        if matched_qty < qty:
            shortfall = qty - matched_qty
            disposal.notes.append(
                f"shortfall:{shortfall} {asset} disposed without basis"
            )
        self._all_disposals.append(disposal)
