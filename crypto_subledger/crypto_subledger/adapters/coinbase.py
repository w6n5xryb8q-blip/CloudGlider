"""Coinbase retail CSV adapter (Transaction History export).

Columns (typical):
    Timestamp, Transaction Type, Asset, Quantity Transacted,
    Spot Price Currency, Spot Price at Transaction, Subtotal, Total (inclusive of fees),
    Fees, Notes
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Dict, Optional

from dateutil import parser as dateparser

from ..canonical import (
    Transaction,
    TransactionType,
    Leg,
    Money,
    Fee,
    Direction,
    AssetClass,
)
from .base import CSVAdapter
from .koinly import _classify, _dec  # reuse helpers

COINBASE_TYPE_MAP = {
    "buy": TransactionType.BUY,
    "advanced trade buy": TransactionType.BUY,
    "sell": TransactionType.SELL,
    "advanced trade sell": TransactionType.SELL,
    "convert": TransactionType.TRADE,
    "send": TransactionType.TRANSFER_OUT,
    "receive": TransactionType.TRANSFER_IN,
    "deposit": TransactionType.DEPOSIT,
    "withdrawal": TransactionType.WITHDRAWAL,
    "rewards income": TransactionType.STAKING_REWARD,
    "staking income": TransactionType.STAKING_REWARD,
    "learning reward": TransactionType.AIRDROP,
    "coinbase earn": TransactionType.AIRDROP,
    "interest": TransactionType.INTEREST,
}


class CoinbaseAdapter(CSVAdapter):
    source_name = "coinbase"

    @property
    def expected_columns(self) -> set[str]:
        return {"Timestamp", "Transaction Type", "Asset", "Quantity Transacted"}

    def parse_row(self, row: Dict[str, str], client_id: str,
                  reporting_currency: str) -> Optional[Transaction]:
        ts: datetime = dateparser.parse(row["Timestamp"])
        raw_type = (row.get("Transaction Type") or "").strip().lower()
        tx_type = COINBASE_TYPE_MAP.get(raw_type, TransactionType.UNKNOWN)

        asset = (row.get("Asset") or "").strip().upper()
        qty = _dec(row.get("Quantity Transacted", ""))
        if not asset or qty is None:
            return None

        spot_currency = (row.get("Spot Price Currency") or reporting_currency).upper()
        spot_price = _dec(row.get("Spot Price at Transaction", ""))
        subtotal = _dec(row.get("Subtotal", ""))
        total = _dec(row.get("Total (inclusive of fees and/or spread)", "")) \
            or _dec(row.get("Total (inclusive of fees)", ""))
        fee_amt = _dec(row.get("Fees", "")) or _dec(row.get("Fees and/or Spread", ""))
        notes = row.get("Notes") or None

        # Compute fiat value of the crypto leg.
        fiat_for_asset: Optional[Money] = None
        if subtotal is not None:
            fiat_for_asset = Money(amount=subtotal, asset=spot_currency,
                                   asset_class=AssetClass.FIAT)
        elif spot_price is not None:
            fiat_for_asset = Money(amount=spot_price * qty, asset=spot_currency,
                                   asset_class=AssetClass.FIAT)

        legs: list[Leg] = []

        if tx_type in (TransactionType.BUY,):
            # crypto in, fiat out
            legs.append(Leg(direction=Direction.IN,
                            money=Money(amount=qty, asset=asset,
                                        asset_class=_classify(asset)),
                            fiat_value=fiat_for_asset))
            if total is not None:
                legs.append(Leg(direction=Direction.OUT,
                                money=Money(amount=total, asset=spot_currency,
                                            asset_class=AssetClass.FIAT)))
        elif tx_type in (TransactionType.SELL,):
            # crypto out, fiat in
            legs.append(Leg(direction=Direction.OUT,
                            money=Money(amount=qty, asset=asset,
                                        asset_class=_classify(asset)),
                            fiat_value=fiat_for_asset))
            if total is not None:
                legs.append(Leg(direction=Direction.IN,
                                money=Money(amount=total, asset=spot_currency,
                                            asset_class=AssetClass.FIAT)))
        elif tx_type in (TransactionType.TRANSFER_OUT,
                         TransactionType.WITHDRAWAL):
            legs.append(Leg(direction=Direction.OUT,
                            money=Money(amount=qty, asset=asset,
                                        asset_class=_classify(asset)),
                            fiat_value=fiat_for_asset))
        elif tx_type in (TransactionType.TRANSFER_IN,
                         TransactionType.DEPOSIT,
                         TransactionType.STAKING_REWARD,
                         TransactionType.AIRDROP,
                         TransactionType.INTEREST):
            legs.append(Leg(direction=Direction.IN,
                            money=Money(amount=qty, asset=asset,
                                        asset_class=_classify(asset)),
                            fiat_value=fiat_for_asset))
        else:
            # Unknown / Convert: treat as a single leg, mark for review.
            legs.append(Leg(direction=Direction.IN,
                            money=Money(amount=qty, asset=asset,
                                        asset_class=_classify(asset)),
                            fiat_value=fiat_for_asset))

        fees: list[Fee] = []
        if fee_amt:
            fees.append(Fee(amount=Money(amount=fee_amt, asset=spot_currency,
                                         asset_class=AssetClass.FIAT),
                            paid_to="exchange"))

        return Transaction(
            client_id=client_id,
            source=self.source_name,
            timestamp=ts,
            type=tx_type,
            legs=legs,
            fees=fees,
            notes=notes,
            reporting_currency=reporting_currency,
        )
