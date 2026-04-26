"""CoinTracker CSV adapter — scaffold.

CoinTracker export columns:
    Date, Received Quantity, Received Currency, Sent Quantity, Sent Currency,
    Fee Amount, Fee Currency, Tag
"""
from __future__ import annotations

from typing import Dict, Optional

from dateutil import parser as dateparser

from ..canonical import (
    Transaction,
    TransactionType,
    Leg,
    Money,
    Fee,
    Direction,
)
from .base import CSVAdapter
from .koinly import _classify, _dec

COINTRACKER_TAG_MAP = {
    "staked": TransactionType.STAKING_REWARD,
    "mined": TransactionType.MINING_REWARD,
    "airdrop": TransactionType.AIRDROP,
    "gift": TransactionType.GIFT_RECEIVED,
    "lost": TransactionType.LOST,
    "interest": TransactionType.INTEREST,
}


class CoinTrackerAdapter(CSVAdapter):
    source_name = "cointracker"

    @property
    def expected_columns(self) -> set[str]:
        return {"Date", "Received Quantity", "Received Currency",
                "Sent Quantity", "Sent Currency"}

    def parse_row(self, row: Dict[str, str], client_id: str,
                  reporting_currency: str) -> Optional[Transaction]:
        ts = dateparser.parse(row["Date"])
        recv_amt = _dec(row.get("Received Quantity", ""))
        recv_cur = (row.get("Received Currency") or "").upper()
        sent_amt = _dec(row.get("Sent Quantity", ""))
        sent_cur = (row.get("Sent Currency") or "").upper()
        fee_amt = _dec(row.get("Fee Amount", ""))
        fee_cur = (row.get("Fee Currency") or "").upper()
        tag = (row.get("Tag") or "").strip().lower()

        if tag in COINTRACKER_TAG_MAP:
            tx_type = COINTRACKER_TAG_MAP[tag]
        elif sent_amt and recv_amt:
            tx_type = TransactionType.TRADE
        elif recv_amt:
            tx_type = TransactionType.TRANSFER_IN
        elif sent_amt:
            tx_type = TransactionType.TRANSFER_OUT
        else:
            return None

        legs: list[Leg] = []
        if sent_amt and sent_cur:
            legs.append(Leg(direction=Direction.OUT,
                            money=Money(amount=sent_amt, asset=sent_cur,
                                        asset_class=_classify(sent_cur))))
        if recv_amt and recv_cur:
            legs.append(Leg(direction=Direction.IN,
                            money=Money(amount=recv_amt, asset=recv_cur,
                                        asset_class=_classify(recv_cur))))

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
            reporting_currency=reporting_currency,
        )
