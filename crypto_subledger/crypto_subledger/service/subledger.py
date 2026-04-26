"""Top-level service that ties ingestion, compliance, and export together.

In a real deployment this is what the API endpoints call. It's deliberately
stateless — wire it up to the storage layer when persistence is needed.
"""
from __future__ import annotations

from typing import List, Optional

from ..adapters import get_adapter, AdapterError
from ..adapters.registry import auto_detect
from ..canonical import Transaction, NormalizationResult
from ..compliance import ComplianceEngine, get_jurisdiction
from ..integrations import get_integration, ExportFormat
from ..integrations.base import ExportArtifact


class SubledgerService:
    def ingest(self, file_bytes: bytes, *, source: Optional[str],
               client_id: str, reporting_currency: str = "USD"
               ) -> NormalizationResult:
        if source:
            adapter = get_adapter(source)
        else:
            adapter = auto_detect(file_bytes)
            if adapter is None:
                raise AdapterError("could not auto-detect source from CSV header")
        return adapter.parse(file_bytes, client_id=client_id,
                             reporting_currency=reporting_currency)

    def apply_compliance(self, transactions: List[Transaction],
                         *, country_code: str) -> List[Transaction]:
        engine = ComplianceEngine(get_jurisdiction(country_code))
        engine.apply(transactions)
        return transactions

    def export(self, transactions: List[Transaction], *,
               integration: str,
               format: ExportFormat = ExportFormat.CSV) -> ExportArtifact:
        return get_integration(integration).export(transactions, format)
