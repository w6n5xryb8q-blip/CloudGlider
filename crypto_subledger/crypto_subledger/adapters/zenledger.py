"""ZenLedger CSV adapter — scaffold.

ZenLedger's "Transaction History" export uses columns like:
    Timestamp, Type, IN Amount, IN Currency, OUT Amount, OUT Currency,
    Fee Amount, Fee Currency, Exchange(optional), US Equivalent, Txid

This is a stub: the structure mirrors KoinlyAdapter and is filled in to the
extent needed for compliance tests, but full coverage of every ZenLedger
transaction subtype is left as follow-up work.
"""
from __future__ import annotations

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
from .koinly import _classify, _dec

ZEN_TYPE_MAP = {
    "buy": TransactionType.BUY,
    "sell": TransactionType.SELL,
    "trade": TransactionType.TRADE,
    "send": TransactionType.TRANSFER_OUT,
    "receive": TransactionType.TRANSFER_IN,
    "staking": TransactionType.STAKING_REWARD,
    "mining": TransactionType.MINING_REWARD,
    "airdrop": TransactionType.AIRDROP,
    "interest": TransactionType.INTEREST,
    "gift_received": TransactionType.GIFT_RECEIVED,
    "gift_sent": TransactionType.GIFT_SENT,
}


class ZenLedgerAdapter(CSVAdapter):
    source_name = "zenledger"

    @property
    def expected_columns(self) -> set[str]:
        return {"Timestamp", "Type", "IN Amount", "IN Currency",
                "OUT Amount", "OUT Currency"}

    def parse_row(self, row: Dict[str, str], client_id: str,
                  reporting_currency: str) -> Optional[Transaction]:
        ts = dateparser.parse(row["Timestamp"])
        raw_type = (row.get("Type") or "").strip().lower()
        tx_type = ZEN_TYPE_MAP.get(raw_type, TransactionType.UNKNOWN)

        in_amt = _dec(row.get("IN Amount", ""))
        in_cur = (row.get("IN Currency") or "").upper()
        out_amt = _dec(row.get("OUT Amount", ""))
        out_cur = (row.get("OUT Currency") or "").upper()
        fee_amt = _dec(row.get("Fee Amount", ""))
        fee_cur = (row.get("Fee Currency") or "").upper()
        usd = _dec(row.get("US Equivalent", ""))

        legs: list[Leg] = []
        usd_money = (Money(amount=usd, asset="USD", asset_class=AssetClass.FIAT)
                     if usd is not None else None)
        if out_amt and out_cur:
            legs.append(Leg(direction=Direction.OUT,
                            money=Money(amount=out_amt, asset=out_cur,
                                        asset_class=_classify(out_cur)),
                            fiat_value=usd_money))
        if in_amt and in_cur:
            legs.append(Leg(direction=Direction.IN,
                            money=Money(amount=in_amt, asset=in_cur,
                                        asset_class=_classify(in_cur)),
                            fiat_value=usd_money))

        if not legs:
            return None

        fees: list[Fee] = []
        if fee_amt and fee_cur:
            fees.append(Fee(amount=Money(amount=fee_amt, asset=fee_cur,
                                         asset_class=_classify(fee_cur))))

        return Transaction(
            client_id=client_id,
            source=self.source_name,
            timestamp=ts,
            type=tx_type,
            legs=legs,
            fees=fees,
            tx_hash=row.get("Txid") or None,
            reporting_currency=reporting_currency,
        )
