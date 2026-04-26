"""Binance CSV adapter — full implementation.

Binance "Transaction History" export columns:
    User_ID (optional), UTC_Time, Account, Operation, Coin, Change, Remark

The fundamental quirk: a single economic transaction is split across multiple
rows that share the same UTC_Time + Account. A spot trade is typically:

    2024-01-01 12:00:00, Spot, Buy,  USDT, -100,
    2024-01-01 12:00:00, Spot, Buy,  BTC,  0.0024,
    2024-01-01 12:00:00, Spot, Fee,  BNB,  -0.001,

This adapter:

  * Maps individual rows to provisional transactions in parse_row().
  * In postprocess(), groups by (UTC_Time, Account) and merges trade-pair
    rows + their Fee row into a single canonical TRADE / BUY / SELL.
  * Comprehensive operation map covering Spot, Margin, Futures, Earn,
    Funding wallet, Card, Referral, P2P, Convert, Distributions, etc.
  * Failed/internal-wallet-shuffle ops are skipped (e.g. "Transfer Between
    Main and Funding Wallet" — internal to one client, not taxable).
"""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from typing import Dict, List, Optional, Tuple

from dateutil import parser as dateparser

from ..canonical import (
    Transaction,
    TransactionType,
    Leg,
    Money,
    Fee,
    Direction,
    AssetClass,
    NormalizationResult,
)
from .base import CSVAdapter
from .koinly import _classify, _dec


# ---------------------------------------------------------------------------
# Operation classification
# ---------------------------------------------------------------------------

# Pair operations: rows with these ops on the same (UTC_Time, Account) merge
# into a single trade-like transaction.
_PAIR_OPS = {
    "buy", "sell",
    "transaction buy", "transaction sell",
    "transaction spend", "transaction revenue", "transaction related",
    "spot trading",
    "convert", "small assets exchange bnb",
    "large otc trading",
    "margin trade", "margin trading",
}

# Fee rows that pair with a same-timestamp trade.
_FEE_OPS = {"fee", "transaction fee", "trading fee", "commission fee",
            "commission history", "futures commission"}

# Single-leg operations grouped by canonical type.
_INCOME_OPS: Dict[str, TransactionType] = {
    # staking / earn
    "staking rewards": TransactionType.STAKING_REWARD,
    "staking purchase": TransactionType.DEFI_DEPOSIT,
    "staking redemption": TransactionType.DEFI_WITHDRAW,
    "pos savings interest": TransactionType.STAKING_REWARD,
    "savings interest": TransactionType.INTEREST,
    "savings purchase": TransactionType.DEFI_DEPOSIT,
    "savings principal redemption": TransactionType.DEFI_WITHDRAW,
    "simple earn flexible interest": TransactionType.INTEREST,
    "simple earn flexible subscription": TransactionType.DEFI_DEPOSIT,
    "simple earn flexible redemption": TransactionType.DEFI_WITHDRAW,
    "simple earn locked rewards": TransactionType.STAKING_REWARD,
    "simple earn locked subscription": TransactionType.DEFI_DEPOSIT,
    "simple earn locked redemption": TransactionType.DEFI_WITHDRAW,
    "eth 2.0 staking": TransactionType.DEFI_DEPOSIT,
    "eth 2.0 staking rewards": TransactionType.STAKING_REWARD,
    "bnb vault rewards": TransactionType.STAKING_REWARD,
    "launchpool interest": TransactionType.STAKING_REWARD,
    # airdrops / distributions
    "distribution": TransactionType.AIRDROP,
    "airdrop assets": TransactionType.AIRDROP,
    "token swap - distribution": TransactionType.AIRDROP,
    "asset recovery": TransactionType.AIRDROP,
    # cashback / referral / promo
    "cashback voucher": TransactionType.INCOME,
    "card cashback": TransactionType.INCOME,
    "commission rebate": TransactionType.INCOME,
    "referral kickback": TransactionType.INCOME,
    "referral commission": TransactionType.INCOME,
    "mission reward distribution": TransactionType.INCOME,
    # mining
    "mining reward": TransactionType.MINING_REWARD,
    "pool distribution": TransactionType.MINING_REWARD,
    # liquidity
    "liquid swap add": TransactionType.DEFI_DEPOSIT,
    "liquid swap remove": TransactionType.DEFI_WITHDRAW,
    "liquid swap rewards": TransactionType.STAKING_REWARD,
    # margin / futures rewards & funding
    "isolated margin loan": TransactionType.BORROW,
    "margin loan": TransactionType.BORROW,
    "isolated margin repayment": TransactionType.REPAY,
    "margin repayment": TransactionType.REPAY,
    "isolated margin liquidation": TransactionType.LIQUIDATION,
    "margin liquidation": TransactionType.LIQUIDATION,
    "funding fee": TransactionType.EXPENSE,  # futures funding paid
    "realize profit and loss": TransactionType.INCOME,  # futures pnl (sign matters)
    # P2P
    "p2p trading": TransactionType.TRADE,
}

# Transfer operations.
_TRANSFER_OPS: Dict[str, TransactionType] = {
    "deposit": TransactionType.DEPOSIT,
    "fiat deposit": TransactionType.DEPOSIT,
    "withdraw": TransactionType.WITHDRAWAL,
    "withdrawal": TransactionType.WITHDRAWAL,
    "fiat withdraw": TransactionType.WITHDRAWAL,
    "fiat withdrawal": TransactionType.WITHDRAWAL,
    "buy crypto": TransactionType.BUY,  # fiat→crypto via Binance card/bank
    "sell crypto": TransactionType.SELL,
    "transfer_in": TransactionType.TRANSFER_IN,
    "transfer_out": TransactionType.TRANSFER_OUT,
}

# Operations that are internal wallet shuffles within Binance — non-taxable.
# They net to zero across the export when both sides appear, but if only one
# side appears we still need to drop them. Tagged as TRANSFER and flagged.
_INTERNAL_SHUFFLE_OPS = {
    "transfer between main and funding wallet",
    "transfer between spot account and funding wallet",
    "transfer between spot account and ust wallet",
    "transfer between main account and futures account",
    "transfer between main and margin wallet",
    "main wallet to sub wallet",
    "sub wallet to main wallet",
    "binance card spending",  # debits from spot to card balance
    "binance convert",  # alternate name for convert
    "savings distribution",
}


def _full_op_map() -> Dict[str, TransactionType]:
    out: Dict[str, TransactionType] = {}
    out.update(_INCOME_OPS)
    out.update(_TRANSFER_OPS)
    return out


_OP_MAP = _full_op_map()


# ---------------------------------------------------------------------------
# Internal staging type — provisional Transaction with raw bookkeeping
# ---------------------------------------------------------------------------

class _Stage:
    """Lightweight wrapper to track which raw op a provisional tx came from
    so the merger can decide whether to fold it into a trade group."""
    __slots__ = ("op", "account", "tx", "is_pair", "is_fee", "is_internal_shuffle")

    def __init__(self, op: str, account: str, tx: Transaction,
                 is_pair: bool, is_fee: bool, is_internal_shuffle: bool):
        self.op = op
        self.account = account
        self.tx = tx
        self.is_pair = is_pair
        self.is_fee = is_fee
        self.is_internal_shuffle = is_internal_shuffle


class BinanceAdapter(CSVAdapter):
    source_name = "binance"

    @property
    def expected_columns(self) -> set[str]:
        return {"UTC_Time", "Operation", "Coin", "Change"}

    # --------------------------------------------------------------- helpers

    def _classify_op(self, op: str) -> Tuple[TransactionType, bool, bool, bool]:
        """Return (canonical_type, is_pair, is_fee, is_internal_shuffle)."""
        key = op.strip().lower()
        if key in _PAIR_OPS:
            # provisional type; merger will decide BUY/SELL/TRADE
            return TransactionType.TRADE, True, False, False
        if key in _FEE_OPS:
            return TransactionType.FEE, False, True, False
        if key in _INTERNAL_SHUFFLE_OPS:
            return TransactionType.TRANSFER_OUT, False, False, True
        if key in _OP_MAP:
            return _OP_MAP[key], False, False, False
        return TransactionType.UNKNOWN, False, False, False

    # --------------------------------------------------------------- parse_row

    def parse_row(self, row: Dict[str, str], client_id: str,
                  reporting_currency: str) -> Optional[Transaction]:
        op_raw = (row.get("Operation") or "").strip()
        coin = (row.get("Coin") or "").strip().upper()
        change = _dec(row.get("Change", ""))
        remark = (row.get("Remark") or "").strip() or None
        account = (row.get("Account") or "Spot").strip()

        if not coin or change is None or change == 0:
            return None

        ts = dateparser.parse(row["UTC_Time"])
        canonical, is_pair, is_fee, is_internal = self._classify_op(op_raw)

        direction = Direction.IN if change > 0 else Direction.OUT
        amount = abs(change)

        leg = Leg(
            direction=direction,
            money=Money(amount=amount, asset=coin,
                        asset_class=_classify(coin)),
        )

        # Stash routing info on source_row so postprocess can pick it up.
        provisional = Transaction(
            client_id=client_id,
            source=self.source_name,
            timestamp=ts,
            type=canonical,
            legs=[leg],
            notes=remark,
            reporting_currency=reporting_currency,
            source_row={
                "_op": op_raw.lower(),
                "_account": account,
                "_is_pair": is_pair,
                "_is_fee": is_fee,
                "_is_internal_shuffle": is_internal,
                "raw": dict(row),
            },
        )
        return provisional

    # --------------------------------------------------------------- merger

    def postprocess(self, transactions: List[Transaction],
                    result: NormalizationResult) -> List[Transaction]:
        """Group same-timestamp + same-account trade rows into a single tx."""
        # Bucket by (timestamp_iso, account).
        buckets: Dict[Tuple[str, str], List[Transaction]] = defaultdict(list)
        passthrough: List[Transaction] = []

        for tx in transactions:
            sr = tx.source_row or {}
            is_pair = sr.get("_is_pair", False)
            is_fee = sr.get("_is_fee", False)
            is_internal = sr.get("_is_internal_shuffle", False)

            if is_internal:
                # Mark as non-taxable internal shuffle and pass through.
                tx.compliance_flags = list(tx.compliance_flags) + [
                    "binance_internal_wallet_shuffle"
                ]
                # Use TRANSFER_OUT for OUT legs, TRANSFER_IN for IN legs.
                if any(l.direction == Direction.IN for l in tx.legs):
                    tx.type = TransactionType.TRANSFER_IN
                passthrough.append(tx)
                continue

            if is_pair or is_fee:
                key = (tx.timestamp.isoformat(), sr.get("_account", "Spot"))
                buckets[key].append(tx)
            else:
                passthrough.append(tx)

        merged: List[Transaction] = []
        for (ts_iso, account), group in buckets.items():
            pair_rows = [t for t in group if (t.source_row or {}).get("_is_pair")]
            fee_rows = [t for t in group if (t.source_row or {}).get("_is_fee")]

            if not pair_rows:
                # Standalone fee row(s) — emit as EXPENSE with a flag.
                for fr in fee_rows:
                    fr.type = TransactionType.FEE
                    fr.compliance_flags = list(fr.compliance_flags) + [
                        "binance_orphan_fee_row"
                    ]
                    merged.append(fr)
                continue

            outs = [t for t in pair_rows
                    if any(l.direction == Direction.OUT for l in t.legs)]
            ins = [t for t in pair_rows
                   if any(l.direction == Direction.IN for l in t.legs)]

            if not outs or not ins:
                # Half-trade — keep what we have but flag it.
                for t in pair_rows:
                    t.compliance_flags = list(t.compliance_flags) + [
                        "binance_incomplete_trade_pair"
                    ]
                merged.extend(pair_rows + fee_rows)
                continue

            out_tx, in_tx = outs[0], ins[0]
            out_leg = next(l for l in out_tx.legs if l.direction == Direction.OUT)
            in_leg = next(l for l in in_tx.legs if l.direction == Direction.IN)

            # Decide canonical type. BUY/SELL only when one side is
            # fiat-or-stablecoin; crypto/crypto pairs are always TRADE even
            # when Binance labels them "Buy" (matches accountant intuition
            # and what Koinly/ZenLedger emit).
            FIAT_LIKE = {AssetClass.FIAT, AssetClass.STABLECOIN}
            sent_is_fiatlike = out_leg.money.asset_class in FIAT_LIKE
            recv_is_fiatlike = in_leg.money.asset_class in FIAT_LIKE
            op = (out_tx.source_row or {}).get("_op", "")

            if "convert" in op or "small assets" in op or "margin trade" in op:
                merged_type = TransactionType.TRADE
            elif sent_is_fiatlike and not recv_is_fiatlike:
                merged_type = TransactionType.BUY
            elif recv_is_fiatlike and not sent_is_fiatlike:
                merged_type = TransactionType.SELL
            else:
                # crypto-to-crypto, or both fiatlike → TRADE
                merged_type = TransactionType.TRADE

            # Build fees from fee rows (they should have OUT direction = paid).
            fees: List[Fee] = []
            for fr in fee_rows:
                for fl in fr.legs:
                    if fl.direction == Direction.OUT:
                        fees.append(Fee(
                            amount=fl.money,
                            paid_to="binance",
                        ))

            merged.append(Transaction(
                client_id=out_tx.client_id,
                source=self.source_name,
                timestamp=out_tx.timestamp,
                type=merged_type,
                legs=[out_leg, in_leg],
                fees=fees,
                notes=out_tx.notes or in_tx.notes,
                reporting_currency=out_tx.reporting_currency,
                source_row={
                    "_account": account,
                    "raw_rows": [
                        (t.source_row or {}).get("raw")
                        for t in pair_rows + fee_rows
                    ],
                },
            ))

        all_txs = passthrough + merged
        all_txs.sort(key=lambda t: t.timestamp)

        # Strip the internal _-prefixed bookkeeping from every source_row so
        # it doesn't leak out of the adapter. For passthrough rows the raw
        # CSV row is preserved under the "raw" key; for merged rows we keep
        # raw_rows. Anything else _-prefixed is provisional metadata.
        for t in all_txs:
            sr = t.source_row or {}
            has_underscore = any(str(k).startswith("_") for k in sr)
            if has_underscore:
                cleaned = {k: v for k, v in sr.items() if not str(k).startswith("_")}
                # Promote nested "raw" payload back to source_row for passthrough.
                t.source_row = cleaned.get("raw") or cleaned

        return all_txs
