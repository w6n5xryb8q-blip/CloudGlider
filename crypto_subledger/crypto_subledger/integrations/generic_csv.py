"""Generic CSV exporter — one row per transaction leg, ledger-friendly."""
from __future__ import annotations

import csv
import io
from typing import List

from ..canonical import Transaction, Direction
from .base import ExportArtifact, ExportFormat, OutboundIntegration


CSV_COLUMNS = [
    "tx_id", "client_id", "source", "timestamp", "type",
    "direction", "asset", "amount", "fiat_value", "fiat_currency",
    "fee_amount", "fee_currency", "tax_treatments", "compliance_flags",
    "tx_hash", "chain", "notes",
]


class GenericCSVIntegration(OutboundIntegration):
    name = "generic_csv"
    formats = (ExportFormat.CSV,)

    def export(self, transactions: List[Transaction],
               format: ExportFormat) -> ExportArtifact:
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS)
        writer.writeheader()

        for tx in transactions:
            fee_amt = fee_cur = ""
            if tx.fees:
                fee_amt = str(tx.fees[0].amount.amount)
                fee_cur = tx.fees[0].amount.asset
            for leg in tx.legs:
                writer.writerow({
                    "tx_id": tx.id,
                    "client_id": tx.client_id,
                    "source": tx.source,
                    "timestamp": tx.timestamp.isoformat(),
                    "type": tx.type.value,
                    "direction": leg.direction.value,
                    "asset": leg.money.asset,
                    "amount": str(leg.money.amount),
                    "fiat_value": (str(leg.fiat_value.amount)
                                   if leg.fiat_value else ""),
                    "fiat_currency": (leg.fiat_value.asset
                                      if leg.fiat_value else ""),
                    "fee_amount": fee_amt,
                    "fee_currency": fee_cur,
                    "tax_treatments": ";".join(t.value for t in tx.tax_treatments),
                    "compliance_flags": ";".join(tx.compliance_flags),
                    "tx_hash": tx.tx_hash or "",
                    "chain": tx.chain or "",
                    "notes": tx.notes or "",
                })

        return ExportArtifact(
            integration=self.name,
            format=ExportFormat.CSV,
            payload=buf.getvalue().encode("utf-8"),
            content_type="text/csv",
            filename="subledger.csv",
        )
