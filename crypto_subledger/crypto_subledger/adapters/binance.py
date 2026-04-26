"""Binance CSV adapter — scaffold.

Binance "Transaction History" export columns:
    UTC_Time, Account, Operation, Coin, Change, Remark
"""
from __future__ import annotations

from typing import Dict, Optional

from dateutil import parser as dateparser

from ..canonical import (
    Transaction,
    TransactionType,
    Leg,
    Money,
    Direction,
)
from .base import CSVAdapter
from .koinly import _classify, _dec

BINANCE_OP_MAP = {
    "buy": TransactionType.BUY,
    "sell": TransactionType.SELL,
    "deposit": TransactionType.DEPOSIT,
    "withdraw": TransactionType.WITHDRAWAL,
    "transfer_in": TransactionType.TRANSFER_IN,
    "transfer_out": TransactionType.TRANSFER_OUT,
    "staking rewards": TransactionType.STAKING_REWARD,
    "savings interest": TransactionType.INTEREST,
    "distribution": TransactionType.AIRDROP,
    "fee": TransactionType.FEE,
    "commission rebate": TransactionType.INCOME,
}


class BinanceAdapter(CSVAdapter):
    source_name = "binance"

    @property
    def expected_columns(self) -> set[str]:
        return {"UTC_Time", "Operation", "Coin", "Change"}

    def parse_row(self, row: Dict[str, str], client_id: str,
                  reporting_currency: str) -> Optional[Transaction]:
        ts = dateparser.parse(row["UTC_Time"])
        op = (row.get("Operation") or "").strip().lower()
        coin = (row.get("Coin") or "").upper()
        change = _dec(row.get("Change", ""))
        if not coin or change is None:
            return None

        tx_type = BINANCE_OP_MAP.get(op, TransactionType.UNKNOWN)
        direction = Direction.IN if change > 0 else Direction.OUT
        leg = Leg(direction=direction,
                  money=Money(amount=abs(change), asset=coin,
                              asset_class=_classify(coin)))

        return Transaction(
            client_id=client_id,
            source=self.source_name,
            timestamp=ts,
            type=tx_type,
            legs=[leg],
            notes=row.get("Remark") or None,
            reporting_currency=reporting_currency,
        )
