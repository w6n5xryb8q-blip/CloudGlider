from __future__ import annotations

import csv
import io
from abc import ABC, abstractmethod
from typing import Iterable, Dict, List, Optional

from ..canonical import NormalizationResult, Transaction


class AdapterError(Exception):
    """Raised when an adapter cannot parse a file (e.g. wrong schema)."""


class CSVAdapter(ABC):
    """Base class for all CSV-based ingestion adapters.

    Concrete adapters implement `expected_columns` and `parse_row`. The base class
    handles CSV reading, column validation, and result aggregation so individual
    adapters only deal with one row at a time.
    """

    source_name: str = "unknown"

    @property
    @abstractmethod
    def expected_columns(self) -> set[str]:
        """Minimum set of columns that must be present for the adapter to claim a file."""

    @abstractmethod
    def parse_row(self, row: Dict[str, str], client_id: str,
                  reporting_currency: str) -> Optional[Transaction]:
        """Convert a single CSV row to a canonical Transaction. Return None to skip."""

    # -- shared machinery -------------------------------------------------------

    def can_handle(self, header: Iterable[str]) -> bool:
        normalized = {h.strip().lower() for h in header if h}
        expected = {c.lower() for c in self.expected_columns}
        return expected.issubset(normalized)

    def parse(self, file_bytes: bytes, client_id: str,
              reporting_currency: str = "USD") -> NormalizationResult:
        text = file_bytes.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))

        if reader.fieldnames is None:
            raise AdapterError(f"{self.source_name}: empty CSV")

        if not self.can_handle(reader.fieldnames):
            raise AdapterError(
                f"{self.source_name}: missing required columns. "
                f"Expected at least {sorted(self.expected_columns)}, "
                f"got {reader.fieldnames}"
            )

        result = NormalizationResult(source=self.source_name)
        for line_no, raw in enumerate(reader, start=2):
            row = {(k or "").strip(): (v or "").strip() for k, v in raw.items()}
            try:
                tx = self.parse_row(row, client_id=client_id,
                                    reporting_currency=reporting_currency)
            except Exception as exc:
                result.warnings.append(f"row {line_no}: {exc}")
                result.skipped_rows += 1
                continue
            if tx is None:
                result.skipped_rows += 1
                continue
            # Adapters can pre-populate source_row (e.g. with metadata used
            # by their own postprocess hook). Only fill it when they didn't.
            if tx.source_row is None:
                tx.source_row = row
            result.transactions.append(tx)

        result.transactions = self.postprocess(result.transactions, result)
        return result

    def postprocess(self, transactions: List[Transaction],
                    result: NormalizationResult) -> List[Transaction]:
        """Optional hook for cross-row processing (e.g. merging multi-row swaps).

        Default: identity. Adapters override when they need to combine rows that
        share an external identifier such as a transaction hash.
        """
        return transactions
