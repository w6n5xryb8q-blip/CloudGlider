from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import List

from ..canonical import Transaction


class ExportFormat(str, Enum):
    CSV = "csv"
    JSON = "json"
    JOURNAL_ENTRIES = "journal_entries"
    KRYPTOS = "kryptos"
    BITWAVE = "bitwave"


class IntegrationError(Exception):
    pass


@dataclass
class ExportArtifact:
    """The result of an export. `payload` is bytes (CSV/JSON) or any serializable
    object for downstream POSTing."""
    integration: str
    format: ExportFormat
    payload: bytes | str
    content_type: str
    filename: str


class OutboundIntegration(ABC):
    name: str = "unknown"
    formats: tuple[ExportFormat, ...] = ()

    @abstractmethod
    def export(self, transactions: List[Transaction],
               format: ExportFormat) -> ExportArtifact:
        """Render transactions for this integration."""

    def push(self, artifact: ExportArtifact) -> dict:
        """Optional: actually send the artifact to the integration's API.
        Default raises — subclasses override when an API client is available.
        """
        raise IntegrationError(
            f"{self.name}: live push not implemented. Use the artifact payload."
        )
