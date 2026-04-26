"""Bitwave / Cryptio / Ledgible-style integration — scaffold.

Same shape as Kryptos but with a slightly different envelope. In production,
each provider gets its own subclass; this stub demonstrates the pattern so
adding the next one is mechanical.
"""
from __future__ import annotations

import json
import os
from typing import List

import httpx

from ..canonical import Transaction
from .base import ExportArtifact, ExportFormat, OutboundIntegration, IntegrationError


class BitwaveIntegration(OutboundIntegration):
    name = "bitwave"
    formats = (ExportFormat.BITWAVE, ExportFormat.JSON)

    def export(self, transactions: List[Transaction],
               format: ExportFormat) -> ExportArtifact:
        body = {
            "transactions": [
                {
                    "id": t.id,
                    "occurredAt": t.timestamp.isoformat(),
                    "category": t.type.value,
                    "lines": [
                        {
                            "side": leg.direction.value,
                            "asset": leg.money.asset,
                            "quantity": str(leg.money.amount),
                            "fairValue": (str(leg.fiat_value.amount)
                                          if leg.fiat_value else None),
                            "fairValueCurrency": (leg.fiat_value.asset
                                                  if leg.fiat_value else None),
                        }
                        for leg in t.legs
                    ],
                    "feeLines": [
                        {"asset": f.amount.asset,
                         "quantity": str(f.amount.amount)}
                        for f in t.fees
                    ],
                    "metadata": {
                        "txHash": t.tx_hash,
                        "chain": t.chain,
                        "source": t.source,
                        "treatments": [tt.value for tt in t.tax_treatments],
                    },
                }
                for t in transactions
            ]
        }
        return ExportArtifact(
            integration=self.name,
            format=ExportFormat.BITWAVE,
            payload=json.dumps(body, indent=2).encode("utf-8"),
            content_type="application/json",
            filename="bitwave_import.json",
        )

    def push(self, artifact: ExportArtifact) -> dict:
        api_key = os.environ.get("BITWAVE_API_KEY")
        endpoint = os.environ.get(
            "BITWAVE_ENDPOINT",
            "https://api.bitwave.example/v1/transactions",
        )
        if not api_key:
            raise IntegrationError("BITWAVE_API_KEY not set")
        with httpx.Client(timeout=30) as client:
            r = client.post(endpoint,
                            content=artifact.payload,
                            headers={
                                "X-API-Key": api_key,
                                "Content-Type": "application/json",
                            })
            r.raise_for_status()
            return r.json()
