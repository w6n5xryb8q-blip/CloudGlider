"""Double-entry journal entry exporter — drop-in for QuickBooks / Xero / Bitwave."""
from __future__ import annotations

import json
from decimal import Decimal
from typing import List, Dict, Any

from ..canonical import Transaction, TransactionType, Direction
from .base import ExportArtifact, ExportFormat, OutboundIntegration


# Minimal default chart-of-accounts mapping. Real deployments will override
# this from the client's CoA.
DEFAULT_ACCOUNTS = {
    "crypto_asset": "1500-Digital Assets",
    "fiat_cash": "1010-Cash",
    "income_staking": "4100-Staking Income",
    "income_mining": "4110-Mining Income",
    "income_airdrop": "4120-Airdrop Income",
    "income_interest": "4130-Crypto Interest Income",
    "expense_fees": "5200-Transaction Fees",
    "gain_loss": "7000-Realized Gain/Loss on Crypto",
    "suspense": "1999-Crypto Suspense",
}


def _income_account(tx_type: TransactionType) -> str:
    return {
        TransactionType.STAKING_REWARD: DEFAULT_ACCOUNTS["income_staking"],
        TransactionType.MINING_REWARD: DEFAULT_ACCOUNTS["income_mining"],
        TransactionType.AIRDROP: DEFAULT_ACCOUNTS["income_airdrop"],
        TransactionType.INTEREST: DEFAULT_ACCOUNTS["income_interest"],
        TransactionType.LENDING_INTEREST: DEFAULT_ACCOUNTS["income_interest"],
    }.get(tx_type, DEFAULT_ACCOUNTS["suspense"])


def _build_entries(tx: Transaction) -> List[Dict[str, Any]]:
    entries: List[Dict[str, Any]] = []

    for leg in tx.legs:
        fiat = leg.fiat_value.amount if leg.fiat_value else None
        if fiat is None:
            continue

        side = "debit" if leg.direction == Direction.IN else "credit"
        account = (DEFAULT_ACCOUNTS["fiat_cash"]
                   if leg.money.asset_class.value == "fiat"
                   else DEFAULT_ACCOUNTS["crypto_asset"])
        entries.append({
            "account": account,
            "side": side,
            "amount": str(fiat),
            "currency": leg.fiat_value.asset,
            "memo": f"{tx.type.value} {leg.money.amount} {leg.money.asset}",
        })

    # Income side for ordinary-income transactions.
    if tx.type in (TransactionType.STAKING_REWARD, TransactionType.MINING_REWARD,
                   TransactionType.AIRDROP, TransactionType.INTEREST,
                   TransactionType.LENDING_INTEREST):
        in_legs = [l for l in tx.legs if l.direction == Direction.IN and l.fiat_value]
        for leg in in_legs:
            entries.append({
                "account": _income_account(tx.type),
                "side": "credit",
                "amount": str(leg.fiat_value.amount),  # type: ignore[union-attr]
                "currency": leg.fiat_value.asset,       # type: ignore[union-attr]
                "memo": f"{tx.type.value} income recognized at FMV",
            })

    # Fees → expense
    for fee in tx.fees:
        fiat = fee.fiat_value.amount if fee.fiat_value else None
        if fiat is None and fee.amount.asset_class.value == "fiat":
            fiat = fee.amount.amount
        if fiat is not None:
            entries.append({
                "account": DEFAULT_ACCOUNTS["expense_fees"],
                "side": "debit",
                "amount": str(fiat),
                "currency": (fee.fiat_value.asset if fee.fiat_value
                             else fee.amount.asset),
                "memo": f"fee {fee.amount.amount} {fee.amount.asset}",
            })

    return entries


class JournalEntriesIntegration(OutboundIntegration):
    name = "journal_entries"
    formats = (ExportFormat.JOURNAL_ENTRIES, ExportFormat.JSON)

    def export(self, transactions: List[Transaction],
               format: ExportFormat) -> ExportArtifact:
        out = []
        for tx in transactions:
            out.append({
                "tx_id": tx.id,
                "date": tx.timestamp.date().isoformat(),
                "description": f"{tx.source}: {tx.type.value}",
                "tax_treatments": [t.value for t in tx.tax_treatments],
                "lines": _build_entries(tx),
            })

        payload = json.dumps(out, indent=2).encode("utf-8")
        return ExportArtifact(
            integration=self.name,
            format=ExportFormat.JOURNAL_ENTRIES,
            payload=payload,
            content_type="application/json",
            filename="journal_entries.json",
        )
