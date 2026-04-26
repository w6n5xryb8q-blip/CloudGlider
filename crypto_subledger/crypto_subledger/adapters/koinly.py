"""Koinly CSV adapter.

Koinly's universal export columns (as of 2024 export):
    Date, Sent Amount, Sent Currency, Received Amount, Received Currency,
    Fee Amount, Fee Currency, Net Worth Amount, Net Worth Currency,
    Label, Description, TxHash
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

KOINLY_LABEL_MAP = {
    "": None,  # decided by direction
    "reward": TransactionType.STAKING_REWARD,
    "staking": TransactionType.STAKING_REWARD,
    "mining": TransactionType.MINING_REWARD,
    "airdrop": TransactionType.AIRDROP,
    "fork": TransactionType.FORK,
    "income": TransactionType.INCOME,
    "interest": TransactionType.INTEREST,
    "lending": TransactionType.LENDING_INTEREST,
    "gift": TransactionType.GIFT_RECEIVED,
    "gift sent": TransactionType.GIFT_SENT,
    "donation": TransactionType.DONATION,
    "lost": TransactionType.LOST,
    "stolen": TransactionType.STOLEN,
    "swap": TransactionType.TRADE,
    "trade": TransactionType.TRADE,
}

FIAT_TICKERS = {"USD", "EUR", "GBP", "CAD", "AUD", "JPY", "CHF", "SGD", "HKD", "NZD"}
STABLECOINS = {"USDT", "USDC", "DAI", "BUSD", "TUSD", "USDP", "GUSD", "FRAX"}


def _classify(asset: str) -> AssetClass:
    a = asset.upper()
    if a in FIAT_TICKERS:
        return AssetClass.FIAT
    if a in STABLECOINS:
        return AssetClass.STABLECOIN
    return AssetClass.CRYPTO


def _dec(s: str) -> Optional[Decimal]:
    s = (s or "").strip().replace(",", "")
    if not s:
        return None
    try:
        return Decimal(s)
    except Exception:
        return None


class KoinlyAdapter(CSVAdapter):
    source_name = "koinly"

    @property
    def expected_columns(self) -> set[str]:
        return {"Date", "Sent Amount", "Sent Currency",
                "Received Amount", "Received Currency"}

    def _infer_type(self, label: str, sent_amt: Optional[Decimal],
                    recv_amt: Optional[Decimal]) -> TransactionType:
        key = (label or "").strip().lower()
        if key in KOINLY_LABEL_MAP and KOINLY_LABEL_MAP[key] is not None:
            return KOINLY_LABEL_MAP[key]  # type: ignore[return-value]

        sent = sent_amt and sent_amt > 0
        recv = recv_amt and recv_amt > 0
        if sent and recv:
            return TransactionType.TRADE
        if recv and not sent:
            return TransactionType.TRANSFER_IN
        if sent and not recv:
            return TransactionType.TRANSFER_OUT
        return TransactionType.UNKNOWN

    def parse_row(self, row: Dict[str, str], client_id: str,
                  reporting_currency: str) -> Optional[Transaction]:
        ts: datetime = dateparser.parse(row["Date"])

        sent_amt = _dec(row.get("Sent Amount", ""))
        sent_cur = row.get("Sent Currency", "")
        recv_amt = _dec(row.get("Received Amount", ""))
        recv_cur = row.get("Received Currency", "")
        fee_amt = _dec(row.get("Fee Amount", ""))
        fee_cur = row.get("Fee Currency", "")
        net_worth = _dec(row.get("Net Worth Amount", ""))
        net_worth_cur = row.get("Net Worth Currency", "") or reporting_currency
        label = row.get("Label", "")
        tx_hash = row.get("TxHash", "") or None
        notes = row.get("Description", "") or None

        tx_type = self._infer_type(label, sent_amt, recv_amt)

        legs: list[Leg] = []
        if sent_amt and sent_cur:
            legs.append(Leg(
                direction=Direction.OUT,
                money=Money(amount=sent_amt, asset=sent_cur,
                            asset_class=_classify(sent_cur)),
                fiat_value=(Money(amount=net_worth, asset=net_worth_cur,
                                  asset_class=AssetClass.FIAT)
                            if net_worth is not None else None),
            ))
        if recv_amt and recv_cur:
            legs.append(Leg(
                direction=Direction.IN,
                money=Money(amount=recv_amt, asset=recv_cur,
                            asset_class=_classify(recv_cur)),
                fiat_value=(Money(amount=net_worth, asset=net_worth_cur,
                                  asset_class=AssetClass.FIAT)
                            if net_worth is not None else None),
            ))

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
            tx_hash=tx_hash,
            notes=notes,
            reporting_currency=reporting_currency,
        )
