"""Koinly CSV adapter.

Koinly's universal export includes (full set):
    Date, Sent Amount, Sent Currency, Sent Wallet,
    Received Amount, Received Currency, Receiving Wallet,
    Fee Amount, Fee Currency,
    Net Worth Amount, Net Worth Currency,
    Fee Worth Amount (Fee Worth Currency),
    Gain (Fiat),
    Label, Description, TxHash

The simpler Koinly export drops the Wallet / Fee Worth / Gain columns; this
adapter degrades gracefully when those are absent.

Implementation notes:
  * Full label coverage — KOINLY_LABEL_MAP covers every label Koinly emits as
    of 2024 plus common DeFi labels (liquidity in/out, margin, loan, etc.)
  * Internal transfer detection: if `client_wallets` is supplied (set of
    wallet labels Koinly assigns to the client) and BOTH Sent Wallet and
    Receiving Wallet are in that set, the legs are marked is_internal=True.
  * Net Worth assignment: Koinly's Net Worth is the FMV of the disposed (sent)
    asset for trades. We attach it to BOTH legs by default — the consumer can
    pick the side relevant for their tax basis. Income-only rows attach to IN.
  * Fee fiat valuation: uses Fee Worth Amount when present, otherwise infers
    when fee_currency is itself fiat.
  * Koinly "ignored" label: returns None to skip the row entirely (Koinly users
    use this for spam airdrops, gas-only contract reverts, etc.).
"""
from __future__ import annotations

from datetime import datetime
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


# ---------------------------------------------------------------------------
# Koinly label → canonical type
# ---------------------------------------------------------------------------

KOINLY_LABEL_MAP: Dict[str, Optional[TransactionType]] = {
    "": None,  # decided by direction
    # income / rewards
    "reward": TransactionType.STAKING_REWARD,
    "rewards": TransactionType.STAKING_REWARD,
    "staking": TransactionType.STAKING_REWARD,
    "staking reward": TransactionType.STAKING_REWARD,
    "mining": TransactionType.MINING_REWARD,
    "airdrop": TransactionType.AIRDROP,
    "fork": TransactionType.FORK,
    "income": TransactionType.INCOME,
    "interest": TransactionType.INTEREST,
    "lending": TransactionType.LENDING_INTEREST,
    "lending interest": TransactionType.LENDING_INTEREST,
    "salary": TransactionType.INCOME,
    "payment": TransactionType.INCOME,
    "realized gain": TransactionType.INCOME,
    # gifts / donations / loss
    "gift": TransactionType.GIFT_RECEIVED,
    "gift sent": TransactionType.GIFT_SENT,
    "donation": TransactionType.DONATION,
    "lost": TransactionType.LOST,
    "stolen": TransactionType.STOLEN,
    # trades / swaps
    "swap": TransactionType.DEFI_SWAP,
    "trade": TransactionType.TRADE,
    "exchange": TransactionType.TRADE,
    # transfers
    "transfer": TransactionType.TRANSFER_OUT,  # direction resolved from legs
    "deposit": TransactionType.DEPOSIT,
    "withdrawal": TransactionType.WITHDRAWAL,
    # DeFi
    "liquidity in": TransactionType.DEFI_DEPOSIT,
    "liquidity out": TransactionType.DEFI_WITHDRAW,
    "add liquidity": TransactionType.DEFI_DEPOSIT,
    "remove liquidity": TransactionType.DEFI_WITHDRAW,
    "loan": TransactionType.BORROW,
    "loan repayment": TransactionType.REPAY,
    "borrow": TransactionType.BORROW,
    "repay": TransactionType.REPAY,
    "liquidation": TransactionType.LIQUIDATION,
    "margin trade": TransactionType.TRADE,
    "margin fee": TransactionType.FEE,
    # NFT
    "nft buy": TransactionType.NFT_BUY,
    "nft sell": TransactionType.NFT_SELL,
    "nft mint": TransactionType.NFT_MINT,
    # cost / expense
    "cost": TransactionType.EXPENSE,
    "expense": TransactionType.EXPENSE,
    "fee": TransactionType.FEE,
    # do-not-tax marker
    "ignored": None,  # special — handled separately to actually skip
}

# Labels that mean "skip this row entirely".
_IGNORE_LABELS = {"ignored"}

# ---------------------------------------------------------------------------
# Asset classification
# ---------------------------------------------------------------------------

FIAT_TICKERS = {"USD", "EUR", "GBP", "CAD", "AUD", "JPY", "CHF", "SGD",
                "HKD", "NZD", "SEK", "NOK", "DKK", "PLN", "ZAR", "BRL", "MXN"}
STABLECOINS = {"USDT", "USDC", "DAI", "BUSD", "TUSD", "USDP", "GUSD", "FRAX",
               "PYUSD", "FDUSD", "USDE", "LUSD"}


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


# ---------------------------------------------------------------------------
# Adapter
# ---------------------------------------------------------------------------

class KoinlyAdapter(CSVAdapter):
    source_name = "koinly"

    def __init__(self, client_wallets: Optional[Set[str]] = None):
        # Wallet label-strings that Koinly assigns to wallets the client owns.
        # Used for internal transfer detection. Comparison is case-insensitive.
        self.client_wallets = {w.strip().lower()
                               for w in (client_wallets or set())}

    @property
    def expected_columns(self) -> set[str]:
        return {"Date", "Sent Amount", "Sent Currency",
                "Received Amount", "Received Currency"}

    # ----------------------------------------------------------------- helpers

    def _is_internal_wallet(self, label: str) -> bool:
        return bool(label and label.strip().lower() in self.client_wallets)

    def _build_party(self, wallet_label: str) -> Optional[Party]:
        if not wallet_label:
            return None
        is_internal = self._is_internal_wallet(wallet_label)
        return Party(
            name=wallet_label,
            custodian=wallet_label.lower() if is_internal else wallet_label.lower(),
            is_internal=is_internal,
        )

    def _infer_type(self, label: str, sent_amt: Optional[Decimal],
                    recv_amt: Optional[Decimal],
                    sent_internal: bool, recv_internal: bool) -> TransactionType:
        key = (label or "").strip().lower()
        mapped = KOINLY_LABEL_MAP.get(key)
        if mapped is not None:
            return mapped

        sent = sent_amt is not None and sent_amt > 0
        recv = recv_amt is not None and recv_amt > 0

        # Both sides + at least one internal wallet → trade or transfer
        if sent and recv:
            if sent_internal and recv_internal:
                return TransactionType.TRANSFER_IN  # placeholder; legs will reflect both
            return TransactionType.TRADE
        if recv and not sent:
            return TransactionType.TRANSFER_IN
        if sent and not recv:
            return TransactionType.TRANSFER_OUT
        return TransactionType.UNKNOWN

    # ------------------------------------------------------------------ parse

    def parse_row(self, row: Dict[str, str], client_id: str,
                  reporting_currency: str) -> Optional[Transaction]:
        label = (row.get("Label") or "").strip().lower()
        if label in _IGNORE_LABELS:
            return None

        ts: datetime = dateparser.parse(row["Date"])

        sent_amt = _dec(row.get("Sent Amount", ""))
        sent_cur = (row.get("Sent Currency") or "").strip().upper()
        sent_wallet = (row.get("Sent Wallet")
                       or row.get("Sending Wallet")
                       or "").strip()

        recv_amt = _dec(row.get("Received Amount", ""))
        recv_cur = (row.get("Received Currency") or "").strip().upper()
        recv_wallet = (row.get("Received Wallet")
                       or row.get("Receiving Wallet")
                       or "").strip()

        fee_amt = _dec(row.get("Fee Amount", ""))
        fee_cur = (row.get("Fee Currency") or "").strip().upper()
        fee_worth = _dec(row.get("Fee Worth Amount", ""))
        fee_worth_cur = (row.get("Fee Worth Currency") or "").strip().upper()

        net_worth = _dec(row.get("Net Worth Amount", ""))
        net_worth_cur = ((row.get("Net Worth Currency") or "").strip().upper()
                         or reporting_currency)

        tx_hash = (row.get("TxHash") or row.get("Tx Hash") or "").strip() or None
        notes = (row.get("Description") or "").strip() or None

        sent_internal = self._is_internal_wallet(sent_wallet)
        recv_internal = self._is_internal_wallet(recv_wallet)

        tx_type = self._infer_type(label, sent_amt, recv_amt,
                                   sent_internal, recv_internal)

        # Override: both wallets internal → non-taxable transfer pair regardless
        # of the inferred type (covers cases where the user labels it "Transfer").
        if (sent_amt and recv_amt
                and sent_internal and recv_internal
                and sent_cur == recv_cur):
            # Same asset moved between own wallets.
            tx_type = TransactionType.TRANSFER_OUT

        # Build fiat_value once; attach to whichever leg makes sense.
        net_worth_money = (Money(amount=net_worth, asset=net_worth_cur,
                                 asset_class=AssetClass.FIAT)
                           if net_worth is not None else None)

        legs: list[Leg] = []
        if sent_amt and sent_cur:
            legs.append(Leg(
                direction=Direction.OUT,
                money=Money(amount=sent_amt, asset=sent_cur,
                            asset_class=_classify(sent_cur)),
                fiat_value=net_worth_money,
                party=self._build_party(sent_wallet),
            ))
        if recv_amt and recv_cur:
            legs.append(Leg(
                direction=Direction.IN,
                money=Money(amount=recv_amt, asset=recv_cur,
                            asset_class=_classify(recv_cur)),
                fiat_value=net_worth_money,
                party=self._build_party(recv_wallet),
            ))

        if not legs:
            return None

        # Fee construction.
        fees: list[Fee] = []
        if fee_amt and fee_cur:
            fee_money = Money(amount=fee_amt, asset=fee_cur,
                              asset_class=_classify(fee_cur))
            # Fee fiat value: explicit Fee Worth column, or self when fee is fiat.
            if fee_worth is not None and fee_worth_cur:
                fee_fiat = Money(amount=fee_worth, asset=fee_worth_cur,
                                 asset_class=AssetClass.FIAT)
            elif fee_money.asset_class == AssetClass.FIAT:
                fee_fiat = fee_money
            else:
                fee_fiat = None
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
