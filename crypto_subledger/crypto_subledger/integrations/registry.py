from __future__ import annotations

from typing import Dict, List

from .base import OutboundIntegration
from .generic_csv import GenericCSVIntegration
from .journal_entries import JournalEntriesIntegration
from .kryptos import KryptosIntegration
from .bitwave import BitwaveIntegration

_REGISTRY: Dict[str, OutboundIntegration] = {
    i.name: i for i in [
        GenericCSVIntegration(),
        JournalEntriesIntegration(),
        KryptosIntegration(),
        BitwaveIntegration(),
    ]
}


def get_integration(name: str) -> OutboundIntegration:
    key = name.strip().lower()
    if key not in _REGISTRY:
        raise KeyError(f"unknown integration '{name}'. Known: {sorted(_REGISTRY)}")
    return _REGISTRY[key]


def available_integrations() -> List[str]:
    return sorted(_REGISTRY)
