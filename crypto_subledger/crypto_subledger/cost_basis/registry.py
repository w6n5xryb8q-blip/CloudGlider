from __future__ import annotations

from typing import Callable, Dict, List

from .engine import CostBasisEngine
from .lot_engines import FIFOEngine, LIFOEngine, HIFOEngine
from .uk_pool import UKPoolEngine

_FACTORIES: Dict[str, Callable[[str], CostBasisEngine]] = {
    "fifo": lambda rc: FIFOEngine(reporting_currency=rc),
    "lifo": lambda rc: LIFOEngine(reporting_currency=rc),
    "hifo": lambda rc: HIFOEngine(reporting_currency=rc),
    "section_104": lambda rc: UKPoolEngine(reporting_currency=rc),
}


def get_engine(method: str, *, reporting_currency: str = "USD") -> CostBasisEngine:
    key = method.strip().lower()
    if key not in _FACTORIES:
        raise KeyError(f"unknown cost-basis method '{method}'. "
                       f"Known: {sorted(_FACTORIES)}")
    return _FACTORIES[key](reporting_currency)


def available_methods() -> List[str]:
    return sorted(_FACTORIES)
