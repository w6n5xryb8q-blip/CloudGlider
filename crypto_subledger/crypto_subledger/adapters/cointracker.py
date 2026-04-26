"""CoinTracker CSV adapter — full implementation.

CoinTracker offers two export shapes:

  Standard transactions export:
      Date, Received Quantity, Received Currency,
      Sent Quantity, Sent Currency,
      Fee Amount, Fee Currency, Tag

  Tax Center / extended export adds (any subset of):
      USD Subtotal, USD Total, USD Spot Price,
      Tx Hash, Wallet, Notes

This adapter handles both — the extended columns are optional. Only the five
core columns are required for schema validation.

Behaviors:
  * Comprehensive tag map (15+ tags including 'ignored', 'donation', 'fork',
    'payment', etc.).
  * 'ignored' tag → row is skipped (CoinTracker users use this to suppress
    spam airdrops and dust).
  * BUY/SELL classification: when one leg is fiat and the other is crypto,
    the canonical type is BUY (crypto in / fiat out) or SELL (crypto out /
    fiat in). Otherwise crypto-to-crypto = TRADE.
  * Fiat valuation: USD Subtotal / USD Total attached as fiat_value on the
    crypto leg. Falls back to USD Spot Price * quantity when only the spot
    price is present.
  * Internal transfer detection via optional Wallet column with
    `client_wallets` constructor arg. Same pattern as Koinly/MetaMask.
  * Tx Hash propagated to source_tx_id when present.
  * Notes column captured.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Dict, Optional, Set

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


# ---------------------------------------------------------------------------
# Tag → canonical type
# ---------------------------------------------------------------------------

COINTRACKER_TAG_MAP: Dict[str, TransactionType] = {
    # income / rewards
    "staked": TransactionType.STAKING_REWARD,
    "staking": TransactionType.STAKING_REWARD,
    "mined": TransactionType.MINING_REWARD,
    "mining": TransactionType.MINING_REWARD,
    "airdrop": TransactionType.AIRDROP,
    "fork": TransactionType.FORK,
    "interest": TransactionType.INTEREST,
    "lending": TransactionType.LENDING_INTEREST,
    "income": TransactionType.INCOME,
    "payment": TransactionType.INCOME,
    # gifts / donations / loss
    "gift": TransactionType.GIFT_RECEIVED,
    "gift_received": TransactionType.GIFT_RECEIVED,
    "gift_sent": TransactionType.GIFT_SENT,
    "donation": TransactionType.DONATION,
    "lost": TransactionType.LOST,
    "stolen": TransactionType.STOLEN,
    # NFT
    "nft_buy": TransactionType.NFT_BUY,
    "nft_sell": TransactionType.NFT_SELL,
    "nft_mint": TransactionType.NFT_MINT,
}

# Tags that suppress the row entirely.
_IGNORE_TAGS = {"ignored", "ignore", "spam"}


def _parse_quantity(raw: str) -> Optional[Decimal]:
    """CoinTracker sometimes wraps quantities in quotes or uses commas."""
    if raw is None:
        return None
    s = raw.strip().replace(",", "").replace('"', "")
    if not s:
        return None
    try:
        return Decimal(s)
    except Exception:
        return None


def _row_usd_value(row: Dict[str, str], crypto_qty: Optional[Decimal]
                   ) -> Optional[Decimal]:
    """Resolve the USD value of the crypto side from whichever column is present.

    Order of preference: USD Total → USD Subtotal → USD Spot Price * quantity.
    """
    for col in ("USD Total", "USD Subtotal"):
        v = _parse_quantity(row.get(col, ""))
        if v is not None:
            return v
    spot = _parse_quantity(row.get("USD Spot Price", ""))
    if spot is not None and crypto_qty is not None:
        return (spot * crypto_qty).quantize(Decimal("0.01"))
    return None


class CoinTrackerAdapter(CSVAdapter):
    source_name = "cointracker"

    def __init__(self, client_wallets: Optional[Set[str]] = None):
        self.client_wallets = {w.strip().lower()
                               for w in (client_wallets or set())}

    @property
    def expected_columns(self) -> set[str]:
        return {"Date", "Received Quantity", "Received Currency",
                "Sent Quantity", "Sent Currency"}

    # ----------------------------------------------------------------- helpers

    def _is_internal(self, wallet: str) -> bool:
        return bool(wallet and wallet.strip().lower() in self.client_wallets)

    def _build_party(self, wallet: str) -> Optional[Party]:
        if not wallet:
            return None
        is_int = self._is_internal(wallet)
        return Party(
            name=wallet.strip(),
            custodian=wallet.strip().lower(),
            is_internal=is_int,
        )

    def _resolve_type(
        self,
        tag: str,
        sent_amt: Optional[Decimal],
        sent_cur: str,
        recv_amt: Optional[Decimal],
        recv_cur: str,
    ) -> TransactionType:
        """Decide canonical type from tag + leg shape."""
        key = tag.strip().lower()
        if key in COINTRACKER_TAG_MAP:
            return COINTRACKER_TAG_MAP[key]

        sent_is_fiat = sent_cur and _classify(sent_cur) == AssetClass.FIAT
        recv_is_fiat = recv_cur and _classify(recv_cur) == AssetClass.FIAT

        if sent_amt and recv_amt:
            # crypto-to-crypto = TRADE; fiat → crypto = BUY; crypto → fiat = SELL.
            if sent_is_fiat and not recv_is_fiat:
                return TransactionType.BUY
            if recv_is_fiat and not sent_is_fiat:
                return TransactionType.SELL
            return TransactionType.TRADE
        if recv_amt and not sent_amt:
            return TransactionType.TRANSFER_IN
        if sent_amt and not recv_amt:
            return TransactionType.TRANSFER_OUT
        return TransactionType.UNKNOWN

    # ----------------------------------------------------------------- parse

    def parse_row(self, row: Dict[str, str], client_id: str,
                  reporting_currency: str) -> Optional[Transaction]:
        tag = (row.get("Tag") or "").strip().lower()
        if tag in _IGNORE_TAGS:
            return None

        ts = dateparser.parse(row["Date"])

        recv_amt = _parse_quantity(row.get("Received Quantity", ""))
        recv_cur = (row.get("Received Currency") or "").strip().upper()
        sent_amt = _parse_quantity(row.get("Sent Quantity", ""))
        sent_cur = (row.get("Sent Currency") or "").strip().upper()
        fee_amt = _parse_quantity(row.get("Fee Amount", ""))
        fee_cur = (row.get("Fee Currency") or "").strip().upper()

        wallet = (row.get("Wallet") or "").strip()
        tx_hash = (row.get("Tx Hash") or row.get("TxHash") or "").strip() or None
        notes = (row.get("Notes") or "").strip() or None

        tx_type = self._resolve_type(tag, sent_amt, sent_cur, recv_amt, recv_cur)
        if tx_type == TransactionType.UNKNOWN and not (sent_amt or recv_amt):
            return None

        # Determine which leg should carry the fiat_value.
        # For BUY: fiat_value goes on the crypto IN leg; for SELL: on the
        # crypto OUT leg; for transfers/income: on whichever leg is present.
        fiat_qty: Optional[Decimal] = None
        if tx_type == TransactionType.BUY:
            fiat_qty = recv_amt
        elif tx_type == TransactionType.SELL:
            fiat_qty = sent_amt
        else:
            fiat_qty = recv_amt or sent_amt

        usd_value = _row_usd_value(row, fiat_qty)
        usd_money = (Money(amount=usd_value, asset="USD",
                           asset_class=AssetClass.FIAT)
                     if usd_value is not None else None)

        party = self._build_party(wallet)

        legs: list[Leg] = []
        if sent_amt and sent_cur:
            attach = (
                tx_type in {TransactionType.SELL, TransactionType.TRANSFER_OUT,
                            TransactionType.GIFT_SENT, TransactionType.DONATION,
                            TransactionType.LOST, TransactionType.STOLEN,
                            TransactionType.WITHDRAWAL}
                or (tx_type == TransactionType.TRADE
                    and _classify(sent_cur) != AssetClass.FIAT)
            )
            legs.append(Leg(
                direction=Direction.OUT,
                money=Money(amount=sent_amt, asset=sent_cur,
                            asset_class=_classify(sent_cur)),
                fiat_value=usd_money if attach else None,
                party=party if tx_type in {TransactionType.TRANSFER_OUT,
                                            TransactionType.WITHDRAWAL,
                                            TransactionType.SELL} else None,
            ))
        if recv_amt and recv_cur:
            attach = (
                tx_type in {TransactionType.BUY, TransactionType.TRANSFER_IN,
                            TransactionType.DEPOSIT, TransactionType.GIFT_RECEIVED,
                            TransactionType.STAKING_REWARD,
                            TransactionType.MINING_REWARD,
                            TransactionType.AIRDROP, TransactionType.FORK,
                            TransactionType.INTEREST,
                            TransactionType.LENDING_INTEREST,
                            TransactionType.INCOME, TransactionType.NFT_BUY,
                            TransactionType.NFT_MINT}
                or (tx_type == TransactionType.TRADE
                    and _classify(recv_cur) != AssetClass.FIAT)
            )
            legs.append(Leg(
                direction=Direction.IN,
                money=Money(amount=recv_amt, asset=recv_cur,
                            asset_class=_classify(recv_cur)),
                fiat_value=usd_money if attach else None,
                party=party if tx_type in {TransactionType.TRANSFER_IN,
                                            TransactionType.DEPOSIT,
                                            TransactionType.BUY} else None,
            ))

        if not legs:
            return None

        fees: list[Fee] = []
        if fee_amt and fee_cur:
            fee_money = Money(amount=fee_amt, asset=fee_cur,
                              asset_class=_classify(fee_cur))
            fee_fiat = (fee_money if fee_money.asset_class == AssetClass.FIAT
                        else None)
            fees.append(Fee(amount=fee_money, fiat_value=fee_fiat))

        return Transaction(
            client_id=client_id,
            source=self.source_name,
            source_tx_id=tx_hash,
            timestamp=ts,
            type=tx_type,
            legs=legs,
            fees=fees,
            tx_hash=tx_hash,
            notes=notes,
            reporting_currency=reporting_currency,
        )
