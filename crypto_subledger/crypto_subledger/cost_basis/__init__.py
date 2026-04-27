"""Cost-basis / lot-tracking engine.

Computes realized gain/loss on disposals using one of several methods:
  * FIFO  — first lot acquired is first disposed (US default).
  * LIFO  — last lot acquired is first disposed.
  * HIFO  — highest-cost lot is first disposed (minimizes gain).
  * Section 104 pool — UK average-cost pool with same-day + 30-day rules.

The engine consumes canonical Transactions in chronological order and emits
Disposal records each time a disposal-type transaction is processed.
"""
from .models import Lot, LotMatch, Disposal
from .engine import CostBasisEngine
from .lot_engines import FIFOEngine, LIFOEngine, HIFOEngine
from .uk_pool import UKPoolEngine
from .registry import get_engine, available_methods

__all__ = [
    "Lot",
    "LotMatch",
    "Disposal",
    "CostBasisEngine",
    "FIFOEngine",
    "LIFOEngine",
    "HIFOEngine",
    "UKPoolEngine",
    "get_engine",
    "available_methods",
]
