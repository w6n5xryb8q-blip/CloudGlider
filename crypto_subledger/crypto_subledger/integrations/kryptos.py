"""Kryptos integration — scaffold.

Kryptos exposes a transaction-import API. This adapter renders the canonical
transactions into Kryptos's expected JSON envelope and (optionally) POSTs to
their endpoint when an API key is configured. Live `push` is left as a stub
because the public API contract isn't pinned yet.
"""
from __future__ import annotations

import json
import os
from typing import List

import httpx

from ..canonical import Transaction, Direction
from .base import (
    ExportArtifact,
    ExportFormat,
    OutboundIntegration,
    IntegrationError,
)


def _to_kryptos_tx(tx: Transaction) -> dict:
    return {
        "external_id": tx.id,
        "source": tx.source,
        "timestamp": tx.timestamp.isoformat(),
        "kind": tx.type.value,
        "movements": [
            {
                "direction": leg.direction.value,
                "asset": leg.money.asset,
                "amount": str(leg.money.amount),
                "fiat_value": (str(leg.fiat_value.amount)
                               if leg.fiat_value else None),
                "fiat_currency": (leg.fiat_value.asset
                                  if leg.fiat_value else None),
                "counterparty": (leg.party.address if leg.party else None),
            }
            for leg in tx.legs
        ],
        "fees": [
            {"amount": str(f.amount.amount), "asset": f.amount.asset}
            for f in tx.fees
        ],
        "tx_hash": tx.tx_hash,
        "chain": tx.chain,
        "tax_treatments": [t.value for t in tx.tax_treatments],
        "compliance_flags": tx.compliance_flags,
    }


class KryptosIntegration(OutboundIntegration):
    name = "kryptos"
    formats = (ExportFormat.KRYPTOS, ExportFormat.JSON)

    def export(self, transactions: List[Transaction],
               format: ExportFormat) -> ExportArtifact:
        envelope = {
            "version": "v1",
            "transactions": [_to_kryptos_tx(t) for t in transactions],
        }
        return ExportArtifact(
            integration=self.name,
            format=ExportFormat.KRYPTOS,
            payload=json.dumps(envelope, indent=2).encode("utf-8"),
            content_type="application/json",
            filename="kryptos_import.json",
        )

    def push(self, artifact: ExportArtifact) -> dict:
        api_key = os.environ.get("KRYPTOS_API_KEY")
        endpoint = os.environ.get(
            "KRYPTOS_ENDPOINT",
            "https://api.kryptos.example/v1/transactions/import",
        )
        if not api_key:
            raise IntegrationError("KRYPTOS_API_KEY not set")
        with httpx.Client(timeout=30) as client:
            r = client.post(endpoint,
                            content=artifact.payload,
                            headers={
                                "Authorization": f"Bearer {api_key}",
                                "Content-Type": "application/json",
                            })
            r.raise_for_status()
            return r.json()
