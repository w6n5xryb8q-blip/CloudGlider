"""ZenLedger CSV adapter — full implementation.

ZenLedger's "Transaction History" export columns:
    Timestamp, Type, IN Amount, IN Currency, OUT Amount, OUT Currency,
    Fee Amount, Fee Currency, Exchange, US Equivalent, Txid

ZenLedger conventions:
  * BUY:    IN=crypto, OUT=fiat
  * SELL:   OUT=crypto, IN=fiat
  * TRADE:  OUT=crypto, IN=crypto (no fiat leg)
  * SEND/RECEIVE: one leg each; Exchange="Self Transfer" → internal
  * US Equivalent: USD FMV of the crypto at tx time. For BUY/SELL it
    represents the crypto leg value; for trades it's the IN crypto.
  * Fee Currency is often the same asset as OUT (network gas fee).
  * DeFi types are emitted as "DEFI" with a sub-type in the Description
    column (swap, deposit, withdraw, stake, unstake, claim) — parsed below.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Dict, Optional, Tuple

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

# -------------------------------------------------------------------
# ZenLedger transaction type → canonical type
# All documented ZenLedger labels (case-insensitive, strip-safe).
# -------------------------------------------------------------------
ZEN_TYPE_MAP: Dict[str, TransactionType] = {
    "buy": TransactionType.BUY,
    "sell": TransactionType.SELL,
    "trade": TransactionType.TRADE,
    "swap": TransactionType.DEFI_SWAP,
    "exchange": TransactionType.TRADE,
    "convert": TransactionType.TRADE,
    "send": TransactionType.TRANSFER_OUT,
    "receive": TransactionType.TRANSFER_IN,
    "transfer": TransactionType.TRANSFER_IN,   # direction resolved from legs
    "staking": TransactionType.STAKING_REWARD,
    "staking reward": TransactionType.STAKING_REWARD,
    "staking rewards": TransactionType.STAKING_REWARD,
    "mining": TransactionType.MINING_REWARD,
    "mining reward": TransactionType.MINING_REWARD,
    "airdrop": TransactionType.AIRDROP,
    "fork": TransactionType.FORK,
    "hard fork": TransactionType.FORK,
    "interest": TransactionType.INTEREST,
    "lending interest": TransactionType.LENDING_INTEREST,
    "income": TransactionType.INCOME,
    "payment": TransactionType.INCOME,
    "gift received": TransactionType.GIFT_RECEIVED,
    "gift sent": TransactionType.GIFT_SENT,
    "donation": TransactionType.DONATION,
    "lost": TransactionType.LOST,
    "stolen": TransactionType.STOLEN,
    "nft buy": TransactionType.NFT_BUY,
    "nft sell": TransactionType.NFT_SELL,
    "nft mint": TransactionType.NFT_MINT,
    "defi deposit": TransactionType.DEFI_DEPOSIT,
    "defi withdraw": TransactionType.DEFI_WITHDRAW,
    "defi swap": TransactionType.DEFI_SWAP,
    "defi stake": TransactionType.DEFI_DEPOSIT,
    "defi unstake": TransactionType.DEFI_WITHDRAW,
    "defi claim": TransactionType.STAKING_REWARD,
    "borrow": TransactionType.BORROW,
    "repay": TransactionType.REPAY,
    "liquidation": TransactionType.LIQUIDATION,
    "expense": TransactionType.EXPENSE,
    "fee": TransactionType.FEE,
}

# Exchanges/wallets that ZenLedger marks as "self" transfers.
_INTERNAL_EXCHANGE_LABELS = {
    "self transfer",
    "internal transfer",
    "self",
    "wallet",
    "transfer",
}


def _is_internal(exchange: str) -> bool:
    return exchange.strip().lower() in _INTERNAL_EXCHANGE_LABELS


def _resolve_defi_subtype(raw_type: str, description: str) -> TransactionType:
    """ZenLedger sometimes emits 'DEFI' with a sub-type in Description."""
    desc = (description or "").strip().lower()
    subtype_map = {
        "swap": TransactionType.DEFI_SWAP,
        "deposit": TransactionType.DEFI_DEPOSIT,
        "withdraw": TransactionType.DEFI_WITHDRAW,
        "stake": TransactionType.DEFI_DEPOSIT,
        "unstake": TransactionType.DEFI_WITHDRAW,
        "claim": TransactionType.STAKING_REWARD,
        "borrow": TransactionType.BORROW,
        "repay": TransactionType.REPAY,
    }
    for kw, tt in subtype_map.items():
        if kw in desc:
            return tt
    return TransactionType.UNKNOWN


def _fiat_value_for_leg(
    direction: Direction,
    usd: Optional[Decimal],
    tx_type: TransactionType,
) -> Optional[Money]:
    """
    ZenLedger reports a single US Equivalent for the whole tx. We attach it
    to the most meaningful leg depending on transaction type:
      - BUY / income types: fiat value goes on the IN (crypto) leg
      - SELL: fiat value goes on the OUT (crypto) leg
      - TRADE / DEFI_SWAP: fiat value goes on the IN leg (proceeds)
      - transfers: fiat value goes on whichever leg exists
    """
    if usd is None:
        return None

    attach_to_in = tx_type in {
        TransactionType.BUY,
        TransactionType.TRADE,
        TransactionType.DEFI_SWAP,
        TransactionType.STAKING_REWARD,
        TransactionType.MINING_REWARD,
        TransactionType.AIRDROP,
        TransactionType.FORK,
        TransactionType.INTEREST,
        TransactionType.LENDING_INTEREST,
        TransactionType.INCOME,
        TransactionType.GIFT_RECEIVED,
        TransactionType.TRANSFER_IN,
        TransactionType.DEPOSIT,
        TransactionType.NFT_BUY,
        TransactionType.DEFI_DEPOSIT,
        TransactionType.DEFI_WITHDRAW,
    }
    attach_to_out = tx_type in {
        TransactionType.SELL,
        TransactionType.GIFT_SENT,
        TransactionType.DONATION,
        TransactionType.TRANSFER_OUT,
        TransactionType.WITHDRAWAL,
        TransactionType.NFT_SELL,
    }

    should_attach = (
        (attach_to_in and direction == Direction.IN)
        or (attach_to_out and direction == Direction.OUT)
        or (not attach_to_in and not attach_to_out)  # unknown: attach to any
    )
    if not should_attach:
        return None
    return Money(amount=usd, asset="USD", asset_class=AssetClass.FIAT)


class ZenLedgerAdapter(CSVAdapter):
    source_name = "zenledger"

    @property
    def expected_columns(self) -> set[str]:
        return {"Timestamp", "Type", "IN Amount", "IN Currency",
                "OUT Amount", "OUT Currency"}

    def _parse_type(self, raw_type: str, description: str) -> TransactionType:
        key = raw_type.strip().lower()
        if key == "defi":
            return _resolve_defi_subtype(key, description)
        return ZEN_TYPE_MAP.get(key, TransactionType.UNKNOWN)

    def _build_party(self, exchange: str, is_internal: bool) -> Optional[Party]:
        name = exchange.strip() if exchange and exchange.strip() else None
        if name is None:
            return None
        return Party(name=name, custodian=name.lower(), is_internal=is_internal)

    def parse_row(self, row: Dict[str, str], client_id: str,
                  reporting_currency: str) -> Optional[Transaction]:
        ts = dateparser.parse(row["Timestamp"])
        raw_type = (row.get("Type") or "").strip()
        description = row.get("Description", "") or row.get("Notes", "") or ""
        tx_type = self._parse_type(raw_type, description)

        in_amt = _dec(row.get("IN Amount", ""))
        in_cur = (row.get("IN Currency") or "").strip().upper()
        out_amt = _dec(row.get("OUT Amount", ""))
        out_cur = (row.get("OUT Currency") or "").strip().upper()
        fee_amt = _dec(row.get("Fee Amount", ""))
        fee_cur = (row.get("Fee Currency") or "").strip().upper()
        exchange = (row.get("Exchange") or "").strip()
        usd = _dec(row.get("US Equivalent", ""))
        tx_hash = row.get("Txid") or row.get("TxHash") or None

        internal = _is_internal(exchange)
        party = self._build_party(exchange, is_internal=internal)

        # For BUY/SELL, ZenLedger always puts the fiat on the non-crypto side.
        # We drop the raw fiat leg and keep only the crypto leg (plus fiat_value).
        if tx_type == TransactionType.BUY:
            # IN = crypto, OUT = fiat — synthesize as single crypto-in + fiat_value
            if in_amt and in_cur and _classify(in_cur) != AssetClass.FIAT:
                fiat_side = Money(amount=usd, asset="USD", asset_class=AssetClass.FIAT) if usd else None
                # also try out_cur fiat if reporting_currency matches
                if fiat_side is None and out_amt and out_cur and _classify(out_cur) == AssetClass.FIAT:
                    fiat_side = Money(amount=out_amt, asset=out_cur, asset_class=AssetClass.FIAT)
                crypto_leg = Leg(direction=Direction.IN,
                                 money=Money(amount=in_amt, asset=in_cur,
                                             asset_class=_classify(in_cur)),
                                 fiat_value=fiat_side,
                                 party=party)
                fiat_out_leg = None
                if out_amt and out_cur and _classify(out_cur) == AssetClass.FIAT:
                    fiat_out_leg = Leg(direction=Direction.OUT,
                                       money=Money(amount=out_amt, asset=out_cur,
                                                   asset_class=AssetClass.FIAT))
                legs = [crypto_leg] + ([fiat_out_leg] if fiat_out_leg else [])
            else:
                legs = []

        elif tx_type == TransactionType.SELL:
            # OUT = crypto, IN = fiat
            if out_amt and out_cur and _classify(out_cur) != AssetClass.FIAT:
                fiat_side = Money(amount=usd, asset="USD", asset_class=AssetClass.FIAT) if usd else None
                if fiat_side is None and in_amt and in_cur and _classify(in_cur) == AssetClass.FIAT:
                    fiat_side = Money(amount=in_amt, asset=in_cur, asset_class=AssetClass.FIAT)
                crypto_leg = Leg(direction=Direction.OUT,
                                 money=Money(amount=out_amt, asset=out_cur,
                                             asset_class=_classify(out_cur)),
                                 fiat_value=fiat_side,
                                 party=party)
                fiat_in_leg = None
                if in_amt and in_cur and _classify(in_cur) == AssetClass.FIAT:
                    fiat_in_leg = Leg(direction=Direction.IN,
                                      money=Money(amount=in_amt, asset=in_cur,
                                                  asset_class=AssetClass.FIAT))
                legs = [crypto_leg] + ([fiat_in_leg] if fiat_in_leg else [])
            else:
                legs = []

        else:
            # All other types: build legs from whatever IN/OUT is present.
            legs = []
            if out_amt and out_cur:
                legs.append(Leg(
                    direction=Direction.OUT,
                    money=Money(amount=out_amt, asset=out_cur,
                                asset_class=_classify(out_cur)),
                    fiat_value=_fiat_value_for_leg(Direction.OUT, usd, tx_type),
                    party=party if tx_type == TransactionType.TRANSFER_OUT else None,
                ))
            if in_amt and in_cur:
                legs.append(Leg(
                    direction=Direction.IN,
                    money=Money(amount=in_amt, asset=in_cur,
                                asset_class=_classify(in_cur)),
                    fiat_value=_fiat_value_for_leg(Direction.IN, usd, tx_type),
                    party=party if tx_type == TransactionType.TRANSFER_IN else None,
                ))

        if not legs:
            return None

        fees: list[Fee] = []
        if fee_amt and fee_cur:
            fees.append(Fee(
                amount=Money(amount=fee_amt, asset=fee_cur,
                             asset_class=_classify(fee_cur)),
                paid_to="network" if not exchange else exchange.lower(),
            ))

        return Transaction(
            client_id=client_id,
            source=self.source_name,
            source_tx_id=tx_hash,
            timestamp=ts,
            type=tx_type,
            legs=legs,
            fees=fees,
            tx_hash=tx_hash,
            notes=description or None,
            reporting_currency=reporting_currency,
        )
