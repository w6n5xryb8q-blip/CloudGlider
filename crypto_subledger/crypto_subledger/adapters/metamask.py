"""MetaMask CSV adapter — scaffold.

MetaMask portfolio CSV export columns:
    Date, Status, Tx Hash, Action, Asset, Amount, Asset Address,
    From Address, To Address, Network, Gas Used (ETH), Gas Price (Gwei)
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
    AssetClass,
    Party,
)
from .base import CSVAdapter
from .koinly import _classify, _dec

METAMASK_ACTION_MAP = {
    "send": TransactionType.TRANSFER_OUT,
    "receive": TransactionType.TRANSFER_IN,
    "swap": TransactionType.DEFI_SWAP,
    "approve": TransactionType.UNKNOWN,
    "deposit": TransactionType.DEFI_DEPOSIT,
    "withdraw": TransactionType.DEFI_WITHDRAW,
}


class MetaMaskAdapter(CSVAdapter):
    source_name = "metamask"

    @property
    def expected_columns(self) -> set[str]:
        return {"Date", "Tx Hash", "Action", "Asset", "Amount"}

    def parse_row(self, row: Dict[str, str], client_id: str,
                  reporting_currency: str) -> Optional[Transaction]:
        ts = dateparser.parse(row["Date"])
        action = (row.get("Action") or "").strip().lower()
        tx_type = METAMASK_ACTION_MAP.get(action, TransactionType.UNKNOWN)
        if tx_type == TransactionType.UNKNOWN and action == "approve":
            return None  # token approvals aren't taxable

        asset = (row.get("Asset") or "").upper()
        amount = _dec(row.get("Amount", ""))
        if not asset or amount is None:
            return None

        chain = (row.get("Network") or "ethereum").lower()
        from_addr = row.get("From Address") or None
        to_addr = row.get("To Address") or None

        if tx_type in (TransactionType.TRANSFER_OUT,
                       TransactionType.DEFI_DEPOSIT):
            direction = Direction.OUT
            party = Party(address=to_addr, chain=chain) if to_addr else None
        else:
            direction = Direction.IN
            party = Party(address=from_addr, chain=chain) if from_addr else None

        leg = Leg(
            direction=direction,
            money=Money(amount=amount, asset=asset, asset_class=_classify(asset)),
            party=party,
        )

        gas_eth = _dec(row.get("Gas Used (ETH)", ""))
        fees: list[Fee] = []
        if gas_eth and gas_eth > 0:
            fees.append(Fee(amount=Money(amount=gas_eth, asset="ETH",
                                         asset_class=AssetClass.CRYPTO),
                            paid_to="network"))

        return Transaction(
            client_id=client_id,
            source=self.source_name,
            timestamp=ts,
            type=tx_type,
            legs=[leg],
            fees=fees,
            tx_hash=row.get("Tx Hash") or None,
            chain=chain,
            reporting_currency=reporting_currency,
        )
