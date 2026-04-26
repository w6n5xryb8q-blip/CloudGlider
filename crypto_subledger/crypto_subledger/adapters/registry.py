"""Adapter registry — maps a source name to a CSVAdapter instance.

Also provides `auto_detect`, which picks the right adapter by inspecting a
file's header row. New adapters register themselves by being imported here.
"""
from __future__ import annotations

import csv
import io
from typing import Dict, List, Optional

from .base import CSVAdapter, AdapterError
from .koinly import KoinlyAdapter
from .coinbase import CoinbaseAdapter
from .zenledger import ZenLedgerAdapter
from .cointracker import CoinTrackerAdapter
from .binance import BinanceAdapter
from .metamask import MetaMaskAdapter

_REGISTRY: Dict[str, CSVAdapter] = {
    a.source_name: a for a in [
        KoinlyAdapter(),
        CoinbaseAdapter(),
        ZenLedgerAdapter(),
        CoinTrackerAdapter(),
        BinanceAdapter(),
        MetaMaskAdapter(),
    ]
}


def get_adapter(source: str) -> CSVAdapter:
    key = source.strip().lower()
    if key not in _REGISTRY:
        raise AdapterError(f"unknown source '{source}'. "
                           f"Known: {sorted(_REGISTRY)}")
    return _REGISTRY[key]


def available_sources() -> List[str]:
    return sorted(_REGISTRY)


def auto_detect(file_bytes: bytes) -> Optional[CSVAdapter]:
    """Pick the first adapter whose required columns match the file header."""
    text = file_bytes.decode("utf-8-sig", errors="replace")
    reader = csv.reader(io.StringIO(text))
    try:
        header = next(reader)
    except StopIteration:
        return None
    for adapter in _REGISTRY.values():
        if adapter.can_handle(header):
            return adapter
    return None
